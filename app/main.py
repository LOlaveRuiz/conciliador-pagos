"""Punto de entrada de la API."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.routers import cobros, conciliacion, webhooks

app = FastAPI(
    title="Conciliador de pagos",
    description=(
        "API de cobros con idempotencia, webhooks firmados del procesador "
        "y conciliación contra su reporte diario."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cobros.router)
app.include_router(webhooks.router)
app.include_router(conciliacion.router)


@app.get("/salud", tags=["sistema"])
def salud():
    return {"estado": "ok"}
