"""Request bodies. Field validation only; business rules live in the use cases."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class NameIn(BaseModel):
    first: str
    last: str


class ProfileIn(BaseModel):
    display_name: NameIn | None = None
    locale: str | None = None


class VerifyIn(BaseModel):
    provider: str
    login: str
    password: str
    hemis_university: str | None = None


class MailboxIn(BaseModel):
    kind: Literal["personal", "custom"]
    local_part: str | None = None
    message: str | None = None


class RespondIn(BaseModel):
    accept: bool


class DomainIn(BaseModel):
    domain: str
    scope: Literal["personal", "institution"]
