import unittest
import hashlib
from test_deployment_identity import render, ROOT

class WorkspaceGatewayChart(unittest.TestCase):
    def values(self, **extra):
        return dict(namespace='aiworkspace',applicationName='ai-fixture',serviceName='ai-fixture',httpPort='30000',
                    aiWorkspaceImage='example/workspace:test',**extra)
    def test_managed_identity_and_private_egress_preserve_public_internet(self):
        docs=render(self.values(aiWorkspaceGatewayEnabled=True,aiWorkspaceGatewayToken='scoped-fixture-token',aiWorkspaceId='workspace-fixture'),chart=ROOT/'deplorch/aiworkspace')
        deployment=next(d for d in docs if d['kind']=='Deployment')
        env={e['name']:e.get('value') for e in deployment['spec']['template']['spec']['containers'][0]['env']}
        self.assertEqual('true',env['AI_GATEWAY_REQUIRED'])
        self.assertEqual('scoped-fixture-token',env['AI_GATEWAY_TOKEN'])
        self.assertNotIn('OPENAI_API_KEY',env)
        policy=next(d for d in docs if d['kind']=='NetworkPolicy')
        destinations=[d for rule in policy['spec']['egress'] for d in rule.get('to',[])]
        gateway=next(d for d in destinations if d.get('namespaceSelector',{}).get('matchLabels',{}).get('kubernetes.io/metadata.name')=='prodhub-ai-gateway')
        self.assertEqual({'release':'prodhub-ai-gateway'},gateway['podSelector']['matchLabels'])
        self.assertTrue(any(d.get('ipBlock',{}).get('cidr')=='0.0.0.0/0' for d in destinations))
    def test_managed_configuration_refuses_missing_token(self):
        render(self.values(aiWorkspaceGatewayEnabled=True,aiWorkspaceId='workspace-fixture'),error='managed workspace gateway token is required',chart=ROOT/'deplorch/aiworkspace')
    def test_unmanaged_compatibility_has_no_gateway_credential(self):
        docs=render(self.values(),chart=ROOT/'deplorch/aiworkspace')
        deployment=next(d for d in docs if d['kind']=='Deployment')
        self.assertNotIn('AI_GATEWAY_TOKEN',[e['name'] for e in deployment['spec']['template']['spec']['containers'][0]['env']])

    def test_published_workspace_package_matches_source_and_index(self):
        package=ROOT/'aiworkspace-1.1.4.tgz'
        values=self.values(aiWorkspaceGatewayEnabled=True,aiWorkspaceGatewayToken='scoped-fixture-token',aiWorkspaceId='workspace-fixture')
        self.assertEqual(render(values,chart=ROOT/'deplorch/aiworkspace'),render(values,chart=package))
        self.assertIn(hashlib.sha256(package.read_bytes()).hexdigest(),(ROOT/'index.yaml').read_text())
