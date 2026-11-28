"""Tipos de entrada e saída expostos no OpenAPI."""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ae_ai.services.academic import AcademicScope

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")]
Period = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}\.[1-9][0-9]{0,10}$")]
StudentName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160, pattern=r"^[^\x00]+$")]


class PageQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit: int = Field(default=100, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class ScopeQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    period: Period | None = None
    subject_id: Identifier | None = None
    class_id: Identifier | None = None
    student_id: Identifier | None = None
    assessment_id: Identifier | None = None
    topic_id: Identifier | None = None

    def as_scope(self) -> AcademicScope:
        return AcademicScope(**self.model_dump(include=set(AcademicScope.__dataclass_fields__)))


class ResultsQuery(ScopeQuery, PageQuery):
    pass


class StudentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: StudentName


class StudentCreate(StudentUpdate):
    id: Identifier


class NamedEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str


class ClassRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    subject_id: str
    label: str
    period: str


class AssessmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    class_id: str
    subject_id: str
    label: str
    held_on: date
    max_score: float


class TopicRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    subject_id: str
    label: str


class ResultRead(BaseModel):
    student_id: str
    assessment_id: str
    class_id: str
    score: float
    max_score: float


class TopicResultRead(BaseModel):
    topic_id: str
    label: str
    score: float
    max_score: float


class ResultDetail(ResultRead):
    topics: list[TopicResultRead]


class FilterOption(BaseModel):
    id: str
    label: str


class FilterOptions(BaseModel):
    periods: list[FilterOption]
    subjects: list[FilterOption]
    classes: list[FilterOption]
    students: list[FilterOption]
    assessments: list[FilterOption]
    topics: list[FilterOption]


class HealthRead(BaseModel):
    status: str
    database: str
