import uuid

from pydantic import BaseModel

from smarthire.accounts.models import UserRole
from smarthire.common.api_model import ApiModel


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AccountRead(ApiModel):
    id: uuid.UUID
    email: str
    role: UserRole
