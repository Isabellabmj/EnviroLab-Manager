from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from envirolab_manager.models.sample import AnalysisStatus, SampleStatus

Minutes = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MethodInput(InputModel):
    method: str = Field(min_length=1, max_length=100)
    estimated_minutes: Minutes


class SampleCreate(InputModel):
    sample_type: str = Field(min_length=1, max_length=100)
    analyses: list[MethodInput] = Field(min_length=1, max_length=499)
    deadline: AwareDatetime

    @model_validator(mode="after")
    def unique_methods(self):
        if len({item.method.casefold() for item in self.analyses}) != len(
            self.analyses
        ):
            raise ValueError("En analysemetode må kun vælges én gang")
        return self


class SampleFilter(InputModel):
    sample_type: str | None = Field(default=None, min_length=1)
    status: SampleStatus | None = None
    method: str | None = Field(default=None, min_length=1)


class UpdateInput(InputModel):
    @model_validator(mode="after")
    def require_changes(self):
        if (
            not self.model_fields_set
            or None in self.model_dump(exclude_unset=True).values()
        ):
            raise ValueError("Angiv mindst ét felt og undgå null")
        return self


class SampleUpdate(UpdateInput):
    status: SampleStatus | None = None
    deadline: AwareDatetime | None = None


class AnalysisUpdate(UpdateInput):
    status: AnalysisStatus | None = None
    assigned_to: str | None = Field(default=None, min_length=1)
    estimated_minutes: Minutes | None = None
