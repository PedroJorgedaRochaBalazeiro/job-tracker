from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    HttpUrl,
    StringConstraints,
    field_validator,
)

from job_tracker.models import ApplicationStatus


def _no_nul(value: str) -> str:
    # O PostgreSQL não guarda este carácter; sem isto o pedido daria erro 500.
    if "\x00" in value:
        raise ValueError("O texto tem um carácter inválido.")
    return value


Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_no_nul),
]
Notes = Annotated[str, StringConstraints(max_length=10_000), AfterValidator(_no_nul)]


def _short_url(url: HttpUrl) -> HttpUrl:
    if len(str(url)) > 2000:
        raise ValueError("O link não pode ter mais de 2000 caracteres.")
    return url


Url = Annotated[HttpUrl, AfterValidator(_short_url)]


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: Name
    position: Name
    url: Url | None = None
    notes: Notes | None = None


class ApplicationUpdate(BaseModel):
    """Só altera os campos enviados. O estado muda no seu próprio endpoint."""

    model_config = ConfigDict(extra="forbid")

    company: Name | None = None
    position: Name | None = None
    url: Url | None = None
    notes: Notes | None = None

    @field_validator("company", "position")
    @classmethod
    def _required(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Este campo não pode ficar vazio.")
        return value


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ApplicationStatus


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company: str
    position: str
    url: str | None
    notes: str | None
    status: ApplicationStatus
    created_at: datetime
    updated_at: datetime


class ApplicationPage(BaseModel):
    items: list[ApplicationRead]
    total: int
    limit: int
    offset: int


class StatusChangeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_status: ApplicationStatus | None
    to_status: ApplicationStatus
    changed_at: datetime
