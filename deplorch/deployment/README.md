# Deployment chart runtime configuration

Version 1.0.20 adds installation identity provisioning and optional runtime inputs.
Existing image, port, probe, ConfigMap, service-account and canary values remain
unchanged. Values below are additional to the existing deployment-profile values.

## ProdHub backend

The backend requires a persistent installation UUID even in demo mode. Identity
provisioning defaults on only when `serviceName` is exactly `prodhub` (falling
back to `baseReleaseName`, then the release name). Namespace alone never enables
it. Set `installationIdentity.enabled: true` for a differently named backend.

```yaml
installationIdentity:
  enabled: true
```

On a first installation, Helm creates `<baseReleaseName-or-release>-license-id`
(shortened to 63 characters) in the configured `namespace`. Its `installation-id`
key contains a canonical UUID. Helm's live Secret lookup preserves the value on
subsequent upgrades; missing/invalid values in an existing managed Secret cause
rendering to fail rather than replacing the identity. The Secret has the
`helm.sh/resource-policy: keep` annotation. All replicas and canary tracks share
it, mounted read-only at `/run/prodhub-installation/installation-id`, with
`PRODHUB_INSTALLATION_ID_FILE` set to that path.

For an installation that already has an identity, reference its existing Secret:

```yaml
installationIdentity:
  enabled: true
  existingSecret: original-installation-identity
  secretKey: installation-id
```

This mode never creates or adopts that Secret. It must already exist in the
configured namespace with a valid UUID. If the original Secret was lost, restore
it from backup before deploying. Do not generate a replacement for an existing
licensed installation. Back up the identity with the database, and retain it
across reinstallations and release-name changes. The optional `secretName` sets
the name for chart-managed creation; use `existingSecret` to reuse a Secret
owned elsewhere. Helm must be authorized to read Secrets for managed lookup.

Use `helm upgrade` with live cluster access. A standalone `helm template` or
client-only dry run cannot discover an existing Secret and renders a new UUID;
do not apply that generated Secret over an existing installation. GitOps or
other offline rendering must use `existingSecret` backed by a separately
provisioned persistent identity. Server-side dry runs can perform live lookup.

## License verification key

An enterprise license additionally needs the vendor's public verification key.
Provision an existing Secret containing the public PEM and configure:

```yaml
licensing:
  publicKeySecret: prodhub-license-verifier
  publicKeyKey: public.pem
```

The chart mounts it read-only at `/run/prodhub-license/public.pem` and sets
`PRODHUB_LICENSE_PUBLIC_KEY_FILE`. This is optional for initial demo startup.
Never put an issuer private key into this chart or its values.

## Additional service inputs

```yaml
extraEnv:
  - name: SPRING_PROFILES_ACTIVE
    value: prod
extraEnvFrom:
  - secretRef:
      name: service-runtime-settings
extraVolumes:
  - name: work
    emptyDir: {}
extraVolumeMounts:
  - name: work
    mountPath: /work
```

Use Secret references for credentials. Explicit managed environment variables
win over `envFrom`; `extraEnv` and extra volumes cannot replace managed names.
These generic lists do not provision referenced external Secrets or ConfigMaps.
Existing Vault service-account configuration is unchanged.

## Rollout

1. Publish the new package and select deployment chart **1.0.20** in the deployment
   template/profile. Refresh the Helm repository cache if necessary.
2. Keep the existing namespace, release/baseReleaseName, ConfigMap, registry
   Secret, Vault service account, image and health-check settings. Add the
   identity values above where needed; restore/reuse existing identity first.
3. Preview the upgrade against the cluster, then deploy through the existing
   pipeline. Confirm backend startup and the identity file mount.
4. Apply the MCP client catalog migration separately if outstanding and deploy
   the corresponding backend/Gateway/UI versions. A 404 on
   `/prodhub/mcp-clients/snapshot` still requires the correct backend route/base
   URL; this chart does not run database migrations or create vendor licenses.

Validation: `python3 tests/test_deployment_identity.py` from repository root
(requires Helm 3, Python 3 and Ruby); `helm lint deplorch/deployment -f
 tests/deployment-values.yaml --strict`; `git diff --check`. Offline tests cover
rendered resources, identity references, canary sharing, external key mounts,
extra service inputs, invalid configuration and unchanged Gateway output versus
1.0.19. Live lookup/upgrade persistence requires a cluster smoke test.

## Service-scoped service accounts (1.0.21)

The workload now defaults to `<serviceName>-service-account` in every namespace,
matching service-account chart 1.0.7. `serviceName` is required when no explicit
`serviceAccountName` is supplied. Explicit overrides remain supported and must be
passed to both charts. Update both pinned chart versions together, provision the
account before rolling pods, and update exact Vault role bindings first. See
[service account rollout](../service-account/README.md) for migration details.
