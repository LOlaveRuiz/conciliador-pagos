"""Fixtures compartidas: una base SQLite en memoria, nueva para cada test."""

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import config
from app.db import Base, get_db
from app.logica.firma import firmar
from app.main import app


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    SesionPrueba = sessionmaker(bind=engine, expire_on_commit=False)

    def get_db_prueba():
        db = SesionPrueba()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = get_db_prueba
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


@pytest.fixture
def crear_cobro(client):
    """Crea un cobro y devuelve el JSON de la respuesta."""

    def _crear(referencia="ORD-1", monto=5990, clave=None):
        r = client.post(
            "/cobros",
            json={"referencia": referencia, "monto": monto},
            headers={"Idempotency-Key": clave or f"clave-{referencia}"},
        )
        assert r.status_code == 201, r.text
        return r.json()

    return _crear


@pytest.fixture
def enviar_evento(client):
    """Envía un webhook correctamente firmado."""

    def _enviar(evento_id, tipo, referencia, firma=None):
        cuerpo = json.dumps({"id": evento_id, "tipo": tipo, "referencia": referencia}).encode()
        return client.post(
            "/webhooks/procesador",
            content=cuerpo,
            headers={
                "Content-Type": "application/json",
                "X-Firma": firma if firma is not None else firmar(cuerpo, config.WEBHOOK_SECRET),
            },
        )

    return _enviar
