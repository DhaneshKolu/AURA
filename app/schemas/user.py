from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator


class UserLogin(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)


class UserCreate(UserLogin):
    password: SecretStr = Field(min_length=15, max_length=128)

    @field_validator("password")
    @classmethod
    def not_blank(cls, value):
        if not value.get_secret_value().strip():
            raise ValueError("Choose a password with more than spaces.")
        return value


class PasswordChange(BaseModel):
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: SecretStr = Field(min_length=15, max_length=128)


class BrowserLogin(UserLogin):
    remember: bool = False


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    created_at: datetime
    case_conflict: bool = False

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
