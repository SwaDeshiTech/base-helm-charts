{{/* Use the application service name, never the step-specific Helm release. */}}
{{- define "deployment.serviceName" -}}
{{- $service := required "serviceName is required for service-scoped Kubernetes identity" .Values.serviceName -}}
{{- if not (kindIs "string" $service) -}}
{{- fail "serviceName must be a Kubernetes-safe service name" -}}
{{- end -}}
{{- if or (gt (len $service) 63) (not (regexMatch "^[a-z0-9]([-a-z0-9]*[a-z0-9])?$" $service)) -}}
{{- fail "serviceName must be a Kubernetes-safe service name (1-63 lowercase letters, digits or hyphens)" -}}
{{- end -}}
{{- $service -}}
{{- end -}}

{{- define "deployment.serviceAccountName" -}}
{{- if .Values.serviceAccountName -}}
{{- .Values.serviceAccountName -}}
{{- else -}}
{{- printf "%s-service-account" (include "deployment.serviceName" .) -}}
{{- end -}}
{{- end -}}
