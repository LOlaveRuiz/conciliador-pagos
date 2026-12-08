"""Conciliación de los cobros pagados contra el reporte CSV del procesador."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.logica.conciliacion import ArchivoInvalido, conciliar, leer_csv_procesador
from app.logica.estados import EstadoCobro
from app.models import Cobro
from app.schemas import ConciliacionOut, DiferenciaOut, errores

router = APIRouter(prefix="/conciliaciones", tags=["conciliación"])

TAMANO_MAXIMO = 5 * 1024 * 1024  # 5 MB


@router.post("", response_model=ConciliacionOut, responses=errores(400, 413, 422))
def conciliar_reporte(
    archivo: UploadFile = File(description="CSV del procesador con columnas referencia,monto"),
    db: Session = Depends(get_db),
):
    # Endpoint síncrono: la consulta a la base no bloquea el resto del servidor.
    datos = archivo.file.read(TAMANO_MAXIMO + 1)
    if len(datos) > TAMANO_MAXIMO:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "El archivo supera 5 MB")

    try:
        procesador = leer_csv_procesador(datos.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise HTTPException(422, "El archivo debe estar en UTF-8")
    except ArchivoInvalido as error:
        raise HTTPException(422, str(error))

    pagados = db.execute(
        select(Cobro.referencia, Cobro.monto).where(Cobro.estado == EstadoCobro.PAGADO.value)
    ).all()
    interno = {referencia: monto for referencia, monto in pagados}

    resultado = conciliar(interno, procesador)
    return ConciliacionOut(
        cuadra=resultado.cuadra,
        total_interno=resultado.total_interno,
        total_procesador=resultado.total_procesador,
        conciliados=resultado.conciliados,
        diferencias=[DiferenciaOut(**d.__dict__) for d in resultado.diferencias],
    )
