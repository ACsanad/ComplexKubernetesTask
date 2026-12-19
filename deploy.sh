set -euo pipefail

RELEASE="webapp"
NAMESPACE="${NAMESPACE:-webapp}"
CHART_DIR="$(cd "$(dirname "$0")" && pwd)/helm/webapp"

if ! command -v helm >/dev/null 2>&1; then
  echo "No helm" >&2
  exit 1
fi

if helm status "$RELEASE" -n "$NAMESPACE" >/dev/null 2>&1; then
  echo ">> A '$RELEASE'UPGRADE ($NAMESPACE)"
else
  echo ">> A '$RELEASE'INSTALL ($NAMESPACE)"
fi

helm upgrade --install "$RELEASE" "$CHART_DIR" \
  --namespace "$NAMESPACE" \
  --create-namespace \
  "$@"

echo
helm status "$RELEASE" -n "$NAMESPACE"
