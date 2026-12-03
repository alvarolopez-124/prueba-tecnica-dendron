"""API de fincas.

    POST /fincas        valida, analiza y guarda una finca
    GET  /fincas        lista las fincas guardadas
    GET  /fincas/{id}   detalle de una finca

Todos los errores salen como {"detail": "mensaje"}, con un mensaje pensado
para quien usa la aplicación, no para un programador.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import analisis, db, geo

log = logging.getLogger("fincas")


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    # Si los tests ya han configurado la base de datos, no la toco.
    if db._engine is None:
        db.configurar()
    yield


app = FastAPI(title="Fincas forestales", version="0.1.0", lifespan=ciclo_de_vida)

# El frontend de desarrollo (Vite) corre en otro puerto.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class FincaEntrada(BaseModel):
    # Todo opcional a propósito: así los campos que faltan los compruebo yo y
    # puedo devolver un mensaje claro en vez del error genérico de Pydantic.
    nombre: str | None = None
    geometria: str | None = None
    crs: str | None = None


def _error(status: int, mensaje: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": mensaje})


@app.exception_handler(RequestValidationError)
async def _peticion_no_valida(request: Request, exc: RequestValidationError):
    # Pasa si el cuerpo no es JSON o si un campo no es texto.
    return _error(
        422,
        'No se ha podido leer la petición. Envía un JSON con "nombre", '
        '"geometria" (WKT) y "crs", todos como texto.',
    )


@app.exception_handler(StarletteHTTPException)
async def _http(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return _error(404, "No existe esa dirección.")
    if exc.status_code == 405:
        return _error(405, "Esa operación no está permitida aquí.")
    return _error(exc.status_code, str(exc.detail))


@app.exception_handler(Exception)
async def _inesperado(request: Request, exc: Exception):
    log.exception("Error no controlado")
    return _error(500, "Ha ocurrido un error inesperado. Inténtalo de nuevo más tarde.")


def _a_json(f: db.Finca) -> dict:
    return {
        "id": f.id,
        "nombre": f.nombre,
        "superficie_ha": f.superficie_ha,
        "parcelas": f.parcelas,
        "capas": f.capas,
        # A partir de aquí, campos extra que no pide el contrato pero que
        # usa el mapa o ayudan a entender el resultado.
        "crs": f.crs,
        "superficie_m2": f.superficie_m2,
        "superficie_geodesica_m2": f.superficie_geodesica_m2,
        "huso_utm": f.huso_utm,
        "geometria": f.geometria,
        "creada_en": f.creada_en.isoformat() if f.creada_en else None,
    }


@app.post("/fincas", status_code=201)
def crear_finca(entrada: FincaEntrada, s: Session = Depends(db.sesion)):
    nombre = (entrada.nombre or "").strip()
    if not nombre:
        return _error(422, "Ponle un nombre a la finca.")
    if len(nombre) > 200:
        return _error(422, "El nombre es demasiado largo (máximo 200 caracteres).")

    try:
        a = analisis.analizar(entrada.geometria, entrada.crs)
    except geo.EntradaInvalida as e:
        return _error(422, str(e))

    finca = db.Finca(
        nombre=nombre,
        geometria_wkt=entrada.geometria.strip(),
        crs=entrada.crs.strip(),
        superficie_ha=a.superficie_ha,
        superficie_m2=a.superficie_m2,
        superficie_geodesica_m2=a.superficie_geodesica_m2,
        huso_utm=a.huso_utm,
        geometria=a.geometria_etrs89,
        parcelas=[{**p.contrato(), "geometria": p.geometria_recortada} for p in a.parcelas],
        capas=a.capas,
    )
    s.add(finca)
    s.commit()
    return _a_json(finca)


@app.get("/fincas")
def listar_fincas(s: Session = Depends(db.sesion)):
    fincas = s.scalars(select(db.Finca).order_by(db.Finca.id)).all()
    return [{"id": f.id, "nombre": f.nombre, "superficie_ha": f.superficie_ha} for f in fincas]


@app.get("/fincas/{finca_id}")
def ver_finca(finca_id: str, s: Session = Depends(db.sesion)):
    # El id lo recibo como texto para que "/fincas/abc" dé 404 y no un 422 raro.
    finca = s.get(db.Finca, int(finca_id)) if finca_id.isdigit() else None
    if finca is None:
        return _error(404, f"No existe ninguna finca con el identificador «{finca_id}».")
    return _a_json(finca)


@app.get("/salud", include_in_schema=False)
def salud():
    return {"estado": "ok"}
