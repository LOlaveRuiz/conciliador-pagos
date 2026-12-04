"""crea tablas cobros y eventos_webhook

Revision ID: 0001
Revises:
Create Date: 2026-12-04
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "cobros",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("idempotency_key", sa.String(100), nullable=False),
        sa.Column("huella_pedido", sa.String(64), nullable=False),
        sa.Column("referencia", sa.String(50), nullable=False),
        sa.Column("monto", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("creado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("monto > 0", name="ck_cobros_monto_positivo"),
    )
    op.create_index("ix_cobros_idempotency_key", "cobros", ["idempotency_key"], unique=True)
    op.create_index("ix_cobros_referencia", "cobros", ["referencia"], unique=True)

    op.create_table(
        "eventos_webhook",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("tipo", sa.String(50), nullable=False),
        sa.Column("cobro_id", sa.Integer(), sa.ForeignKey("cobros.id"), nullable=False),
        sa.Column("recibido_en", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("eventos_webhook")
    op.drop_index("ix_cobros_referencia", table_name="cobros")
    op.drop_index("ix_cobros_idempotency_key", table_name="cobros")
    op.drop_table("cobros")
