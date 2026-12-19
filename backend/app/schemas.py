import re
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.config import BLOOD_GROUPS
from app.utils.security import validate_password_strength

PHONE_RE = re.compile(r"^\+?[0-9]{10,15}$")
PUSH_TOKEN_RE = re.compile(r"^(ExponentPushToken|ExpoPushToken)\[.+\]$")


def _validate_lat(value: float | None) -> float | None:
    if value is not None and not -90 <= value <= 90:
        raise ValueError("Latitude must be between -90 and 90")
    return value


def _validate_lng(value: float | None) -> float | None:
    if value is not None and not -180 <= value <= 180:
        raise ValueError("Longitude must be between -180 and 180")
    return value


class RegisterBody(BaseModel):
    name: str = Field(min_length=2, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    phone: str
    location: str = Field(min_length=1, max_length=200)
    bloodGroup: str | None = None
    role: Literal["donor", "hospital"] | None = None
    latitude: float | None = None
    longitude: float | None = None
    acceptedTerms: bool
    hospitalLicense: str | None = Field(default=None, max_length=80)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("phone")
    @classmethod
    def phone_valid(cls, value: str) -> str:
        if not PHONE_RE.match(value):
            raise ValueError("Phone must be 10-15 digits")
        return value

    @field_validator("bloodGroup")
    @classmethod
    def blood_group_valid(cls, value: str | None) -> str | None:
        if value is not None and value not in BLOOD_GROUPS:
            raise ValueError("Invalid blood group")
        return value

    @field_validator("latitude")
    @classmethod
    def latitude_valid(cls, value: float | None) -> float | None:
        return _validate_lat(value)

    @field_validator("longitude")
    @classmethod
    def longitude_valid(cls, value: float | None) -> float | None:
        return _validate_lng(value)

    @field_validator("acceptedTerms")
    @classmethod
    def terms_required(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must accept the terms and medical disclaimer")
        return value


class LoginBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class ForgotPasswordBody(BaseModel):
    email: EmailStr


class ResetPasswordBody(BaseModel):
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class RefreshBody(BaseModel):
    refreshToken: str


class VerifyEmailBody(BaseModel):
    token: str = Field(min_length=10)


class CreateRequestBody(BaseModel):
    patientName: str | None = Field(default=None, max_length=100)
    bloodGroup: str
    hospital: str | None = Field(default=None, max_length=200)
    location: str = Field(min_length=1, max_length=200)
    units: int | None = Field(default=1, ge=1, le=50)
    urgency: Literal["Normal", "Urgent", "Critical"] | None = "Normal"
    contact: str
    latitude: float | None = None
    longitude: float | None = None

    @field_validator("bloodGroup")
    @classmethod
    def blood_group_valid(cls, value: str) -> str:
        if value not in BLOOD_GROUPS:
            raise ValueError("Invalid blood group")
        return value

    @field_validator("contact")
    @classmethod
    def contact_valid(cls, value: str) -> str:
        if not PHONE_RE.match(value):
            raise ValueError("Contact must be 10-15 digits")
        return value

    @field_validator("latitude")
    @classmethod
    def latitude_valid(cls, value: float | None) -> float | None:
        return _validate_lat(value)

    @field_validator("longitude")
    @classmethod
    def longitude_valid(cls, value: float | None) -> float | None:
        return _validate_lng(value)


class UpdateRequestBody(BaseModel):
    status: Literal["open", "accepted", "completed", "cancelled"] | None = None
    units: int | None = Field(default=None, ge=1, le=50)
    urgency: Literal["Normal", "Urgent", "Critical"] | None = None
    hospital: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    contact: str | None = None
    patientName: str | None = Field(default=None, max_length=100)
    donor: str | None = None

    @field_validator("contact")
    @classmethod
    def contact_valid(cls, value: str | None) -> str | None:
        if value is not None and not PHONE_RE.match(value):
            raise ValueError("Contact must be 10-15 digits")
        return value


class UpdateProfileBody(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=50)
    email: EmailStr | None = None
    phone: str | None = None
    location: str | None = Field(default=None, max_length=200)
    avatar: str | None = None
    isAvailable: bool | None = None
    role: Literal["donor", "hospital"] | None = None
    bloodGroup: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    notificationsEnabled: bool | None = None
    hospitalLicense: str | None = Field(default=None, max_length=80)

    @field_validator("phone")
    @classmethod
    def phone_valid(cls, value: str | None) -> str | None:
        if value is not None and not PHONE_RE.match(value):
            raise ValueError("Phone must be 10-15 digits")
        return value

    @field_validator("bloodGroup")
    @classmethod
    def blood_group_valid(cls, value: str | None) -> str | None:
        if value is not None and value not in BLOOD_GROUPS:
            raise ValueError("Invalid blood group")
        return value

    @field_validator("latitude")
    @classmethod
    def latitude_valid(cls, value: float | None) -> float | None:
        return _validate_lat(value)

    @field_validator("longitude")
    @classmethod
    def longitude_valid(cls, value: float | None) -> float | None:
        return _validate_lng(value)


class EligibilityBody(BaseModel):
    ageAtLeast18: bool
    weightAtLeast50kg: bool
    feelingWell: bool
    notPregnant: bool
    noRecentIllness: bool
    noRecentTattooOrTravelRisk: bool

    def is_clear(self) -> bool:
        return all(
            [
                self.ageAtLeast18,
                self.weightAtLeast50kg,
                self.feelingWell,
                self.notPregnant,
                self.noRecentIllness,
                self.noRecentTattooOrTravelRisk,
            ]
        )


class HospitalVerificationBody(BaseModel):
    hospitalLicense: str = Field(min_length=3, max_length=80)
    hospitalName: str | None = Field(default=None, max_length=200)


class AdminVerifyBody(BaseModel):
    approved: bool
    note: str | None = Field(default=None, max_length=300)


class StartChatBody(BaseModel):
    recipientId: str
    bloodRequestId: str | None = None


class SendMessageBody(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class ReportBody(BaseModel):
    userId: str
    reason: str = Field(min_length=3, max_length=500)
    chatId: str | None = None


class BlockBody(BaseModel):
    userId: str


class PushTokenBody(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    platform: Literal["ios", "android", "web"]

    @field_validator("token")
    @classmethod
    def token_valid(cls, value: str) -> str:
        if not PUSH_TOKEN_RE.match(value):
            raise ValueError("Invalid Expo push token")
        return value


class UnregisterTokenBody(BaseModel):
    token: str = Field(min_length=10, max_length=200)
