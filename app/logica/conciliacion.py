"""Conciliación entre los cobros registrados internamente y el reporte del procesador de pagos.

Lógica pura: recibe diccionarios {referencia: monto} y devuelve las diferencias.
"""

import csv
import io
from dataclasses import dataclass, field


@dataclass
class Diferencia:
    referencia: str
    monto_interno: int | None
    monto_procesador: int | None
    motivo: str


@dataclass
class ResultadoConciliacion:
    total_interno: int = 0
    total_procesador: int = 0
    conciliados: int = 0
    diferencias: list[Diferencia] = field(default_factory=list)

    @property
    def cuadra(self) -> bool:
        return not self.diferencias


FALTA_EN_PROCESADOR = "falta_en_procesador"
FALTA_EN_INTERNO = "falta_en_interno"
MONTO_DISTINTO = "monto_distinto"


def conciliar(interno: dict[str, int], procesador: dict[str, int]) -> ResultadoConciliacion:
    """Compara ambos lados y clasifica cada referencia que no calza."""
    resultado = ResultadoConciliacion(
        total_interno=sum(interno.values()),
        total_procesador=sum(procesador.values()),
    )

    for ref in sorted(interno.keys() | procesador.keys()):
        en_interno = ref in interno
        en_procesador = ref in procesador

        if en_interno and not en_procesador:
            resultado.diferencias.append(Diferencia(ref, interno[ref], None, FALTA_EN_PROCESADOR))
        elif en_procesador and not en_interno:
            resultado.diferencias.append(Diferencia(ref, None, procesador[ref], FALTA_EN_INTERNO))
        elif interno[ref] != procesador[ref]:
            resultado.diferencias.append(
                Diferencia(ref, interno[ref], procesador[ref], MONTO_DISTINTO)
            )
        else:
            resultado.conciliados += 1

    return resultado


class ArchivoInvalido(Exception):
    """El CSV del procesador no tiene el formato esperado."""


def leer_csv_procesador(contenido: str) -> dict[str, int]:
    """Lee un CSV con columnas `referencia,monto` y devuelve {referencia: monto}.

    Lanza ArchivoInvalido si faltan columnas, hay montos no numéricos, referencias repetidas
    o el archivo está mal formado.
    """
    try:
        return _leer_csv(contenido)
    except csv.Error as error:
        # Antes este error escapaba y la API respondía 500 (encontrado por Schemathesis).
        raise ArchivoInvalido(f"CSV mal formado: {error}") from error


def _leer_csv(contenido: str) -> dict[str, int]:
    lector = csv.DictReader(io.StringIO(contenido))
    columnas = set(lector.fieldnames or [])
    if not {"referencia", "monto"} <= columnas:
        raise ArchivoInvalido("El CSV debe tener las columnas 'referencia' y 'monto'")

    registros: dict[str, int] = {}
    for numero_linea, fila in enumerate(lector, start=2):
        ref = (fila["referencia"] or "").strip()
        if not ref:
            raise ArchivoInvalido(f"Línea {numero_linea}: referencia vacía")
        try:
            monto = int(fila["monto"])
        except (TypeError, ValueError):
            raise ArchivoInvalido(f"Línea {numero_linea}: monto inválido '{fila['monto']}'")
        if ref in registros:
            raise ArchivoInvalido(f"Línea {numero_linea}: referencia repetida '{ref}'")
        registros[ref] = monto
    return registros
