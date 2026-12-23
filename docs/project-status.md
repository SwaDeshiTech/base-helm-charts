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
