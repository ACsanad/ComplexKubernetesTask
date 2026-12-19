{{- define "webapp.pythonImage" -}}
{{ .Values.python.image.repository }}:{{ .Values.python.image.tag }}
{{- end -}}

{{- define "webapp.backendUrl" -}}
http://python-backend:{{ .Values.python.service.port }}
{{- end -}}
