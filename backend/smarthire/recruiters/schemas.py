import uuid
from dataclasses import dataclass
from datetime import datetime

from smarthire.common.api_model import ApiModel, optional_but_not_nullable
from smarthire.common.value_types import NormalizedEmail, Password, ShortText


class RecruiterRegistration(ApiModel):
    email: NormalizedEmail
    password: Password
    full_name: ShortText
    company_name: ShortText | None = None


class RecruiterUpdate(ApiModel):
    full_name: ShortText = optional_but_not_nullable()
    company_name: ShortText | None = None


class RecruiterRead(ApiModel):
    id: uuid.UUID
    email: str
    full_name: str
    company_name: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class RecruiterListFilters:
    name: str | None
    company_name: str | None
