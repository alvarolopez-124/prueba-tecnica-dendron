# Fincas forestales × Catastro

Demo de una plataforma de gestión forestal: da de alta fincas a partir de su límite (WKT + sistema de coordenadas), calcula su superficie y la cruza con las parcelas del Catastro (servicio WFS INSPIRE).

> 🚧 En construcción. Este README se completará con los pasos de ejecución, las decisiones de diseño y las limitaciones.

## Estructura

| Carpeta | Contenido |
|---|---|
| `backend/` | Python: núcleo de cálculo geográfico, cliente del Catastro y API (FastAPI) |
| `frontend/` | React: formulario de alta, lista de fincas y mapa |
| `scripts/` | Comando que genera `resultados.json` (Parte A) |

## Requisitos

- Python 3.11+
- Node.js 20+
- Docker (para PostgreSQL)
