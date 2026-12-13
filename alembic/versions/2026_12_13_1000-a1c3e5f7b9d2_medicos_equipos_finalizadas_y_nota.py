"""medicos, equipos, finalizadas y nota postquirurgica

Revision ID: a1c3e5f7b9d2
Revises: 6592a85a430e
Create Date: 2026-12-13 10:00:00

Solo agrega: tablas nuevas (medicos, equipos, cirugia_equipos, configuracion) y columnas que admiten NULL en
cirugias (medicoId, finalizadaEn, notaPostquirurgica). No modifica ningún dato existente: las cirugías anteriores
conservan su cirujano como texto, sin médico, equipos, hora de finalización ni nota.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1c3e5f7b9d2'
down_revision: Union[str, Sequence[str], None] = '6592a85a430e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UTF8 = {"mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}


def upgrade() -> None:
    op.create_table(
        'medicos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nombre', sa.String(length=150), nullable=False),
        sa.Column('especialidad', sa.String(length=150), nullable=False),
        sa.Column('activo', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('creadoEn', sa.DateTime(), nullable=False),
        sa.Column('actualizadoEn', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre', name='uq_medicos_nombre'),
        **UTF8,
    )
    op.create_table(
        'equipos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nombre', sa.String(length=500), nullable=False),
        sa.Column('activo', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('creadoEn', sa.DateTime(), nullable=False),
        sa.Column('actualizadoEn', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        **UTF8,
    )
    op.create_table(
        'cirugia_equipos',
        sa.Column('cirugiaId', sa.Integer(), nullable=False),
        sa.Column('equipoId', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['cirugiaId'], ['cirugias.id'], name='fk_cirugia_equipos_cirugia', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['equipoId'], ['equipos.id'], name='fk_cirugia_equipos_equipo'),
        sa.PrimaryKeyConstraint('cirugiaId', 'equipoId'),
        **UTF8,
    )
    op.create_table(
        'configuracion',
        sa.Column('clave', sa.String(length=50), nullable=False),
        sa.Column('valor', sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint('clave'),
        **UTF8,
    )
    op.add_column('cirugias', sa.Column('medicoId', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_cirugias_medico', 'cirugias', 'medicos', ['medicoId'], ['id'])
    op.add_column('cirugias', sa.Column('finalizadaEn', sa.DateTime(), nullable=True))
    op.add_column('cirugias', sa.Column('notaPostquirurgica', sa.Text(), nullable=True))


def downgrade() -> None:
    # Se pierden los catálogos, los equipos de cada cirugía, las notas y las horas de finalización.
    # El nombre del cirujano sigue en cirugias.cirujano.
    op.drop_column('cirugias', 'notaPostquirurgica')
    op.drop_column('cirugias', 'finalizadaEn')
    op.drop_constraint('fk_cirugias_medico', 'cirugias', type_='foreignkey')
    op.drop_column('cirugias', 'medicoId')
    op.drop_table('configuracion')
    op.drop_table('cirugia_equipos')
    op.drop_table('equipos')
    op.drop_table('medicos')
