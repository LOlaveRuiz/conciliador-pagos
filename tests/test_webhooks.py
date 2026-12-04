"""Tests de los webhooks del procesador."""


def test_pago_aprobado_marca_el_cobro_como_pagado(crear_cobro, enviar_evento):
    crear_cobro("ORD-1")
    r = enviar_evento("evt_1", "pago.aprobado", "ORD-1")

    assert r.status_code == 200
    assert r.json()["procesado"] is True
    assert r.json()["cobro"]["estado"] == "pagado"


def test_evento_repetido_se_ignora(crear_cobro, enviar_evento):
    crear_cobro("ORD-1")
    enviar_evento("evt_1", "pago.aprobado", "ORD-1")

    r = enviar_evento("evt_1", "pago.aprobado", "ORD-1")
    assert r.status_code == 200
    assert r.json()["duplicado"] is True
    assert r.json()["procesado"] is False


def test_firma_invalida_da_401(crear_cobro, enviar_evento):
    crear_cobro("ORD-1")
    r = enviar_evento("evt_1", "pago.aprobado", "ORD-1", firma="firma-falsa")
    assert r.status_code == 401


def test_sin_firma_da_401(crear_cobro, enviar_evento):
    crear_cobro("ORD-1")
    assert enviar_evento("evt_1", "pago.aprobado", "ORD-1", firma="").status_code == 401


def test_transicion_invalida_da_409(crear_cobro, enviar_evento):
    crear_cobro("ORD-1")
    enviar_evento("evt_1", "pago.rechazado", "ORD-1")

    r = enviar_evento("evt_2", "pago.aprobado", "ORD-1")
    assert r.status_code == 409


def test_reembolso_despues_de_pago(crear_cobro, enviar_evento):
    crear_cobro("ORD-1")
    enviar_evento("evt_1", "pago.aprobado", "ORD-1")
    r = enviar_evento("evt_2", "pago.reembolsado", "ORD-1")
    assert r.json()["cobro"]["estado"] == "reembolsado"


def test_cobro_inexistente_da_404(enviar_evento):
    assert enviar_evento("evt_1", "pago.aprobado", "NO-EXISTE").status_code == 404


def test_tipo_de_evento_desconocido_da_422(crear_cobro, enviar_evento):
    crear_cobro("ORD-1")
    assert enviar_evento("evt_1", "pago.inventado", "ORD-1").status_code == 422
