"""Tests de la API de cobros, con foco en la idempotencia."""


def test_crea_cobro_pendiente(crear_cobro):
    cobro = crear_cobro("ORD-1", 5990)
    assert cobro["estado"] == "pendiente"
    assert cobro["monto"] == 5990


def test_mismo_pedido_dos_veces_crea_un_solo_cobro(client):
    pedido = {
        "json": {"referencia": "ORD-1", "monto": 5990},
        "headers": {"Idempotency-Key": "abc-12345"},
    }

    primero = client.post("/cobros", **pedido)
    segundo = client.post("/cobros", **pedido)

    assert primero.status_code == 201
    assert segundo.status_code == 200
    assert segundo.headers["Idempotent-Replayed"] == "true"
    assert primero.json()["id"] == segundo.json()["id"]
    assert len(client.get("/cobros").json()) == 1


def test_misma_clave_con_otros_datos_es_rechazada(client):
    headers = {"Idempotency-Key": "abc-12345"}
    client.post("/cobros", json={"referencia": "ORD-1", "monto": 5990}, headers=headers)

    r = client.post("/cobros", json={"referencia": "ORD-1", "monto": 9999}, headers=headers)
    assert r.status_code == 422


def test_sin_idempotency_key_es_rechazado(client):
    r = client.post("/cobros", json={"referencia": "ORD-1", "monto": 5990})
    assert r.status_code == 422


def test_referencia_repetida_con_otra_clave_da_409(crear_cobro, client):
    crear_cobro("ORD-1", clave="clave-uno-123")
    r = client.post(
        "/cobros",
        json={"referencia": "ORD-1", "monto": 5990},
        headers={"Idempotency-Key": "clave-dos-456"},
    )
    assert r.status_code == 409


def test_monto_cero_o_negativo_es_rechazado(client):
    for monto in (0, -100):
        r = client.post(
            "/cobros",
            json={"referencia": "ORD-1", "monto": monto},
            headers={"Idempotency-Key": f"clave-{monto}-xyz"},
        )
        assert r.status_code == 422


def test_obtener_cobro_inexistente_da_404(client):
    assert client.get("/cobros/NO-EXISTE").status_code == 404


def test_listar_filtra_por_estado(crear_cobro, enviar_evento, client):
    crear_cobro("ORD-1")
    crear_cobro("ORD-2")
    enviar_evento("evt_1", "pago.aprobado", "ORD-1")

    pagados = client.get("/cobros", params={"estado": "pagado"}).json()
    assert [c["referencia"] for c in pagados] == ["ORD-1"]
