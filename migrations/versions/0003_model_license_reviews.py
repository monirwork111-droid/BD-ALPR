"""Add version-scoped model license evidence and approval records."""

from alembic import op
import sqlalchemy as sa

revision = "0003_model_license_reviews"
down_revision = "0002_pipeline_report_payloads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_license_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("package_id", sa.String(length=128), nullable=False),
        sa.Column("version", sa.String(length=128), nullable=False),
        sa.Column("license_id", sa.String(length=128), nullable=False),
        sa.Column("license_name", sa.String(length=256), nullable=False),
        sa.Column("license_url", sa.String(length=2048), nullable=False),
        sa.Column("rights_summary", sa.Text(), nullable=False),
        sa.Column("commercial_use_allowed", sa.Boolean(), nullable=False),
        sa.Column("redistribution_allowed", sa.Boolean(), nullable=False),
        sa.Column("attribution_required", sa.Boolean(), nullable=False),
        sa.Column("evidence_reference", sa.String(length=2048), nullable=False),
        sa.Column("evidence_sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("submitted_by", sa.String(length=128), nullable=False),
        sa.Column("reviewed_by", sa.String(length=128), nullable=True),
        sa.Column("review_comment", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_model_license_reviews_status"),
        sa.CheckConstraint("length(evidence_sha256) = 64", name="ck_model_license_reviews_evidence_sha256"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("package_id", "version", name="uq_model_license_reviews_package_version"),
    )
    op.create_index("ix_model_license_reviews_status", "model_license_reviews", ["status"])


def downgrade() -> None:
    op.drop_index("ix_model_license_reviews_status", table_name="model_license_reviews")
    op.drop_table("model_license_reviews")
