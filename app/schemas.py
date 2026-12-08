"""Modelos de Pydantic: qué entra y qué sale de la API."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# Letras, números y . : / # - _ . Deja fuera caracteres de control como \u0000,
# que PostgreSQL no acepta en un texto y antes hacían caer la API con un error 500.
PATRON_IDENTIFICADOR = r"^[\w.:/#-]+$"


class CobroIn(BaseModel):
    referencia: str = Field(min_length=1, max_length=50, pattern=PATRON_IDENTIFICADOR,
                            examples=["ORD-1001"])
    # strict: sin esto, "monto": true se convertía en un cobro de $1, y "5990" (texto) en 5990.
    monto: int = Field(gt=0, le=100_000_000, strict=True, examples=[5990])


class CobroOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    referencia: str
    monto: int
    estado: str
    creado_en: datetime
    actualizado_en: datetime


class EventoIn(BaseModel):
    id: str = Field(min_length=1, max_length=100, pattern=PATRON_IDENTIFICADOR, examples=["evt_001"])
    tipo: Literal["pago.aprobado", "pago.rechazado", "pago.reembolsado"]
    referencia: str = Field(min_length=1, max_length=50, pattern=PATRON_IDENTIFICADOR)


class EventoOut(BaseModel):
    procesado: bool
    duplicado: bool = False
    cobro: CobroOut


class DiferenciaOut(BaseModel):
    referencia: str
    monto_interno: int | None
    monto_procesador: int | None
    motivo: Literal["falta_en_procesador", "falta_en_interno", "monto_distinto"]


class ConciliacionOut(BaseModel):
    cuadra: bool
    total_interno: int
    total_procesador: int
    conciliados: int
    diferencias: list[DiferenciaOut]


class ErrorOut(BaseModel):
    """Error de la API. detail es un texto, o la lista de campos inválidos que arma FastAPI."""

    detail: str | list[dict[str, Any]]


def errores(*codigos: int) -> dict:
    """Documenta en OpenAPI las respuestas de error que puede dar un endpoint."""
    return {codigo: {"model": ErrorOut} for codigo in codigos}
