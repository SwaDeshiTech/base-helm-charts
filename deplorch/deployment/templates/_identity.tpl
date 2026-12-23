{{/* Match application identity, never just the namespace containing it. */}}
{{- define "deployment.identityEnabled" -}}
{{- $identity := .Values.installationIdentity | default dict -}}
{{- $service := .Values.serviceName | default (.Values.baseReleaseName | default .Release.Name) -}}
{{- if kindIs "bool" $identity.enabled -}}
{{- $identity.enabled -}}
{{- else -}}
{{- eq $service "prodhub" -}}
{{- end -}}
{{- end -}}

{{- define "deployment.identitySecretName" -}}
{{- $identity := .Values.installationIdentity | default dict -}}
{{- $base := .Values.baseReleaseName | default .Release.Name -}}
{{- $generated := printf "%s-license-id" ($base | trunc 52 | trimSuffix "-") -}}
{{- $identity.existingSecret | default ($identity.secretName | default $generated) -}}
{{- end -}}
