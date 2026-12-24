"""Add deployment concurrency claims.

Revision ID: 7dc9587ae511
Revises: eabe8d83132d
Create Date: 2026-12-24
"""

import json
from uuid import UUID, uuid4

import sqlalchemy as sa
from alembic import op

revision = "7dc9587ae511"
down_revision = "eabe8d83132d"
branch_labels = None
depends_on = None


def _backfill_claims(connection) -> None:
    from prefect.server.concurrency.lease_storage import get_concurrency_lease_storage
    from prefect.utilities.asyncutils import run_coro_as_sync

    current_leases = connection.execute(
        sa.text(
            """
            SELECT flow_run.state_type, flow_run_state.state_details
            FROM flow_run
            JOIN flow_run_state ON flow_run.state_id = flow_run_state.id
            WHERE flow_run.state_type IN
                  ('PENDING', 'RUNNING', 'CANCELLING', 'PAUSED', 'SCHEDULED')
            """
        )
    )
    for run in current_leases:
        details = run.state_details
        if isinstance(details, str):
            details = json.loads(details)
        if not isinstance(details, dict):
            continue
        if run.state_type == "PAUSED" and details.get("pause_reschedule", False):
            continue
        lease_id = details.get("deployment_concurrency_lease_id")
        if lease_id is None:
            continue

        # The lease is the source of truth for the limit that acquired the
        # slots. A deployment may have been reconfigured since this state was
        # entered, so never infer this association from deployment config.
        lease = run_coro_as_sync(
            get_concurrency_lease_storage().read_lease(UUID(str(lease_id)))
        )
        if lease is None or len(lease.resource_ids) != 1:
            continue
        connection.execute(
            sa.text(
                """
                INSERT INTO deployment_concurrency_claim
                    (id, lease_id, concurrency_limit_id, slots, released)
                VALUES (:id, :lease_id, :concurrency_limit_id, 1, false)
                ON CONFLICT (lease_id) DO NOTHING
                """
            ),
            {
                "id": str(uuid4()),
                "lease_id": str(UUID(str(lease_id))),
                "concurrency_limit_id": str(lease.resource_ids[0]),
            },
        )


def upgrade() -> None:
    op.create_table(
        "deployment_concurrency_claim",
        sa.Column("lease_id", sa.Uuid(), nullable=False),
        sa.Column("concurrency_limit_id", sa.Uuid(), nullable=False),
        sa.Column("slots", sa.Integer(), nullable=False),
        sa.Column("released", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "slots > 0", name="ck_deployment_concurrency_claim__slots_positive"
        ),
        sa.ForeignKeyConstraint(
            ["concurrency_limit_id"],
            ["concurrency_limit_v2.id"],
            name="fk_deployment_concurrency_claim__concurrency_limit_id__concurrency_limit_v2",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_deployment_concurrency_claim"),
        sa.UniqueConstraint(
            "lease_id", name="uq_deployment_concurrency_claim__lease_id"
        ),
    )
    op.create_index(
        "ix_deployment_concurrency_claim__concurrency_limit_id",
        "deployment_concurrency_claim",
        ["concurrency_limit_id"],
    )

    _backfill_claims(op.get_bind())


def downgrade() -> None:
    op.drop_index(
        "ix_deployment_concurrency_claim__concurrency_limit_id",
        table_name="deployment_concurrency_claim",
    )
    op.drop_table("deployment_concurrency_claim")
