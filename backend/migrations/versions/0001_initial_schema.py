from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

user_role = postgresql.ENUM("recruiter", "candidate", name="user_role", create_type=False)
job_status = postgresql.ENUM("draft", "published", "closed", name="job_status", create_type=False)
employment_type = postgresql.ENUM(
    "full_time", "part_time", "contract", "internship", name="employment_type", create_type=False
)


def uuid_primary_key() -> sa.Column[Any]:
    return sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()"))


def timestamp_column(name: str) -> sa.Column[Any]:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    bind = op.get_bind()
    user_role.create(bind)
    job_status.create(bind)
    employment_type.create(bind)

    op.create_table(
        "user_accounts",
        uuid_primary_key(),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", user_role, nullable=False),
        timestamp_column("created_at"),
        timestamp_column("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_user_accounts"),
        sa.UniqueConstraint("email", name="uq_user_accounts_email"),
        sa.CheckConstraint("email = lower(email)", name="ck_user_accounts_email_lowercase"),
    )

    op.create_table(
        "recruiters",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("company_name", sa.Text(), nullable=True),
        timestamp_column("created_at"),
        timestamp_column("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_recruiters"),
        sa.ForeignKeyConstraint(
            ["id"],
            ["user_accounts.id"],
            name="fk_recruiters_id_user_accounts",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "candidates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("headline", sa.Text(), nullable=True),
        sa.Column("experience_years", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "skills",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        sa.Column("resume_url", sa.Text(), nullable=True),
        timestamp_column("created_at"),
        timestamp_column("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_candidates"),
        sa.ForeignKeyConstraint(
            ["id"],
            ["user_accounts.id"],
            name="fk_candidates_id_user_accounts",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("experience_years >= 0", name="ck_candidates_experience_years"),
    )
    op.create_index("ix_candidates_experience_years", "candidates", ["experience_years"])
    op.create_index("ix_candidates_skills", "candidates", ["skills"], postgresql_using="gin")

    op.create_table(
        "jobs",
        uuid_primary_key(),
        sa.Column("recruiter_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", job_status, nullable=False, server_default="draft"),
        sa.Column("employment_type", employment_type, nullable=False),
        sa.Column(
            "required_skills",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        sa.Column("min_experience", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_applications", sa.Integer(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        timestamp_column("created_at"),
        timestamp_column("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_jobs"),
        sa.ForeignKeyConstraint(
            ["recruiter_id"],
            ["recruiters.id"],
            name="fk_jobs_recruiter_id_recruiters",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("min_experience >= 0", name="ck_jobs_min_experience"),
        sa.CheckConstraint(
            "max_applications IS NULL OR max_applications > 0", name="ck_jobs_max_applications"
        ),
    )
    op.create_index("ix_jobs_status", "jobs", ["status"])
    op.create_index("ix_jobs_recruiter_id", "jobs", ["recruiter_id"])
    op.create_index("ix_jobs_required_skills", "jobs", ["required_skills"], postgresql_using="gin")

    op.create_table(
        "job_hiring_stages",
        uuid_primary_key(),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("is_interview_stage", sa.Boolean(), nullable=False, server_default=sa.false()),
        timestamp_column("created_at"),
        sa.PrimaryKeyConstraint("id", name="pk_job_hiring_stages"),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name="fk_job_hiring_stages_job_id_jobs", ondelete="CASCADE"
        ),
        sa.CheckConstraint("position >= 1", name="ck_job_hiring_stages_position"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_job_hiring_stages_name"),
        sa.UniqueConstraint("job_id", "position", name="uq_job_hiring_stages_job_id_position"),
    )
    op.create_index(
        "uq_job_hiring_stages_job_id_lower_name",
        "job_hiring_stages",
        ["job_id", sa.text("lower(name)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_table("job_hiring_stages")
    op.drop_table("jobs")
    op.drop_table("candidates")
    op.drop_table("recruiters")
    op.drop_table("user_accounts")
    bind = op.get_bind()
    employment_type.drop(bind)
    job_status.drop(bind)
    user_role.drop(bind)
