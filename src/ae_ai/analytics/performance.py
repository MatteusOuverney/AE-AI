"""Indicadores acadêmicos calculados sobre os resultados persistidos."""

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import Numeric, case, cast, distinct, func
from sqlalchemy.orm import Session

from ae_ai.models import (
    Assessment, AssessmentResult, AssessmentTopic, ClassOffering, Student, Subject,
    Topic, TopicResult,
)
from ae_ai.services.academic import AcademicScope, result_query

DEFAULT_THRESHOLD = Decimal("60")
DISTRIBUTION_LABELS = ("0 a <20%", "20 a <40%", "40 a <60%", "60 a <80%", "80 a 100%")


def _display_percentage(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _general_percentage():
    return cast(100 * AssessmentResult.score, Numeric(30, 16)) / Assessment.max_score


def _general_group_query(scope: AcademicScope, *dimensions):
    return result_query(
        scope, *dimensions, func.avg(_general_percentage()), func.count(),
    ).group_by(*dimensions)


def _topic_group_query(scope: AcademicScope, *dimensions):
    return result_query(
        scope, *dimensions, func.sum(TopicResult.score), func.sum(AssessmentTopic.max_score),
        func.count(), include_topics=True,
    ).join(Topic, Topic.id == TopicResult.topic_id).group_by(*dimensions)


def _weighted_percentage(earned: Decimal, maximum: Decimal) -> Decimal:
    return 100 * earned / maximum


def _is_critical(earned: Decimal, maximum: Decimal, threshold: Decimal) -> bool:
    # A comparação por produto evita a divisão e o arredondamento antes do corte.
    return 100 * earned < threshold * maximum


def _ordered_general_rows(session: Session, statement) -> list:
    return sorted(session.execute(statement), key=lambda row: (row[-2], row[0]))


def _general_metrics(rows) -> list[dict]:
    return [
        {"id": identifier, "label": " · ".join(labels),
         "average": _display_percentage(average), "count": count}
        for identifier, *labels, average, count in rows
    ]


def _distribution_query(scope: AcademicScope):
    band = case(
        (100 * AssessmentResult.score < 20 * Assessment.max_score, 0),
        (100 * AssessmentResult.score < 40 * Assessment.max_score, 1),
        (100 * AssessmentResult.score < 60 * Assessment.max_score, 2),
        (100 * AssessmentResult.score < 80 * Assessment.max_score, 3),
        else_=4,
    ).label("band")
    return result_query(scope, band, func.count()).group_by("band")


def analytics_report(
    session: Session, scope: AcademicScope, threshold: Decimal = DEFAULT_THRESHOLD,
) -> dict:
    """Aplica o mesmo recorte a médias, frequência, evolução e aproveitamento."""
    summary = session.execute(result_query(
        scope,
        func.count(distinct(AssessmentResult.student_id)),
        func.count(distinct(AssessmentResult.class_id)),
        func.count(distinct(AssessmentResult.assessment_id)),
        func.count(),
        func.avg(_general_percentage()),
    )).one()
    student_count, class_count, assessment_count, result_count, average = summary

    students = _general_group_query(scope, Student.id, Student.name).join(
        Student, Student.id == AssessmentResult.student_id,
    )
    classes = _general_group_query(scope, ClassOffering.id, ClassOffering.label, Subject.name).join(
        Subject, Subject.id == ClassOffering.subject_id,
    )
    subjects = _general_group_query(scope, Subject.id, Subject.name).join(
        Subject, Subject.id == Assessment.subject_id,
    )
    distribution = {band: count for band, count in session.execute(_distribution_query(scope))}
    evolution = _general_group_query(
        scope, Assessment.id, Assessment.label, Assessment.held_on, ClassOffering.label, Subject.name,
    ).join(Subject, Subject.id == Assessment.subject_id).order_by(Assessment.held_on, Assessment.id)

    student_rows = _ordered_general_rows(session, students)
    student_metrics = _general_metrics(student_rows)
    critical_students = [
        metric for metric, row in zip(student_metrics, student_rows, strict=True)
        if row[-2] < threshold
    ]

    topic_rows = sorted(
        session.execute(_topic_group_query(scope, Topic.id, Topic.label)),
        key=lambda row: (_weighted_percentage(row[2], row[3]), row[0]),
    )
    topics = [
        {"id": identifier, "label": label,
         "average": _display_percentage(_weighted_percentage(earned, maximum)), "count": count}
        for identifier, label, earned, maximum, count in topic_rows
    ]
    critical_topics = [
        metric for metric, (_, _, earned, maximum, _) in zip(topics, topic_rows, strict=True)
        if _is_critical(earned, maximum, threshold)
    ]
    heatmap = _topic_group_query(
        scope, ClassOffering.id, ClassOffering.label, Subject.name, Topic.id, Topic.label,
    ).join(Subject, Subject.id == ClassOffering.subject_id).order_by(ClassOffering.id, Topic.id)

    return {
        "threshold": float(threshold),
        "summary": {
            "student_count": student_count,
            "class_count": class_count,
            "assessment_count": assessment_count,
            "result_count": result_count,
            "average": _display_percentage(average) if average is not None else None,
        },
        "students": student_metrics,
        "critical_students": critical_students,
        "classes": _general_metrics(_ordered_general_rows(session, classes)),
        "subjects": _general_metrics(_ordered_general_rows(session, subjects)),
        "topics": topics,
        "critical_topics": critical_topics,
        "distribution": [
            {"label": label, "count": distribution.get(index, 0)}
            for index, label in enumerate(DISTRIBUTION_LABELS)
        ],
        "evolution": [
            {"id": identifier, "label": f"{label} · {class_label} · {subject}", "date": held_on,
             "average": _display_percentage(average), "count": count}
            for identifier, label, held_on, class_label, subject, average, count in session.execute(evolution)
        ],
        "heatmap": [
            {"class_id": class_id, "class_label": f"{class_label} · {subject}", "topic_id": topic_id,
             "topic_label": topic_label, "average": _display_percentage(_weighted_percentage(earned, maximum)),
             "count": count, "below_threshold": _is_critical(earned, maximum, threshold)}
            for class_id, class_label, subject, topic_id, topic_label, earned, maximum, count in session.execute(heatmap)
        ],
    }
