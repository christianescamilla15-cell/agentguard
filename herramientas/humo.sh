#!/usr/bin/env bash
# Prueba de humo de la demo publicada. Sale con 0 sólo si cada archivo servido es idéntico al de este repositorio.
#
#   herramientas/humo.sh https://agentguard-amber.vercel.app
#   herramientas/humo.sh <url-de-una-preview>
set -euo pipefail
url=${1:?uso: humo.sh <url>}
url=${url%/}
cd "$(dirname "$0")/../demo"

falla() { echo "humo: FALLA · $1" >&2; exit 1; }
obtener() { curl -fsS -m 20 --retry 3 --retry-delay 2 "$@"; }
sin_barra() { sed -E 's|<script [^>]*src="https://vercel\.live/[^>]*></script>$||'; }   # Vercel la agrega sola en las vistas previas

cabeceras=$(obtener -D - -o /dev/null "$url/")
grep -qi "^content-security-policy: default-src 'none'" <<< "$cabeceras" || falla "la página llega sin sus cabeceras"
echo "humo: ok · la página llega con sus cabeceras"

n=0
while IFS= read -r archivo; do
  if [ "$archivo" = index.html ]; then servido=sin_barra; else servido=cat; fi
  obtener "$url/$archivo" | $servido | cmp -s - "$archivo" || falla "$archivo no es el del repositorio"
  n=$((n + 1))
done < <(git ls-files . | grep -vx vercel.json)
[ "$n" -gt 0 ] || falla "no hubo archivos que comparar"
echo "humo: ok · $n archivos iguales a los del repositorio"
echo "humo: $url · TODO OK"
