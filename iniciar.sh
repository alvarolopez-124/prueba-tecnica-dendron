#!/usr/bin/env bash
# Levanta base de datos, API y frontend con Docker y abre el navegador.
# Uso:  ./iniciar.sh            (o ./iniciar.sh --sin-navegador)
set -euo pipefail
cd "$(dirname "$0")"

WEB="${WEB_PORT:-3000}"
API="${API_PORT:-8000}"

if ! command -v docker >/dev/null 2>&1; then
  echo "No encuentro Docker. Instálalo o sigue los pasos sin Docker del README." >&2
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker está instalado pero no arrancado (o tu usuario no tiene permiso para usarlo). Arráncalo y vuelve a probar." >&2
  exit 1
fi

echo "Construyendo y arrancando (la primera vez tarda unos minutos)..."
# Sin esto BuildKit mete en cada build una atestación con la hora, la imagen
# cambia aunque no cambie nada y cada vez que lanzabas el script se recreaban
# api y web, cortando lo que estuviera haciendo quien tuviera la web abierta
export BUILDX_NO_DEFAULT_ATTESTATIONS=1
if ! docker compose up -d --build --wait; then
  echo "Algo ha fallado al arrancar. Mira los logs con: docker compose logs" >&2
  exit 1
fi

echo
echo "Listo."
echo "  Aplicación:          http://localhost:$WEB"
echo "  API:                 http://localhost:$API"
echo "  Documentación API:   http://localhost:$API/docs"
echo
echo "Para pararlo todo: docker compose down"

if [ "${1:-}" != "--sin-navegador" ]; then
  if command -v xdg-open >/dev/null 2>&1; then xdg-open "http://localhost:$WEB" >/dev/null 2>&1 || true
  elif command -v open >/dev/null 2>&1; then open "http://localhost:$WEB" || true
  fi
fi
