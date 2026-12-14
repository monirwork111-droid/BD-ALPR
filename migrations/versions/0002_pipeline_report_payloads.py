"""Persist complete stage payloads and explicit unimplemented run states."""

import sqlalchemy as sa
from alembic import op

revision = "0002_pipeline_report_payloads"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("processing_runs") as batch:
        batch.drop_constraint("ck_processing_runs_status", type_="check")
        batch.create_check_constraint(
            "ck_processing_runs_status",
            "status IN ('queued', 'running', 'completed', 'failed', "
            "'review_required', 'not_implemented', 'cancelled')",
        )

    with op.batch_alter_table("stage_executions") as batch:
        batch.add_column(
            sa.Column(
                "data_json",
                sa.JSON(),
                nullable=False,
                server_default=sa.text("'{}'"),
            )
        )
        batch.add_column(
            sa.Column(
                "metrics_json",
                sa.JSON(),
                nullable=False,
                server_default=sa.text("'{}'"),
            )
        )
        batch.drop_constraint("ck_stage_executions_status", type_="check")
        batch.create_check_constraint(
            "ck_stage_executions_status",
            "status IN ('pending', 'running', 'completed', 'failed', "
            "'skipped', 'review_required', 'not_implemented')",
        )


def downgrade() -> None:
    op.execute(
        "UPDATE stage_executions SET status = 'failed' "
        "WHERE status = 'not_implemented'"
    )
    op.execute(
        "UPDATE processing_runs SET status = 'failed' "
        "WHERE status = 'not_implemented'"
    )
    with op.batch_alter_table("stage_executions") as batch:
        batch.drop_constraint("ck_stage_executions_status", type_="check")
        batch.create_check_constraint(
            "ck_stage_executions_status",
            "status IN ('pending', 'running', 'completed', 'failed', "
            "'skipped', 'review_required')",
        )
        batch.drop_column("metrics_json")
        batch.drop_column("data_json")

    with op.batch_alter_table("processing_runs") as batch:
        batch.drop_constraint("ck_processing_runs_status", type_="check")
        batch.create_check_constraint(
            "ck_processing_runs_status",
            "status IN ('queued', 'running', 'completed', 'failed', "
            "'review_required', 'cancelled')",
        )
