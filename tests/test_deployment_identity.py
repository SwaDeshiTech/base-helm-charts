"""Offline chart regressions. Requires Helm 3, Python 3, and Ruby (YAML parser)."""
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / 'deplorch/deployment'
FIXTURE = ROOT / 'tests/deployment-values.yaml'


def render(overrides=None, error=None, chart=CHART):
    with tempfile.TemporaryDirectory() as directory:
        values = Path(directory) / 'values.json'
        values.write_text(json.dumps(overrides or {}))
        result = subprocess.run(['helm', 'template', 'prodhub-production', str(chart),
                                 '-f', str(FIXTURE), '-f', str(values)],
                                text=True, capture_output=True)
    if error:
        assert result.returncode != 0, result.stdout
        assert error in result.stderr, result.stderr
        return
    assert result.returncode == 0, result.stderr
    decoded = subprocess.run(['ruby', '-ryaml', '-rjson', '-e',
                              'puts JSON.generate(YAML.load_stream(STDIN.read))'],
                             input=result.stdout, text=True, capture_output=True, check=True)
    return [doc for doc in json.loads(decoded.stdout) if doc]


def deployments(docs):
    return [doc for doc in docs if doc['kind'] == 'Deployment']


def pod(deployment):
    return deployment['spec']['template']['spec']


class DeploymentIdentityTests(unittest.TestCase):
    def test_backend_gets_canonical_retained_identity_and_readonly_mount(self):
        docs = render()
        secret, = [doc for doc in docs if doc['kind'] == 'Secret']
        value = base64.b64decode(secret['data']['installation-id']).decode()
        self.assertEqual(str(uuid.UUID(value)), value)
        self.assertEqual(secret['metadata']['annotations']['helm.sh/resource-policy'], 'keep')
        spec = pod(deployments(docs)[0])
        volume = next(v for v in spec['volumes'] if v['name'] == 'installation-identity')
        self.assertEqual(volume['secret']['secretName'], secret['metadata']['name'])
        container = spec['containers'][0]
        self.assertIn({'name': 'PRODHUB_INSTALLATION_ID_FILE', 'value': '/run/prodhub-installation/installation-id'}, container['env'])
        self.assertIn({'name': 'installation-identity', 'mountPath': '/run/prodhub-installation', 'readOnly': True}, container['volumeMounts'])

    def test_gateway_in_same_namespace_keeps_legacy_behavior(self):
        docs = render({'serviceName': 'gateway'})
        self.assertFalse(any(doc['kind'] == 'Secret' for doc in docs))
        spec = pod(deployments(docs)[0])
        self.assertEqual(len(spec['containers'][0]['volumeMounts']), 1)
        self.assertFalse(any(e['name'] == 'PRODHUB_INSTALLATION_ID_FILE' for e in spec['containers'][0]['env']))

    def test_unrelated_service_matches_previous_packaged_chart(self):
        overrides = {'serviceName': 'gateway'}
        current = render(overrides)
        previous = render(overrides, chart=ROOT / 'deployment-1.0.19.tgz')
        for document in deployments(previous):
            pod(document)['serviceAccountName'] = 'gateway-service-account'
        self.assertEqual(current, previous)

    def test_existing_secret_is_referenced_without_recreation(self):
        docs = render({'installationIdentity': {'existingSecret': 'retained-original', 'secretKey': 'uuid'}})
        self.assertFalse(any(doc['kind'] == 'Secret' for doc in docs))
        v = next(v for v in pod(deployments(docs)[0])['volumes'] if v['name'] == 'installation-identity')
        self.assertEqual(v['secret']['secretName'], 'retained-original')
        self.assertEqual(v['secret']['items'], [{'key': 'uuid', 'path': 'installation-id'}])

    def test_explicit_enable_and_disable(self):
        self.assertTrue(any(d['kind'] == 'Secret' for d in render({'serviceName': 'renamed-backend', 'installationIdentity': {'enabled': True}})))
        self.assertFalse(any(d['kind'] == 'Secret' for d in render({'installationIdentity': {'enabled': False}})))

    def test_canary_workloads_share_one_identity(self):
        docs = render({'deploymentStrategy': 'CANARY', 'replicas': 4, 'canaryWeight': 25, 'canaryStableImage': 'example/prodhub:old'})
        secret, = [d for d in docs if d['kind'] == 'Secret']
        self.assertEqual(len(deployments(docs)), 3)
        for d in deployments(docs):
            v = next(v for v in pod(d)['volumes'] if v['name'] == 'installation-identity')
            self.assertEqual(v['secret']['secretName'], secret['metadata']['name'])

    def test_verification_key_is_optional_and_readonly(self):
        docs = render({'licensing': {'publicKeySecret': 'vendor-public-key', 'publicKeyKey': 'vendor.pem'}})
        spec = pod(deployments(docs)[0])
        v = next(v for v in spec['volumes'] if v['name'] == 'license-verifier')
        self.assertEqual(v['secret']['items'], [{'key': 'vendor.pem', 'path': 'public.pem'}])
        self.assertEqual(v['secret']['secretName'], 'vendor-public-key')
        c = spec['containers'][0]
        self.assertIn({'name': 'PRODHUB_LICENSE_PUBLIC_KEY_FILE', 'value': '/run/prodhub-license/public.pem'}, c['env'])
        self.assertTrue(next(v for v in c['volumeMounts'] if v['name'] == 'license-verifier')['readOnly'])

    def test_service_environment_and_extra_volumes(self):
        extra = {'extraEnv': [{'name': 'FEATURE_MODE', 'value': 'enabled'}],
                 'extraEnvFrom': [{'secretRef': {'name': 'service-env'}}],
                 'extraVolumes': [{'name': 'work', 'emptyDir': {}}],
                 'extraVolumeMounts': [{'name': 'work', 'mountPath': '/work'}]}
        spec = pod(deployments(render(extra))[0])
        self.assertIn(extra['extraVolumes'][0], spec['volumes'])
        for key, value in [('env', extra['extraEnv'][0]), ('volumeMounts', extra['extraVolumeMounts'][0])]:
            self.assertIn(value, spec['containers'][0][key])
        self.assertEqual(spec['containers'][0]['envFrom'], extra['extraEnvFrom'])

    def test_managed_entries_cannot_be_overridden(self):
        render({'extraEnv': [{'name': 'PRODHUB_INSTALLATION_ID_FILE', 'value': '/tmp/id'}]}, error='cannot override managed variable')
        render({'extraVolumes': [{'name': 'installation-identity', 'emptyDir': {}}]}, error='cannot override managed volume')

    def test_published_package_matches_source_and_index_checksum(self):
        import hashlib
        package = ROOT / 'deployment-1.0.21.tgz'
        # UUID generation is intentionally nondeterministic on a first render.
        overrides = {'installationIdentity': {'existingSecret': 'retained-original'}}
        self.assertEqual(render(overrides), render(overrides, chart=package))
        decoded = subprocess.run(['ruby', '-ryaml', '-rjson', '-e',
                                  'puts JSON.generate(YAML.load(STDIN.read))'],
                                 input=(ROOT / 'index.yaml').read_text(), text=True,
                                 capture_output=True, check=True)
        entry = next(e for e in json.loads(decoded.stdout)['entries']['deployment'] if e['version'] == '1.0.21')
        self.assertEqual(entry['digest'], hashlib.sha256(package.read_bytes()).hexdigest())
        self.assertEqual(entry['urls'], ['https://swadeshitech.github.io/base-helm-charts/deployment-1.0.21.tgz'])

    def test_invalid_enabled_value_is_rejected(self):
        render({'installationIdentity': {'enabled': 'true'}}, error='Invalid type')


if __name__ == '__main__':
    unittest.main()
