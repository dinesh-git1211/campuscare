from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=150,
                                         pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class StaffCreate(BaseModel):
    full_name: Name
    email: Email
    department_id: UUID
    staff_code: Code


class StaffPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")  # email and role can never change
    full_name: Name | None = None
    department_id: UUID | None = None
    staff_code: Code | None = None
    is_active: bool | None = None


class DepartmentPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")  # names are fixed
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None  # "" clears it
    is_active: bool | None = None


Building = Literal["Academic Block A", "Academic Block B", "Lab Block", "Library", "Admin Block", "Hostel",
                   "Cafeteria", "Sports Complex", "Campus Grounds"]  # same list as the database CHECK
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Room = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class FeedbackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: int = Field(ge=1, le=5, strict=True)
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
