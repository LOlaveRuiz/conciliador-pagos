"""Endpoints de cobros, con idempotencia."""

import hashlib
import json

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.logica.estados import EstadoCobro
from app.models import Cobro
from app.schemas import CobroIn, CobroOut, errores

router = APIRouter(prefix="/cobros", tags=["cobros"])


def huella(datos: CobroIn) -> str:
    """Resumen del contenido del pedido, para detectar una clave reutilizada con otros datos."""
    contenido = json.dumps(datos.model_dump(), sort_keys=True).encode()
    return hashlib.sha256(contenido).hexdigest()


def buscar_por_clave(db: Session, clave: str) -> Cobro | None:
    return db.scalar(select(Cobro).where(Cobro.idempotency_key == clave))


def responder_repetido(existente: Cobro, huella_actual: str, response: Response) -> Cobro:
    if existente.huella_pedido != huella_actual:
        raise HTTPException(
            status_code=422,
            detail="Esta Idempotency-Key ya se usó con otros datos",
        )
    response.status_code = status.HTTP_200_OK
    response.headers["Idempotent-Replayed"] = "true"
    return existente


@router.post(
    "",
    response_model=CobroOut,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"model": CobroOut, "description": "Pedido repetido con la misma Idempotency-Key"},
               **errores(400, 409, 422)},
)
def crear_cobro(
    datos: CobroIn,
    response: Response,
    idempotency_key: str = Header(min_length=8, max_length=100),
    db: Session = Depends(get_db),
):
    """Crea un cobro. Si llega otra vez con la misma Idempotency-Key, devuelve el mismo cobro."""
    huella_actual = huella(datos)

    existente = buscar_por_clave(db, idempotency_key)
    if existente:
        return responder_repetido(existente, huella_actual, response)

    con_misma_referencia = db.scalar(select(Cobro).where(Cobro.referencia == datos.referencia))
    if con_misma_referencia:
        # Puede ser el mismo pedido que otro proceso acaba de guardar en paralelo.
        if con_misma_referencia.idempotency_key == idempotency_key:
            return responder_repetido(con_misma_referencia, huella_actual, response)
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un cobro con esa referencia")

    cobro = Cobro(
        idempotency_key=idempotency_key,
        huella_pedido=huella_actual,
        referencia=datos.referencia,
        monto=datos.monto,
        estado=EstadoCobro.PENDIENTE.value,
    )
    db.add(cobro)
    try:
        db.commit()
    except IntegrityError:
        # Dos pedidos llegaron a la vez: la restricción UNIQUE dejó pasar solo uno.
        db.rollback()
        existente = buscar_por_clave(db, idempotency_key)
        if existente:
            return responder_repetido(existente, huella_actual, response)
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un cobro con esa referencia")
    db.refresh(cobro)
    return cobro


@router.get("", response_model=list[CobroOut])
def listar_cobros(
    estado: EstadoCobro | None = None,
    limite: int = Query(50, ge=1, le=200),
    desde: int = Query(0, ge=0, le=1_000_000),
    db: Session = Depends(get_db),
):
    consulta = select(Cobro).order_by(Cobro.id)
    if estado:
        consulta = consulta.where(Cobro.estado == estado.value)
    return db.scalars(consulta.offset(desde).limit(limite)).all()


@router.get("/{referencia}", response_model=CobroOut, responses=errores(404))
def obtener_cobro(referencia: str, db: Session = Depends(get_db)):
    cobro = db.scalar(select(Cobro).where(Cobro.referencia == referencia))
    if not cobro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cobro no encontrado")
    return cobro
