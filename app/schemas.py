"""Modelos de Pydantic: qué entra y qué sale de la API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CobroIn(BaseModel):
    referencia: str = Field(min_length=1, max_length=50, examples=["ORD-1001"])
    monto: int = Field(gt=0, le=100_000_000, examples=[5990])


class CobroOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    referencia: str
    monto: int
    estado: str
    creado_en: datetime
    actualizado_en: datetime


class EventoIn(BaseModel):
    id: str = Field(min_length=1, max_length=100, examples=["evt_001"])
    tipo: Literal["pago.aprobado", "pago.rechazado", "pago.reembolsado"]
    referencia: str = Field(min_length=1, max_length=50)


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
