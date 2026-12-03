"""Base de datos: una sola tabla de fincas.

Guardo el resultado del análisis (parcelas, capas y geometrías para el mapa)
en columnas JSON. Para una demo es suficiente y evita montar PostGIS; en
"lo que haría con más tiempo" del README explico cuándo cambiaría esto.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

from . import config

# En PostgreSQL uso JSONB; en SQLite (los tests) vale el JSON normal.
JSONVariante = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    pass


class Finca(Base):
    __tablename__ = "fincas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200))
    geometria_wkt: Mapped[str] = mapped_column(Text)  # tal como llegó
    crs: Mapped[str] = mapped_column(String(100))
    superficie_ha: Mapped[float] = mapped_column(Float)
    superficie_m2: Mapped[float] = mapped_column(Float)
    superficie_geodesica_m2: Mapped[float] = mapped_column(Float)
    huso_utm: Mapped[str] = mapped_column(String(20))
    geometria: Mapped[dict] = mapped_column(JSONVariante)  # GeoJSON en ETRS89
    parcelas: Mapped[list] = mapped_column(JSONVariante)
    capas: Mapped[list] = mapped_column(JSONVariante)
    creada_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


_engine: Engine | None = None
_Sesion: sessionmaker | None = None


def configurar(url: str | None = None) -> Engine:
    """Crea el engine y las tablas. Los tests lo llaman con "sqlite://"."""
    global _engine, _Sesion
    url = url or config.database_url()
    if url.startswith("sqlite"):
        # Una sola conexión compartida para que la base en memoria no se pierda.
        _engine = create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
    else:
        _engine = create_engine(url, pool_pre_ping=True)
    _Sesion = sessionmaker(bind=_engine, expire_on_commit=False)
    Base.metadata.create_all(_engine)
    return _engine


def sesion():
    """Dependencia de FastAPI: abre una sesión por petición y la cierra al final."""
    if _Sesion is None:
        configurar()
    with _Sesion() as s:
        yield s


__all__ = ["Finca", "Session", "configurar", "sesion"]
