"""Máquina de estados de un cobro.

Lógica pura: no sabe nada de HTTP ni de base de datos, por eso se testea en milisegundos.
"""

from enum import StrEnum


class EstadoCobro(StrEnum):
    PENDIENTE = "pendiente"
    PAGADO = "pagado"
    RECHAZADO = "rechazado"
    REEMBOLSADO = "reembolsado"


TRANSICIONES: dict[EstadoCobro, set[EstadoCobro]] = {
    EstadoCobro.PENDIENTE: {EstadoCobro.PAGADO, EstadoCobro.RECHAZADO},
    EstadoCobro.PAGADO: {EstadoCobro.REEMBOLSADO},
    EstadoCobro.RECHAZADO: set(),
    EstadoCobro.REEMBOLSADO: set(),
}


class TransicionInvalida(Exception):
    """Se intentó mover un cobro a un estado no permitido."""


def cambiar_estado(actual: EstadoCobro, nuevo: EstadoCobro) -> EstadoCobro:
    """Devuelve el nuevo estado si la transición es válida; si no, lanza TransicionInvalida."""
    if nuevo not in TRANSICIONES[actual]:
        raise TransicionInvalida(f"No se puede pasar de '{actual}' a '{nuevo}'")
    return nuevo
