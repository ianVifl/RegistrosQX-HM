"""cancelacion de cirugias

Revision ID: 6592a85a430e
Revises: c99e125e9075
Create Date: 2026-10-31 14:04:59.439170

Agrega motivoCancelacion. Las cirugías ya no se borran: se cancelan (estatus CANCELADA) con un motivo.
Solo agrega una columna que admite NULL, así que no toca los datos existentes.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6592a85a430e'
down_revision: Union[str, Sequence[str], None] = 'c99e125e9075'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('cirugias', sa.Column('motivoCancelacion', sa.Text(), nullable=True))


def downgrade() -> None:
    # Sin la columna, una cancelada perdería su motivo: se regresan a PROGRAMADA (el motivo sigue en la bitácora).
    op.execute("UPDATE cirugias SET estatus = 'PROGRAMADA' WHERE estatus = 'CANCELADA'")
    op.drop_column('cirugias', 'motivoCancelacion')
