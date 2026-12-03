"""Configuración leída de variables de entorno (y de un .env si existe)."""

import os

from dotenv import load_dotenv

load_dotenv()

CATASTRO_WFS_URL_DEFECTO = "http://ovc.catastro.meh.es/INSPIRE/wfsCP.aspx"


def catastro_wfs_url() -> str:
    # Se lee en cada llamada (no al importar) para que los tests y quien
    # simule fallos puedan cambiarla sin reiniciar el proceso.
    return os.getenv("CATASTRO_WFS_URL") or CATASTRO_WFS_URL_DEFECTO


def catastro_timeout() -> float:
    return float(os.getenv("CATASTRO_TIMEOUT", "20"))


def database_url() -> str:
    return os.getenv(
        "DATABASE_URL", "postgresql+psycopg://fincas:fincas@localhost:5432/fincas"
    )
