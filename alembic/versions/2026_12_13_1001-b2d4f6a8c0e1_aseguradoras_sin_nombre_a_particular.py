"""aseguradoras sin nombre a Particular

Revision ID: b2d4f6a8c0e1
Revises: a1c3e5f7b9d2
Create Date: 2026-12-13 10:01:00

Único cambio a datos existentes, acordado aparte: las cirugías guardadas sin aseguradora ("No", vacío, NULL,
"Sin aseguradora") pasan a "Particular", el valor que se guarda desde la nueva versión. No cambia el esquema.
La comparación ignora mayúsculas porque la collation de la columna es utf8mb4_unicode_ci.
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b2d4f6a8c0e1'
down_revision: Union[str, Sequence[str], None] = 'a1c3e5f7b9d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "UPDATE cirugias SET aseguradora = 'Particular' "
        "WHERE aseguradora IS NULL OR TRIM(aseguradora) IN ('', 'No', 'Sin aseguradora', 'Particular')"
    )


def downgrade() -> None:
    # No se puede saber qué valor tenía cada fila ("No", vacío o NULL). "Particular" también es válido
    # para la versión anterior, así que no hace falta revertir nada.
    pass
