from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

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
