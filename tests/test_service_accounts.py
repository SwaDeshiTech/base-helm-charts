"""Render account and workload charts together without a Kubernetes cluster."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_deployment_identity import ROOT, FIXTURE, deployments, pod


def render(chart, release, values):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'values.json'
        path.write_text(json.dumps(values))
        result = subprocess.run(['helm', 'template', release, str(chart),
                                 '-f', str(FIXTURE), '-f', str(path)],
                                text=True, capture_output=True)
    if result.returncode:
        raise AssertionError(result.stderr)
    result = subprocess.run(['ruby', '-ryaml', '-rjson', '-e',
                             'puts JSON.generate(YAML.load_stream(STDIN.read))'],
                            input=result.stdout, text=True, capture_output=True, check=True)
    return [doc for doc in json.loads(result.stdout) if doc]


class ServiceAccountTests(unittest.TestCase):
    def pair(self, service, **overrides):
        values = {'serviceName': service, **overrides}
        account = render(ROOT / 'deplorch/service-account', service + '-service-account', values)
        workload = render(ROOT / 'deplorch/deployment', service + '-deployment', values)
        return account, workload

    def test_two_services_in_same_namespace_have_distinct_identities(self):
        names, bindings = set(), set()
        for service in ['prodhub', 'prodhub-ai-gateway']:
            account, workload = self.pair(service)
            sa, = [d for d in account if d['kind'] == 'ServiceAccount']
            binding, = [d for d in account if d['kind'] == 'ClusterRoleBinding']
            expected = service + '-service-account'
            self.assertEqual(sa['metadata']['name'], expected)
            self.assertEqual(binding['metadata']['name'], 'prodhub-sa-vault-tokenreview-binding-' + service)
            self.assertEqual(binding['subjects'], [{'kind': 'ServiceAccount', 'name': expected, 'namespace': 'prodhub'}])
            self.assertEqual(binding['roleRef'], {'apiGroup': 'rbac.authorization.k8s.io', 'kind': 'ClusterRole', 'name': 'system:auth-delegator'})
            self.assertEqual(pod(deployments(workload)[0])['serviceAccountName'], expected)
            names.add(expected)
            bindings.add(binding['metadata']['name'])
        self.assertEqual(len(names), 2)
        self.assertEqual(len(bindings), 2)

    def test_override_matches_subject_and_all_canary_workloads(self):
        account, workload = self.pair('prodhub-ai-gateway', serviceAccountName='existing-custom-account',
                                     deploymentStrategy='CANARY', replicas=4, canaryWeight=25,
                                     canaryStableImage='example/gateway:old')
        sa = next(d for d in account if d['kind'] == 'ServiceAccount')
        binding = next(d for d in account if d['kind'] == 'ClusterRoleBinding')
        self.assertEqual(sa['metadata']['name'], 'existing-custom-account')
        self.assertEqual(binding['subjects'][0]['name'], 'existing-custom-account')
        self.assertEqual(len(deployments(workload)), 3)
        for deployment in deployments(workload):
            self.assertEqual(pod(deployment)['serviceAccountName'], 'existing-custom-account')

    def test_non_vault_namespace_uses_account_without_new_tokenreview_grant(self):
        account, workload = self.pair('example-service', namespace='custom')
        self.assertEqual([d['kind'] for d in account], ['ServiceAccount'])
        self.assertEqual(pod(deployments(workload)[0])['serviceAccountName'], 'example-service-service-account')

    def test_step_release_name_does_not_affect_identity(self):
        for release in ['different-release', 'integration-v2-service-account']:
            account = render(ROOT / 'deplorch/service-account', release, {'serviceName': 'prodhub-ai-gateway'})
            self.assertEqual(account[0]['metadata']['name'], 'prodhub-ai-gateway-service-account')

    def test_invalid_or_missing_service_names_fail_in_both_charts(self):
        for chart in ['service-account', 'deployment']:
            for name in ['', 'Invalid Name', '../prodhub', 'a' * 64, 42]:
                with self.subTest(chart=chart, name=name):
                    with self.assertRaisesRegex(AssertionError, 'serviceName'):
                        render(ROOT / 'deplorch' / chart, 'release', {'serviceName': name})

    def test_packages_match_source_and_index_digest(self):
        result = subprocess.run(['ruby', '-ryaml', '-rjson', '-e',
                                 'puts JSON.generate(YAML.load(STDIN.read))'],
                                input=(ROOT / 'index.yaml').read_text(), text=True,
                                capture_output=True, check=True)
        entries = json.loads(result.stdout)['entries']
        values = {'serviceName': 'prodhub-ai-gateway'}
        for chart, version in [('service-account', '1.0.7'), ('deployment', '1.0.21')]:
            package = ROOT / f'{chart}-{version}.tgz'
            self.assertEqual(render(ROOT / 'deplorch' / chart, 'example', values), render(package, 'example', values))
            entry = next(e for e in entries[chart] if e['version'] == version)
            self.assertEqual(entry['digest'], hashlib.sha256(package.read_bytes()).hexdigest())
            self.assertEqual(entry['urls'], [f'https://swadeshitech.github.io/base-helm-charts/{chart}-{version}.tgz'])


if __name__ == '__main__':
    unittest.main()
