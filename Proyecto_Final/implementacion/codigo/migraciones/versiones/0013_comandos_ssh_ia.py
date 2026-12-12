"""Autorizar scripts SSH explícitos al administrador.

Revisión: 0013. Revisión anterior: 0012.
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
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
                "id_permiso": 29,
                "codigo": "ejecutar_comandos_ssh",
                "descripcion": "Ejecutar scripts explícitos por SSH con confirmación y auditoría.",
            }
        ],
    )
    op.bulk_insert(asociaciones, [{"id_rol": 1, "id_permiso": 29}])


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM roles_permisos WHERE id_permiso = 29"))
    op.execute(sa.text("DELETE FROM permisos WHERE id_permiso = 29"))
