import uuid

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smarthire.accounts.models import UserAccount
from smarthire.database import Base, TimestampColumns


class Recruiter(TimestampColumns, Base):
    __tablename__ = "recruiters"

    id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("user_accounts.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str] = mapped_column(Text)
    company_name: Mapped[str | None] = mapped_column(Text)

    account: Mapped[UserAccount] = relationship(lazy="joined", innerjoin=True)

    @property
    def email(self) -> str:
        return self.account.email
