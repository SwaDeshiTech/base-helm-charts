# Service-scoped Kubernetes identity

Service-account chart **1.0.7** and deployment chart **1.0.21** use the same
required `serviceName` to derive the workload identity. For example:

```yaml
namespace: prodhub
serviceName: prodhub-ai-gateway
```

This renders:

- ServiceAccount: `prodhub-ai-gateway-service-account`
- ClusterRoleBinding: `prodhub-sa-vault-tokenreview-binding-prodhub-ai-gateway`
- Binding subject and workload `serviceAccountName`: `prodhub-ai-gateway-service-account`

Service names must be Kubernetes-safe lowercase DNS labels, at most 63 characters.
Names are not truncated, avoiding collisions between service names with a common
prefix. Separate step-specific Helm release names do not affect the identity.
An explicit `serviceAccountName` overrides the account and binding subject in both
charts; pass the same value to each. The binding name still uses `serviceName`.

TokenReview delegation remains restricted to the existing namespaces `prodhub`,
`cicaptain`, `cloudedgedeployer`, and `gateway`; other namespaces get only the
ServiceAccount. This naming change does not expand the set of RBAC permissions.
ClusterRoleBindings are cluster-scoped: the same service name in two of those
namespaces still needs distinct binding names before both can be installed in one
cluster. The service-only naming convention assumes service names are unique
across those namespaces in a cluster.

## Rollout

1. Publish both chart packages and index, then select **service-account 1.0.7**
   and **deployment 1.0.21** in the deployment pipeline template. Published
   templates and existing deployment snapshots stay pinned until updated through
   the normal template/profile and approval workflow. Old 1.0.5/1.0.18 pins will
   continue to render the old names.
2. Before switching pods, update the appropriate Vault Kubernetes auth role to
   allow the exact new account name in its intended namespace. Preserve existing
   role policies, audiences, TTLs and old account bindings during the transition;
   do not replace the allowlist with a wildcard. The chart cannot change Vault
   auth roles. The `prodhub-role` annotation remains unchanged.
3. Create the service account/binding step before rolling out the workload chart.
   Set matching `serviceAccountName` overrides on both steps if using a custom
   identity. Verify pod startup and Vault authentication after rollout.
4. Keep the old shared `prodhub-sa` and its existing binding while other releases
   use them. Do not transfer their Helm ownership annotations to the new release.

The new resources have different names from the shared resources, so a new service
can install without taking over another release's ServiceAccount or binding.
An upgrade of an old owning release may remove its old resources: migrate other
consumers first or preserve those shared resources explicitly before upgrading
that owner. No live cluster or Vault changes are made by this source update.

Validation: `python3 -m unittest discover -s tests -v`, plus strict Helm lint of
both source charts and packaged versions with `tests/deployment-values.yaml`.
