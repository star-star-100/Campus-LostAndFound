from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

Username = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[a-z0-9_]{3,32}$")]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)]
Kind = Literal["lost", "found"]
ClaimStatus = Literal["pending", "approved", "handed_over", "completed", "rejected", "cancelled"]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Credentials(BaseModel):
    username: Username
    password: Password


class Registration(Credentials):
    name: DisplayName


class Profile(Payload):
    name: DisplayName


class ItemInput(Payload):
    kind: Kind
    title: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=5, max_length=1400)
    category_id: int = Field(gt=0)
    location_id: int = Field(gt=0)
    occurred_at: AwareDatetime | None = None
    occurred_date: date | None = None

    @model_validator(mode="after")
    def require_occurrence(self):
        if (self.occurred_at is None) == (self.occurred_date is None):
            raise ValueError("请提供发生日期或带时区的具体时间")
        return self


class ClaimInput(Payload):
    item_id: int = Field(gt=0)
    description: str = Field(min_length=10, max_length=1400)


class Review(Payload):
    note: str = Field(default="", max_length=300)


class UserStatus(Payload):
    active: bool


class UserOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    name: str
    role: str
    active: bool
    identity: str
    department_id: int | None


class UserPage(BaseModel):
    results: list[UserOutput]
    next_cursor: int | None


class Vocabulary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class ItemOutput(BaseModel):
    id: int
    kind: Kind
    status: str
    title: str
    description: str
    occurred_at: datetime | None
    occurred_date: date | None
    created_at: datetime
    category: Vocabulary
    location: Vocabulary
    publisher: str
    owned: bool
    photo: str | None
    thumbnail: str | None
    sample_photo: int | None
    document_example: bool = False
    review_state: str
    disposition: str


class ItemPage(BaseModel):
    results: list[ItemOutput]
    total: int
    page: int
    page_size: int
