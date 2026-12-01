import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smarthire.accounts.models import UserAccount
from smarthire.database import Base, TimestampColumns


class Candidate(TimestampColumns, Base):
    __tablename__ = "candidates"
    __table_args__ = (
        Index("ix_candidates_skills", "skills", postgresql_using="gin"),
        CheckConstraint("experience_years >= 0", name="experience_years"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("user_accounts.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    headline: Mapped[str | None] = mapped_column(Text)
    experience_years: Mapped[int] = mapped_column(default=0, index=True)
    skills: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    resume_url: Mapped[str | None] = mapped_column(Text)

    account: Mapped[UserAccount] = relationship(lazy="joined", innerjoin=True)

    @property
    def email(self) -> str:
        return self.account.email
