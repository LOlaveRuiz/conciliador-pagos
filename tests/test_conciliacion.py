"""Tests del endpoint de conciliación."""


def subir(client, contenido: str):
    return client.post(
        "/conciliaciones",
        files={"archivo": ("reporte.csv", contenido.encode(), "text/csv")},
    )


def preparar_pagados(crear_cobro, enviar_evento, cobros: dict[str, int]):
    for i, (ref, monto) in enumerate(cobros.items()):
        crear_cobro(ref, monto)
        enviar_evento(f"evt_{i}", "pago.aprobado", ref)


def test_reporte_que_cuadra(client, crear_cobro, enviar_evento):
    preparar_pagados(crear_cobro, enviar_evento, {"ORD-1": 5990, "ORD-2": 12500})

    r = subir(client, "referencia,monto\nORD-1,5990\nORD-2,12500\n")
    assert r.status_code == 200
    assert r.json()["cuadra"] is True
    assert r.json()["conciliados"] == 2


def test_reporte_con_diferencias(client, crear_cobro, enviar_evento):
    preparar_pagados(crear_cobro, enviar_evento, {"ORD-1": 5990, "ORD-2": 12500, "ORD-3": 3200})

    r = subir(client, "referencia,monto\nORD-1,5990\nORD-2,12000\nORD-9,4100\n")
    cuerpo = r.json()
    motivos = {d["referencia"]: d["motivo"] for d in cuerpo["diferencias"]}

    assert cuerpo["cuadra"] is False
    assert motivos == {
        "ORD-2": "monto_distinto",
        "ORD-3": "falta_en_procesador",
        "ORD-9": "falta_en_interno",
    }


def test_solo_concilia_cobros_pagados(client, crear_cobro):
    crear_cobro("ORD-1", 5990)  # queda pendiente: no debe entrar en la conciliación
    r = subir(client, "referencia,monto\n")
    assert r.json()["cuadra"] is True


def test_csv_mal_formado_da_422(client):
    assert subir(client, "ref,valor\nA,1\n").status_code == 422


def test_csv_con_bom_de_excel_se_lee_bien(client):
    r = subir(client, "﻿referencia,monto\n")
    assert r.status_code == 200
