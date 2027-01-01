# Project status

## Deployment chart runtime provisioning — 2026-12-24

User reported backend startup failing because InstallationIdentity could not read
its required persistent UUID file. ProdHub's standalone chart supported this,
but the deployment chart used by CloudEdge did not. Source is
`deplorch/deployment`, not a top-level `deployment` directory.

Implemented deployment 1.0.20: retained UUID Secret for the ProdHub backend,
explicit enable/disable and existing-Secret configuration, read-only mounts and
required path environment variables, optional external public verification key,
and generic extra environment/envFrom/volume/mount inputs. Managed names cannot
be overridden. Rolling and canary tracks reference one identity. Other services
retain previous rendering. No database migration or license activation occurs.

The repository includes deployment-1.0.20.tgz and an added index.yaml entry,
with previous packages retained. Feature and rollout instructions are in
`deplorch/deployment/README.md`. Offline rendering must reuse an externally
provisioned Secret; live Helm lookup is required to retain chart-managed UUIDs.

Validation: 11 offline regression tests, strict Helm lint of source and package,
package-to-source equivalence and index checksum, and git diff --check passed.
Live lookup, cluster upgrade persistence, pod startup, and Gateway catalog loading
remain unverified; no cluster, database or service configuration was changed.

Work is isolated in /tmp/prodhub-base-chart-identity on
fix-prodhub-installation-identity. Refreshing GitHub main failed because
this session cannot resolve github.com; remote freshness is unverified.
No remote publication, PR, merge or deployment has occurred. Select chart 1.0.20
in the live deployment profile/template only after publication. Existing backend,
Gateway/UI and migration rollout requirements remain separate.

## Service-scoped service accounts — 2026-12-31

The production AI gateway Service Account step collided with a ClusterRoleBinding
owned by `prodhub-service-account`: the old chart named resources using the shared
account and namespace. User requested service-specific resource names.

Prepared service-account 1.0.7 and deployment 1.0.21, with matching defaults
`<serviceName>-service-account` and TokenReview binding
`prodhub-sa-vault-tokenreview-binding-<serviceName>`. Binding subjects, rolling
workloads and all canary tracks use the same identity. Explicit account overrides
are retained; required service names are validated. Existing namespace restrictions
on TokenReview grants remain. No automatic resource adoption is added.

Both immutable chart packages and index entries are included, leaving old packages
available. Charts are owned by base-helm-charts; pipeline template/profile selection
is owned by ProdHub and Vault auth role allowlists by the operator. Rollout requires
both chart pins to be updated and exact Vault account bindings prepared, plus
migration of shared-account consumers before upgrading the old owning release.
ClusterRoleBinding names remain service-only as requested; service names must be
unique across the supported namespaces within one cluster.

Validation: all 17 offline rendering tests passed, strict Helm lint passed for
both source charts and packages, source/package equivalence and index digests
passed, and `git diff --check` passed. Source update only: no merge, live template
changes, Vault changes or deployment has occurred.

PR: [base-helm-charts #13](https://github.com/SwaDeshiTech/base-helm-charts/pull/13),
branch `fix/service-scoped-service-accounts`. Pushed for review; not merged or deployed.


## Managed workspace AI routing — 2027-01-01

Implemented chart changes for scoped workspace gateway access, administrator model policy, credential-free onboarding notifications, and retained development internet access. See [protocol and staged rollout](workspace-ai-gateway-routing.md). Local checks are recorded in the PR; source is not merged or deployed. Companion repositories: ProdHub, prodhub-ai-gateway, prodhub-ai-workspace, cloudedge-deployer and base-helm-charts. No live migration, flag, template or Vault changes performed. Sensitive-content policy implementation and live provider smoke testing remain outstanding.

Validation: all 21 render/package tests passed; strict source and packaged chart lint passed; package/source render equivalence and indexed SHA256 passed; git diff --check passed. aiworkspace 1.1.4 package/index are included but not published live.

Delivery: [ProdHub #119](https://github.com/SwaDeshiTech/prodhub/pull/119), [AI Gateway #10](https://github.com/SwaDeshiTech/prodhub-ai-gateway/pull/10), [workspace runtime #2](https://github.com/SwaDeshiTech/prodhub-ai-workspace/pull/2), [CloudEdge #22](https://github.com/SwaDeshiTech/cloudedge-deployer/pull/22), [Helm #14](https://github.com/SwaDeshiTech/base-helm-charts/pull/14). All five branches pushed and PRs opened; none merged or deployed. Cross-cluster HTTPS gateway address/routing is still awaiting operator confirmation.
