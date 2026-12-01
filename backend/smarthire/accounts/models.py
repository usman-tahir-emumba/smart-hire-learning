import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, Text
from sqlalchemy.orm import Mapped, mapped_column

from smarthire.database import Base, TimestampColumns, postgres_enum


class UserRole(StrEnum):
    RECRUITER = "recruiter"
    CANDIDATE = "candidate"


class UserAccount(TimestampColumns, Base):
    __tablename__ = "user_accounts"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[UserRole] = mapped_column(postgres_enum(UserRole, "user_role"))
