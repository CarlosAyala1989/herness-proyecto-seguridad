"""Añadir permisos para procesos y registros del sistema.

Revisión: 0012. Revisión anterior: 0011.
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    permisos = sa.table(
        "permisos",
        sa.column("id_permiso", sa.BigInteger()),
        sa.column("codigo", sa.String()),
        sa.column("descripcion", sa.String()),
    )
    asociaciones = sa.table(
        "roles_permisos",
        sa.column("id_rol", sa.BigInteger()),
        sa.column("id_permiso", sa.BigInteger()),
    )
    op.bulk_insert(
        permisos,
        [
            {
                "id_permiso": 27,
                "codigo": "gestionar_procesos",
                "descripcion": "Detener procesos remotos con confirmación e identidad de inicio.",
            },
            {
                "id_permiso": 28,
                "codigo": "consultar_registros",
                "descripcion": "Consultar eventos recientes de servidores.",
            },
        ],
    )
    op.bulk_insert(asociaciones, [{"id_rol": 1, "id_permiso": 27}, {"id_rol": 1, "id_permiso": 28}])


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM roles_permisos WHERE id_permiso IN (27, 28)"))
    op.execute(sa.text("DELETE FROM permisos WHERE id_permiso IN (27, 28)"))
