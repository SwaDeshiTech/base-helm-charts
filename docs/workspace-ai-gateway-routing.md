# Managed workspace model routing

New managed workspaces send the built-in OpenCode assistant through the internal AI Gateway. The gateway calls the selected upstream provider, including OpenRouter. Administrators choose the permitted native model IDs; workspace users cannot add a different model to the managed provider. General internet access remains available for Git and package downloads. A user running independent software with their own provider credential can still bypass this managed assistant; preventing that requires a separate egress enforcement design.

## Protocol and credential handling

ProdHub stores `gatewayManaged` and a pending `workspace.created` notification on the workspace insert. A background dispatcher leases pending records and retries delivery with backoff. Events contain only workspace/event IDs, use a body-bound signed internal request, and never contain provider credentials. Multiple replicas claim and acknowledge with a matching lease token. The gateway rechecks authoritative workspace ownership, organization membership, expiry, admission and model policy before warming keys, including for duplicate events.

CloudEdge reads the workspace identity bound to the pipeline execution from MongoDB and creates a scoped, expiring gateway credential. Its HS256 key is an HKDF-SHA256 subkey of the existing internal signing secret, purpose `prodhub-workspace-ai-token-v1`. It binds workspace, owner, organization, audience and `llm:invoke` scope, with a lifetime no longer than the workspace or 24 hours. This is separate from the legacy workspace application credential. It is delivered to the pod, never stored on the pipeline or event, and redacted from Helm logs. Gateway authorization fetches live ProdHub metadata on every request; a cached provider key grants no permission by itself.

Only AI Gateway loads provider keys from Vault. Its bounded cache coalesces concurrent reads, expires keys after 60 seconds, removes idle expired entries, and never falls back to an expired key when Vault fails. Each replica warms independently or loads lazily. Rotation takes effect within the cache TTL; model/workspace revocation takes effect when live authorization observes the change. Feature Flag API writes invalidate the shared policy cache; direct Mongo edits require the existing feature flag cache refresh procedure.

The runtime generates a single managed `prodhub` OpenAI-compatible provider from `/v1/models`, references its scoped credential by environment variable, and refreshes the model list before each launch. Provider keys never reach its generated config. No approved model or an unavailable gateway disables the managed assistant without replacing it with a direct provider. The terminal remains available. Tool calls and text streaming are supported; multimodal attachments are rejected. A gateway request-policy hook runs before credentials, accounting or upstream dispatch. Actual sensitive-content detection and monetary pricing/reconciliation remain future work.

## Administrator model policy

Use existing administrator Feature Flags to create one structured record per approved model:

```json
{
  "key": "app.ai-gateway.allowed-model.OPENROUTER.coding",
  "name": "Approved coding model",
  "category": "AI",
  "enabled": true,
  "dataType": "STRING",
  "defaultValue": "vendor/model-id"
}
```

Replace `vendor/model-id` with the exact native upstream model ID. Supported provider enum segments are `OPENAI`, `OPENROUTER`, and `GEMINI`. The resulting model alias is `<provider in lowercase>/<native model ID>`. Additional label suffixes allow multiple models on one connection. An active connection must also be visible to the workspace owner through ownership, organization sharing or global sharing. Credential JSON cannot override the approved native model ID. Conflicting connections for one alias are omitted. Missing or disabled definitions grant no models; existing opaque capabilities also intersect their explicit model list. Select text/tool-capable chat-completions models compatible with `max_tokens`; models requiring different provider-specific parameters are not yet configured by this policy. Provider auto-router aliases delegate underlying model choice to the provider, so use fixed model IDs when that choice must be restricted.

## Staged rollout

1. Apply ProdHub's idempotent `infra-scripts/mongodb-migrations/20270101-workspace-ai-gateway-routing.js`. It preserves existing settings and seeds `app.ai-workspace.gateway-routing.enabled=false`; it does not enable live traffic. Define approved models before using the new catalog, which fails closed when none are configured.
2. Install updated ProdHub, AI Gateway, CloudEdge and workspace runtime releases. AI Gateway's production profile enables `allowWorkspaceTokens` with `modelSource=prodhub`. Both services use the configured internal gateway URL and existing internal request signing secret. Ensure the gateway Vault role can read the onboarded provider secret paths. ProdHub does not read provider keys for catalog resolution. The legacy endpoint returning provider keys to workspaces now returns 410.
3. Confirm the workspace cluster can reach AI Gateway. The checked-in `ai_workspace_gateway_url` in CloudEdge uses the same-cluster service DNS by default. If workspaces run on the ephemeral cluster while the gateway runs on production, configure a reachable HTTPS `/v1` gateway endpoint and its certificate/routing before enabling managed access; cluster-local DNS is not shared across clusters. The default network policy permits public egress and the same-cluster gateway only; a private cross-cluster endpoint additionally needs a narrowly scoped, operator-approved egress rule. No cross-cluster ingress or private egress rule is provisioned by these changes.
4. Publish `aiworkspace` chart **1.1.4** and select it in the approved AI Workspace pipeline template. CloudEdge refuses managed workspace deployments using older charts. The chart adds gateway namespace/pod egress on TCP 8080 and retains public internet egress.
5. Ensure the existing gateway accounting schema/migration and explicit organization/user token budgets are configured. Workspace reservations default to **131072** tokens and output to **8192**, controlled by NUMBER flags `app.ai-gateway.workspace-reservation-tokens` and `app.ai-gateway.workspace-output-tokens`. These are conservative full-ceiling reservations, not tokenizer estimates; budget policy must support them. No unlimited budgets are created automatically.
6. Enable `app.ai-workspace.gateway-routing.enabled` through the administrator Feature Flags API, then create a fresh workspace. Existing workspaces are not silently converted. Verify delivered events, approved `/v1/models`, a text/tool request and usage attribution; disable a model and verify subsequent requests are denied. Exercise gateway/Vault failure and verify no direct-provider fallback. Perform a real OpenCode/provider smoke test in the target environment before broad enablement.

Turning the routing flag off prevents new managed enrollment and denies live managed authorization; it does not enable direct-provider fallback. Remove managed workspaces through the normal lifecycle before retiring the gateway deployment.

## Delivery status

Source and local regression tests only. No live flags, Vault secrets, database migrations, pipeline templates or deployments were changed by this work. A merge is not a rollout.

Validation: all 21 render/package tests passed; strict source and packaged chart lint passed; package/source render equivalence and indexed SHA256 passed; git diff --check passed. aiworkspace 1.1.4 package/index are included but not published live.
