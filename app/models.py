"""Modelos de SQLAlchemy: una clase por tabla."""

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.logica.estados import EstadoCobro


def ahora() -> datetime:
    return datetime.now(timezone.utc)


class Cobro(Base):
    __tablename__ = "cobros"
    __table_args__ = (CheckConstraint("monto > 0", name="ck_cobros_monto_positivo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # UNIQUE: la base garantiza que una misma clave nunca genere dos cobros,
    # incluso si llegan dos pedidos idénticos al mismo tiempo.
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    huella_pedido: Mapped[str] = mapped_column(String(64))
    referencia: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    monto: Mapped[int]  # pesos chilenos: entero, nunca float
    estado: Mapped[str] = mapped_column(String(20), default=EstadoCobro.PENDIENTE.value)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=ahora, onupdate=ahora
    )

    eventos: Mapped[list["EventoWebhook"]] = relationship(back_populates="cobro")


class EventoWebhook(Base):
    __tablename__ = "eventos_webhook"

    # El id lo pone el procesador. Guardarlo permite ignorar avisos repetidos.
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    tipo: Mapped[str] = mapped_column(String(50))
    cobro_id: Mapped[int] = mapped_column(ForeignKey("cobros.id"))
    recibido_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)

    cobro: Mapped[Cobro] = relationship(back_populates="eventos")
