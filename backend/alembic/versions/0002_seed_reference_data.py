"""Seed reference values explicitly listed in the technical assignment

Revision ID: 0002_seed_reference_data
Revises: 0001_initial_schema
Create Date: 2026-12-16
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_seed_reference_data"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLES = ("администратор", "регистратор", "медработник")
EXAM_STATUSES = ("запланирован", "завершен", "неявка")
SERVICE_TYPES = ("анализ", "процедура")
ASSIGNMENT_STATUSES = ("назначено", "выполнено")


def _insert_values(table: str, column: str, values: tuple[str, ...]) -> None:
    for value in values:
        op.execute(
            sa.text(f"INSERT INTO {table} ({column}) VALUES (:value) ON CONFLICT ({column}) DO NOTHING").bindparams(
                value=value
            )
        )


def upgrade() -> None:
    _insert_values("roles", "role_name", ROLES)
    _insert_values("exam_statuses", "name", EXAM_STATUSES)
    _insert_values("service_types", "name", SERVICE_TYPES)
    _insert_values("assignment_statuses", "name", ASSIGNMENT_STATUSES)


def downgrade() -> None:
    for table, column, values in (
        ("roles", "role_name", ROLES),
        ("exam_statuses", "name", EXAM_STATUSES),
        ("service_types", "name", SERVICE_TYPES),
        ("assignment_statuses", "name", ASSIGNMENT_STATUSES),
    ):
        for value in values:
            op.execute(
                sa.text(f"DELETE FROM {table} WHERE {column} = :value").bindparams(value=value)
            )
