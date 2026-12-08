"""Tests de la lógica pura: sin HTTP ni base de datos."""

import pytest

from app.logica.conciliacion import (
    FALTA_EN_INTERNO,
    FALTA_EN_PROCESADOR,
    MONTO_DISTINTO,
    ArchivoInvalido,
    conciliar,
    leer_csv_procesador,
)
from app.logica.estados import EstadoCobro as E
from app.logica.estados import TransicionInvalida, cambiar_estado
from app.logica.firma import firma_valida, firmar

# ---------- Estados ----------


@pytest.mark.parametrize(
    "actual, nuevo",
    [(E.PENDIENTE, E.PAGADO), (E.PENDIENTE, E.RECHAZADO), (E.PAGADO, E.REEMBOLSADO)],
)
def test_transiciones_validas(actual, nuevo):
    assert cambiar_estado(actual, nuevo) == nuevo


@pytest.mark.parametrize(
    "actual, nuevo",
    [
        (E.RECHAZADO, E.PAGADO),
        (E.REEMBOLSADO, E.PAGADO),
        (E.PENDIENTE, E.REEMBOLSADO),
        (E.PAGADO, E.PAGADO),
    ],
)
def test_transiciones_invalidas(actual, nuevo):
    with pytest.raises(TransicionInvalida):
        cambiar_estado(actual, nuevo)


# ---------- Conciliación ----------


def test_todo_cuadra():
    r = conciliar({"A": 100, "B": 200}, {"A": 100, "B": 200})
    assert r.cuadra
    assert r.conciliados == 2
    assert r.total_interno == r.total_procesador == 300


def test_detecta_los_tres_tipos_de_diferencia():
    interno = {"A": 100, "B": 200, "C": 300}
    procesador = {"A": 100, "B": 250, "D": 400}
    r = conciliar(interno, procesador)

    motivos = {d.referencia: d.motivo for d in r.diferencias}
    assert motivos == {"B": MONTO_DISTINTO, "C": FALTA_EN_PROCESADOR, "D": FALTA_EN_INTERNO}
    assert r.conciliados == 1
    assert not r.cuadra


def test_ambos_lados_vacios_cuadra():
    assert conciliar({}, {}).cuadra


def test_diferencias_ordenadas_por_referencia():
    r = conciliar({"Z": 1, "A": 1}, {})
    assert [d.referencia for d in r.diferencias] == ["A", "Z"]


def test_lee_csv_valido():
    assert leer_csv_procesador("referencia,monto\nA,100\nB,200\n") == {"A": 100, "B": 200}


@pytest.mark.parametrize(
    "contenido",
    [
        "ref,valor\nA,100\n",  # columnas incorrectas
        "referencia,monto\nA,abc\n",  # monto no numérico
        "referencia,monto\nA,100\nA,200\n",  # referencia repetida
        "referencia,monto\n,100\n",  # referencia vacía
    ],
)
def test_rechaza_csv_invalido(contenido):
    with pytest.raises(ArchivoInvalido):
        leer_csv_procesador(contenido)


# ---------- Firma ----------


def test_firma_correcta_es_valida():
    cuerpo = b'{"id": "evt_1"}'
    assert firma_valida(cuerpo, firmar(cuerpo, "secreto"), "secreto")


def test_firma_con_otro_secreto_es_invalida():
    cuerpo = b'{"id": "evt_1"}'
    assert not firma_valida(cuerpo, firmar(cuerpo, "otro"), "secreto")


def test_cuerpo_alterado_invalida_la_firma():
    firma = firmar(b'{"monto": 100}', "secreto")
    assert not firma_valida(b'{"monto": 999}', firma, "secreto")


def test_sin_firma_es_invalida():
    assert not firma_valida(b"{}", None, "secreto")


def test_csv_mal_formado_lanza_archivo_invalido():
    # Regresión: un retorno de carro suelto hacía que csv.Error escapara como error 500.
    import pytest
    from app.logica.conciliacion import ArchivoInvalido, leer_csv_procesador

    with pytest.raises(ArchivoInvalido):
        leer_csv_procesador("referencia,monto\n\r\x00\r\n")
