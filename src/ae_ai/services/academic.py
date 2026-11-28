"""Seleções de resultados compartilhadas pela API e pelos indicadores."""

from dataclasses import dataclass, replace

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from ae_ai.models import (
    Assessment, AssessmentResult, AssessmentTopic, ClassOffering, Student, Subject,
    Topic, TopicResult,
)


@dataclass(frozen=True)
class AcademicScope:
    period: str | None = None
    subject_id: str | None = None
    class_id: str | None = None
    student_id: str | None = None
    assessment_id: str | None = None
    topic_id: str | None = None


def result_query(scope: AcademicScope, *columns, include_topics: bool = False):
    """Seleciona uma linha por resultado geral, ou por tópico quando solicitado."""
    query = (
        select(*columns)
        .select_from(AssessmentResult)
        .join(Assessment, Assessment.id == AssessmentResult.assessment_id)
        .join(ClassOffering, ClassOffering.id == AssessmentResult.class_id)
    )
    if include_topics:
        query = query.join(TopicResult).join(
            AssessmentTopic,
            (AssessmentTopic.assessment_id == TopicResult.assessment_id)
            & (AssessmentTopic.topic_id == TopicResult.topic_id),
        )
    elif scope.topic_id is not None:
        query = query.where(exists().where(
            TopicResult.student_id == AssessmentResult.student_id,
            TopicResult.assessment_id == AssessmentResult.assessment_id,
            TopicResult.topic_id == scope.topic_id,
        ))

    for column, value in (
        (ClassOffering.period, scope.period),
        (Assessment.subject_id, scope.subject_id),
        (AssessmentResult.class_id, scope.class_id),
        (AssessmentResult.student_id, scope.student_id),
        (AssessmentResult.assessment_id, scope.assessment_id),
    ):
        if value is not None:
            query = query.where(column == value)
    if include_topics and scope.topic_id is not None:
        query = query.where(TopicResult.topic_id == scope.topic_id)
    return query


def filter_options(session: Session, scope: AcademicScope) -> dict:
    """Em cada lista, aplica as demais seleções e permite trocar a opção atual."""
    periods = result_query(replace(scope, period=None), ClassOffering.period, ClassOffering.period)
    subjects = result_query(replace(scope, subject_id=None), Subject.id, Subject.name).join(
        Subject, Subject.id == Assessment.subject_id,
    )
    classes = result_query(
        replace(scope, class_id=None), ClassOffering.id, ClassOffering.label, Subject.name,
    ).join(Subject, Subject.id == ClassOffering.subject_id)
    students = result_query(replace(scope, student_id=None), Student.id, Student.name).join(
        Student, Student.id == AssessmentResult.student_id,
    )
    assessments = result_query(
        replace(scope, assessment_id=None), Assessment.id, Assessment.label,
        Assessment.held_on, ClassOffering.label, Subject.name,
    ).join(Subject, Subject.id == Assessment.subject_id)
    topics = result_query(
        replace(scope, topic_id=None), Topic.id, Topic.label, include_topics=True,
    ).join(Topic, Topic.id == TopicResult.topic_id)

    options = {}
    for name, query in (
        ("periods", periods), ("subjects", subjects), ("classes", classes),
        ("students", students), ("assessments", assessments), ("topics", topics),
    ):
        ordered = query.distinct().order_by(*query.selected_columns)
        options[name] = [
            {"id": identifier, "label": " · ".join(str(part) for part in label_parts)}
            for identifier, *label_parts in session.execute(ordered)
        ]
    return options
