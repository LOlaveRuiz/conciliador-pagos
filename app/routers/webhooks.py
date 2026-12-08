"""Recepción de webhooks del procesador de pagos.

Reglas: verificar la firma, tolerar avisos repetidos y validar la transición de estado.
"""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import config
from app.db import get_db
from app.logica.estados import EstadoCobro, TransicionInvalida, cambiar_estado
from app.logica.firma import firma_valida
from app.models import Cobro, EventoWebhook
from app.schemas import EventoIn, EventoOut, errores

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

ESTADO_POR_EVENTO = {
    "pago.aprobado": EstadoCobro.PAGADO,
    "pago.rechazado": EstadoCobro.RECHAZADO,
    "pago.reembolsado": EstadoCobro.REEMBOLSADO,
}


async def cuerpo_crudo(request: Request) -> bytes:
    """La firma se calcula sobre los bytes exactos que envió el procesador."""
    return await request.body()


@router.post("/procesador", response_model=EventoOut, responses=errores(400, 401, 404, 409, 422))
def recibir_evento(
    cuerpo: bytes = Depends(cuerpo_crudo),
    x_firma: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    # Endpoint síncrono (def, no async def): FastAPI lo ejecuta en un hilo aparte,
    # así una consulta que espera un bloqueo no congela al resto del servidor.
    if not firma_valida(cuerpo, x_firma, config.WEBHOOK_SECRET):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Firma inválida")

    try:
        evento = EventoIn.model_validate_json(cuerpo)
    except ValidationError as error:
        raise HTTPException(422, error.errors(include_url=False))

    # with_for_update bloquea la fila: si llegan dos eventos del mismo cobro al mismo
    # tiempo, el segundo espera a que el primero termine y ve el estado ya actualizado.
    cobro = db.scalar(
        select(Cobro).where(Cobro.referencia == evento.referencia).with_for_update()
    )
    if not cobro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cobro no encontrado")

    if db.get(EventoWebhook, evento.id):
        db.rollback()  # libera el bloqueo
        return EventoOut(procesado=False, duplicado=True, cobro=cobro)

    try:
        nuevo = cambiar_estado(EstadoCobro(cobro.estado), ESTADO_POR_EVENTO[evento.tipo])
    except TransicionInvalida as error:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(error))

    # Estado y registro del evento se guardan en la misma transacción: todo o nada.
    cobro.estado = nuevo.value
    db.add(EventoWebhook(id=evento.id, tipo=evento.tipo, cobro_id=cobro.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # el mismo evento llegó dos veces al mismo tiempo
        db.refresh(cobro)
        return EventoOut(procesado=False, duplicado=True, cobro=cobro)
    db.refresh(cobro)
    return EventoOut(procesado=True, cobro=cobro)
