from typing import Annotated

from fastapi import APIRouter, Query

from ae_ai.analytics.performance import analytics_report
from ae_ai.api.routes.academic import DatabaseSession
from ae_ai.api.schemas.analytics import AnalyticsQuery, AnalyticsReport

router = APIRouter()


@router.get("/analytics", response_model=AnalyticsReport, tags=["Desempenho"])
def analytics(session: DatabaseSession, query: Annotated[AnalyticsQuery, Query()]):
    return analytics_report(session, query.as_scope(), query.threshold)
