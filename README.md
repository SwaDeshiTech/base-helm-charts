# base-helm-charts
A Helm chart repository is essentially a centralized location where packaged Helm charts can be stored and shared. It serves as a catalog for Kubernetes applications, making it easier to find, install, and manage them.

## Deployment runtime inputs

Deployment chart 1.0.20 supports a retained ProdHub installation identity,
optional license verification key, and additional service environment/volume
configuration. See [deployment configuration and rollout](deplorch/deployment/README.md).

## Service account names

Service-account **1.0.7** and deployment **1.0.21** derive matching identities from
`serviceName`: `<serviceName>-service-account`, with TokenReview binding
`prodhub-sa-vault-tokenreview-binding-<serviceName>`. See
[service account rollout and Vault prerequisites](deplorch/service-account/README.md).
