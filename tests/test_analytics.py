from decimal import Decimal

from fastapi import FastAPI
import pytest
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Session

from ae_ai.analytics.performance import (
    _display_percentage, _distribution_query, _general_group_query, _is_critical,
    _topic_group_query, _weighted_percentage, analytics_report,
)
from ae_ai.api.routes.analytics import router
from ae_ai.database.session import get_session
from ae_ai.models import AssessmentResult, Student, Topic
from ae_ai.services.academic import AcademicScope
from test_api import request_api
from test_mysql_integration import imported_records, mysql_engine


def test_topic_average_weights_possible_points():
    assert _weighted_percentage(Decimal(1) + Decimal(1), Decimal(1) + Decimal(3)) == 50


def test_critical_topic_boundary_precedes_rounding():
    threshold = Decimal(60)
    assert _display_percentage(_weighted_percentage(Decimal("599.999"), Decimal(1000))) == 60.0
    assert _is_critical(Decimal("599.999"), Decimal(1000), threshold)
    assert not _is_critical(Decimal(600), Decimal(1000), threshold)
    assert not _is_critical(Decimal("600.001"), Decimal(1000), threshold)
    assert _display_percentage(Decimal("58.625")) == 58.63


def test_mysql_general_aggregates_filter_topics_without_multiplying_rows():
    scope = AcademicScope(topic_id="TOPIC-TEST", student_id="STUDENT-TEST")
    statement = _general_group_query(scope, Student.id, Student.name).join(
        Student, Student.id == AssessmentResult.student_id,
    )
    compiled = statement.compile(dialect=mysql.dialect())
    assert "EXISTS" in str(compiled)
    assert "JOIN topic_results" not in str(compiled)
    assert "avg(" in str(compiled)
    assert {"TOPIC-TEST", "STUDENT-TEST"} <= set(compiled.params.values())


def test_mysql_topic_aggregates_use_assessment_specific_maxima():
    statement = _topic_group_query(AcademicScope(topic_id="TOPIC-TEST"), Topic.id, Topic.label)
    compiled = statement.compile(dialect=mysql.dialect())
    assert "sum(topic_results.score)" in str(compiled)
    assert "sum(assessment_topics.max_score)" in str(compiled)
    assert "assessment_topics.assessment_id = topic_results.assessment_id" in str(compiled)
    assert "assessment_topics.topic_id = topic_results.topic_id" in str(compiled)
    assert "TOPIC-TEST" in compiled.params.values()


def test_mysql_distribution_uses_exclusive_upper_bounds():
    statement = _distribution_query(AcademicScope()).compile(
        dialect=mysql.dialect(), compile_kwargs={"literal_binds": True},
    )
    sql = str(statement)
    assert "CASE WHEN" in sql
    for upper_bound in (20, 40, 60, 80):
        assert f"< {upper_bound} * assessments.max_score" in sql


@pytest.mark.parametrize("threshold", ["-1", "101", "NaN", "Infinity", "texto"])
def test_analytics_api_rejects_invalid_threshold(threshold: str, request_api):
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_session] = lambda: None
    response = request_api("GET", "/api/v1/analytics", application=app, params={"threshold": threshold})
    assert response.status_code == 422


@pytest.mark.integration
def test_analytics_match_distinct_csv_results(mysql_engine, imported_records):
    general = imported_records.drop_duplicates(["id_aluno", "id_avaliacao"])
    percentages = 100 * general["nota_geral"] / general["nota_maxima_avaliacao"]
    expected_average = float((sum(percentages) / len(percentages)).quantize(Decimal("0.01")))

    with Session(mysql_engine) as session:
        report = analytics_report(session, AcademicScope())

    assert report["summary"] == {
        "student_count": 30, "class_count": 8, "assessment_count": 24,
        "result_count": 360, "average": expected_average,
    }
    assert len(report["students"]) == 30
    assert len(report["critical_students"]) == 6
    assert len(report["subjects"]) == 4
    assert len(report["topics"]) == 40
    assert len(report["critical_topics"]) == 10
    assert sum(band["count"] for band in report["distribution"]) == 360
    assert len(report["evolution"]) == 24
    dates = [assessment["date"] for assessment in report["evolution"]]
    assert dates == sorted(dates)
    assert sum(entry["count"] for entry in report["heatmap"]) == 1440

    for topic in report["topics"]:
        source = imported_records.loc[imported_records["id_topico"].eq(topic["id"])]
        expected = 100 * sum(source["nota_topico"]) / sum(source["nota_maxima_topico"])
        assert topic["average"] == pytest.approx(float(expected), abs=0.0051)


@pytest.mark.integration
def test_analytics_api_filters_real_mysql_results(mysql_engine, imported_records, request_api):
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    def mysql_session():
        with Session(mysql_engine) as session:
            yield session

    app.dependency_overrides[get_session] = mysql_session
    topic = imported_records.iloc[0]["id_topico"]
    expected_results = imported_records["id_topico"].eq(topic).sum()
    filtered = request_api("GET", "/api/v1/analytics", application=app, params={"topic_id": topic, "threshold": 0})
    assert filtered.status_code == 200
    report = filtered.json()
    assert report["summary"]["result_count"] == expected_results
    assert [row["id"] for row in report["topics"]] == [topic]
    assert report["critical_topics"] == []
    assert report["critical_students"] == []

    empty = request_api("GET", "/api/v1/analytics", application=app, params={"student_id": "ABSENT-TEST-ID"})
    assert empty.status_code == 200
    report = empty.json()
    assert report["summary"]["average"] is None
    assert report["summary"]["result_count"] == 0
    assert report["heatmap"] == []
