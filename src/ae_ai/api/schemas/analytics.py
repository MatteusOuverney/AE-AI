from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from ae_ai.analytics.performance import DEFAULT_THRESHOLD
from ae_ai.api.schemas.academic import ScopeQuery


class AnalyticsQuery(ScopeQuery):
    threshold: Decimal = Field(default=DEFAULT_THRESHOLD, ge=0, le=100, allow_inf_nan=False)


class AnalyticsSummary(BaseModel):
    student_count: int
    class_count: int
    assessment_count: int
    result_count: int
    average: float | None


class AnalyticsMetric(BaseModel):
    id: str
    label: str
    average: float
    count: int


class DistributionBand(BaseModel):
    label: str
    count: int


class EvolutionMetric(AnalyticsMetric):
    date: date


class HeatmapMetric(BaseModel):
    class_id: str
    class_label: str
    topic_id: str
    topic_label: str
    average: float
    count: int
    below_threshold: bool


class AnalyticsReport(BaseModel):
    threshold: float
    summary: AnalyticsSummary
    students: list[AnalyticsMetric]
    critical_students: list[AnalyticsMetric]
    classes: list[AnalyticsMetric]
    subjects: list[AnalyticsMetric]
    topics: list[AnalyticsMetric]
    critical_topics: list[AnalyticsMetric]
    distribution: list[DistributionBand]
    evolution: list[EvolutionMetric]
    heatmap: list[HeatmapMetric]
