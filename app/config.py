"""Configuración leída desde variables de entorno (nunca escrita en el código)."""

import os

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql+psycopg://app:app@localhost:5432/conciliador"
)
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "secreto-de-desarrollo")
CORS_ORIGINS = [o for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o]
