# Fincas forestales y Catastro

Demo de una plataforma de gestión forestal. Das de alta una finca con su límite (en WKT) y su sistema de coordenadas, y la aplicación calcula la superficie y la cruza con las parcelas del Catastro.

Lo que hay ahora mismo:

- `backend/`: el cálculo en Python (validación, cambio de coordenadas, superficies y cruce con el Catastro) y el comando de la Parte A.
- `RESULTADOS.md` y `resultados.json`: las respuestas de la Parte A y cómo las he comprobado.

La API y la interfaz en React están en camino. Cuando estén, completaré este README.

## Qué necesitas

- Python 3.11 o superior
- Node.js 20 o superior (para el frontend)
- Docker (para PostgreSQL)

## Puesta en marcha del backend

Desde la raíz del repositorio:

```bash
cd backend
python -m venv .venv
```

Activa el entorno:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Linux o macOS
source .venv/bin/activate
```

E instala las dependencias:

```bash
pip install -r requirements-dev.txt
```

En Windows, si `python` no está en el PATH, usa `py` en su lugar (`py -m venv .venv`).

## Parte A

Con el entorno activado y desde `backend/`:

```bash
python -m app.parte_a --verificar
```

Esto escribe `resultados.json` en la raíz del repositorio y saca por pantalla las comprobaciones que explico en [RESULTADOS.md](RESULTADOS.md). Necesita conexión, porque consulta el Catastro real.

## Tests

```bash
cd backend
python -m pytest
```

Los tests no llaman al Catastro: usan respuestas reales que guardé en `backend/tests/fixtures/` y simulan los fallos (errores HTTP, respuestas que no son XML, tiempos de espera agotados...).

## Configuración

Copia `.env.example` a `.env` si quieres cambiar algo. Las variables son:

| Variable | Para qué sirve |
|---|---|
| `CATASTRO_WFS_URL` | Dirección del servicio del Catastro. Cambiándola se pueden simular fallos. |
| `CATASTRO_TIMEOUT` | Segundos de espera antes de dar por caído el Catastro (20 por defecto). |
| `DATABASE_URL` | Conexión a PostgreSQL. |

## Decisiones

Algunas que conviene saber desde ya (iré añadiendo el resto):

- **Para ED50 uso la rejilla oficial del IGN**, que va dentro del repositorio (`backend/app/proj_grids/`). Así el resultado es el mismo en cualquier máquina, tenga o no Internet.
- **Las superficies se miden en el UTM del huso de cada geometría**, no siempre en el huso 30. En Canarias, medir en el huso 30 da un 4 % de más.
- **Las geometrías no válidas se rechazan, no se reparan.** Cada forma de reparar da una superficie distinta. En RESULTADOS.md hay un ejemplo con la finca dudosa, que puede salir de 0 a 9 ha según el método.
- **Si cualquier trozo de la consulta al Catastro falla, la capa entera queda como fallida.** Prefiero no dar un resultado a dar uno incompleto que parezca bueno.
