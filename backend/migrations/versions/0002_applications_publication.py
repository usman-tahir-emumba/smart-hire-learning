from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_applications_publication"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

application_status = postgresql.ENUM(
    "active", "hired", "rejected", "withdrawn", name="application_status", create_type=False
)
description_section_kind = postgresql.ENUM(
    "overview",
    "requirement",
    "responsibility",
    "benefit",
    name="description_section_kind",
    create_type=False,
)
part_one_job_status = postgresql.ENUM(
    "draft", "published", "closed", name="job_status", create_type=False
)


def uuid_primary_key() -> sa.Column[Any]:
    return sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()"))


def timestamp_column(name: str) -> sa.Column[Any]:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def empty_text_array_column(name: str) -> sa.Column[Any]:
    return sa.Column(
        name,
        postgresql.ARRAY(sa.Text()),
        nullable=False,
        server_default=sa.text("'{}'::text[]"),
    )


def upgrade() -> None:
    op.execute("ALTER TYPE job_status ADD VALUE IF NOT EXISTS 'processing' BEFORE 'published'")
    op.execute("ALTER TYPE job_status ADD VALUE IF NOT EXISTS 'failed' AFTER 'published'")
    bind = op.get_bind()
    application_status.create(bind)
    description_section_kind.create(bind)

    op.add_column(
        "jobs",
        sa.Column("publication_attempt", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("jobs", sa.Column("publication_error", sa.Text(), nullable=True))
    op.add_column("jobs", empty_text_array_column("extracted_skills"))
    op.add_column("jobs", empty_text_array_column("keywords"))
    op.create_check_constraint("ck_jobs_publication_attempt", "jobs", "publication_attempt >= 0")
    op.create_index(
        "ix_jobs_extracted_skills", "jobs", ["extracted_skills"], postgresql_using="gin"
    )
    op.create_index("ix_jobs_keywords", "jobs", ["keywords"], postgresql_using="gin")

    op.create_table(
        "job_description_sections",
        uuid_primary_key(),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("kind", description_section_kind, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_job_description_sections"),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["jobs.id"],
            name="fk_job_description_sections_job_id_jobs",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("position >= 1", name="ck_job_description_sections_position"),
        sa.UniqueConstraint(
            "job_id", "position", name="uq_job_description_sections_job_id_position"
        ),
    )

    op.create_table(
        "applications",
        uuid_primary_key(),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), nullable=False),
        sa.Column("status", application_status, nullable=False, server_default="active"),
        sa.Column("current_stage_id", sa.Uuid(), nullable=False),
        sa.Column("cover_letter", sa.Text(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        timestamp_column("created_at"),
        timestamp_column("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_applications"),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name="fk_applications_job_id_jobs", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            name="fk_applications_candidate_id_candidates",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["current_stage_id"],
            ["job_hiring_stages.id"],
            name="fk_applications_current_stage_id_job_hiring_stages",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("candidate_id", "job_id", name="uq_applications_candidate_id_job_id"),
        sa.CheckConstraint(
            "(status IN ('hired', 'rejected')) = (decided_at IS NOT NULL)",
            name="ck_applications_decided_at_matches_status",
        ),
    )
    op.create_index("ix_applications_job_id", "applications", ["job_id"])
    op.create_index("ix_applications_candidate_id", "applications", ["candidate_id"])
    op.create_index("ix_applications_status", "applications", ["status"])

    op.create_table(
        "application_stage_changes",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("from_stage_id", sa.Uuid(), nullable=True),
        sa.Column("to_stage_id", sa.Uuid(), nullable=False),
        sa.Column("status", application_status, nullable=False),
        sa.Column("changed_by_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        timestamp_column("changed_at"),
        sa.PrimaryKeyConstraint("id", name="pk_application_stage_changes"),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            name="fk_application_stage_changes_application_id_applications",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["from_stage_id"],
            ["job_hiring_stages.id"],
            name="fk_application_stage_changes_from_stage_id_job_hiring_stages",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["to_stage_id"],
            ["job_hiring_stages.id"],
            name="fk_application_stage_changes_to_stage_id_job_hiring_stages",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_id"],
            ["user_accounts.id"],
            name="fk_application_stage_changes_changed_by_id_user_accounts",
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        "ix_application_stage_changes_application_id",
        "application_stage_changes",
        ["application_id"],
    )

    op.create_table(
        "application_idempotency_keys",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("request_fingerprint", sa.Text(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        timestamp_column("created_at"),
        sa.PrimaryKeyConstraint("account_id", "key", name="pk_application_idempotency_keys"),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["user_accounts.id"],
            name="fk_application_idempotency_keys_account_id_user_accounts",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            name="fk_application_idempotency_keys_application_id_applications",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_application_idempotency_keys_application_id",
        "application_idempotency_keys",
        ["application_id"],
    )


def downgrade() -> None:
    op.drop_table("application_idempotency_keys")
    op.drop_table("application_stage_changes")
    op.drop_table("applications")
    op.drop_table("job_description_sections")
    op.drop_index("ix_jobs_keywords", table_name="jobs")
    op.drop_index("ix_jobs_extracted_skills", table_name="jobs")
    op.drop_constraint("ck_jobs_publication_attempt", "jobs", type_="check")
    op.drop_column("jobs", "keywords")
    op.drop_column("jobs", "extracted_skills")
    op.drop_column("jobs", "publication_error")
    op.drop_column("jobs", "publication_attempt")
    bind = op.get_bind()
    description_section_kind.drop(bind)
    application_status.drop(bind)

    op.execute("UPDATE jobs SET status = 'draft' WHERE status IN ('processing', 'failed')")
    op.execute("ALTER TYPE job_status RENAME TO job_status_with_publication")
    part_one_job_status.create(bind)
    op.execute("ALTER TABLE jobs ALTER COLUMN status DROP DEFAULT")
    op.execute(
        "ALTER TABLE jobs ALTER COLUMN status TYPE job_status USING status::text::job_status"
    )
    op.execute("ALTER TABLE jobs ALTER COLUMN status SET DEFAULT 'draft'")
    op.execute("DROP TYPE job_status_with_publication")
