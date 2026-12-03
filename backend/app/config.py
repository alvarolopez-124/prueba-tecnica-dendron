"""Configuración. Se lee de variables de entorno o de un fichero .env."""

import os

from dotenv import load_dotenv

load_dotenv()

CATASTRO_WFS_URL_DEFECTO = "http://ovc.catastro.meh.es/INSPIRE/wfsCP.aspx"


def catastro_wfs_url() -> str:
    # La leo en cada llamada y no al arrancar, para poder cambiarla en los
    # tests (y al simular fallos) sin reiniciar nada.
    return os.getenv("CATASTRO_WFS_URL") or CATASTRO_WFS_URL_DEFECTO


def catastro_timeout() -> float:
    return float(os.getenv("CATASTRO_TIMEOUT", "20"))


def database_url() -> str:
    return os.getenv(
        "DATABASE_URL", "postgresql+psycopg://fincas:fincas@localhost:5434/fincas"
    )
