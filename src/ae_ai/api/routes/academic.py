from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ae_ai.api.schemas.academic import (
    AssessmentRead, ClassRead, FilterOptions, HealthRead, Identifier, NamedEntity,
    PageQuery, ResultDetail, ResultRead, ResultsQuery, ScopeQuery, StudentCreate,
    StudentUpdate, TopicRead,
)
from ae_ai.database.session import get_session
from ae_ai.models import (
    Assessment, AssessmentResult, AssessmentTopic, ClassOffering, Student, Subject,
    Topic, TopicResult,
)
from ae_ai.services.academic import AcademicScope, filter_options, result_query
from ae_ai.services.students import create_student, delete_student, update_student

router = APIRouter()
DatabaseSession = Annotated[Session, Depends(get_session)]
Page = Annotated[PageQuery, Query()]


@router.get("/health", response_model=HealthRead, tags=["Sistema"])
def health(session: DatabaseSession):
    session.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}


def _page(session: Session, model, page: PageQuery):
    return session.scalars(select(model).order_by(model.id).offset(page.offset).limit(page.limit)).all()


def _entity(session: Session, model, entity_id: str):
    entity = session.get(model, entity_id)
    if entity is None:
        raise HTTPException(404, "Recurso não encontrado.")
    return entity


@router.get("/students", response_model=list[NamedEntity], tags=["Alunos"])
def students(session: DatabaseSession, page: Page):
    return _page(session, Student, page)


@router.get("/students/{student_id}", response_model=NamedEntity, tags=["Alunos"])
def student(student_id: Identifier, session: DatabaseSession):
    return _entity(session, Student, student_id)


@router.post("/students", response_model=NamedEntity, status_code=201, tags=["Alunos"])
def post_student(payload: StudentCreate, session: DatabaseSession, response: Response):
    student_data = create_student(session, payload.id, payload.name)
    response.headers["Location"] = f"/api/v1/students/{payload.id}"
    return student_data


@router.patch("/students/{student_id}", response_model=NamedEntity, tags=["Alunos"])
def patch_student(student_id: Identifier, payload: StudentUpdate, session: DatabaseSession):
    return update_student(session, student_id, payload.name)


@router.delete("/students/{student_id}", status_code=204, tags=["Alunos"])
def remove_student(student_id: Identifier, session: DatabaseSession):
    delete_student(session, student_id)
    return Response(status_code=204)


@router.get("/classes", response_model=list[ClassRead], tags=["Catálogo"])
def classes(session: DatabaseSession, page: Page):
    return _page(session, ClassOffering, page)


@router.get("/classes/{class_id}", response_model=ClassRead, tags=["Catálogo"])
def class_offering(class_id: Identifier, session: DatabaseSession):
    return _entity(session, ClassOffering, class_id)


@router.get("/subjects", response_model=list[NamedEntity], tags=["Catálogo"])
def subjects(session: DatabaseSession, page: Page):
    return _page(session, Subject, page)


@router.get("/subjects/{subject_id}", response_model=NamedEntity, tags=["Catálogo"])
def subject(subject_id: Identifier, session: DatabaseSession):
    return _entity(session, Subject, subject_id)


@router.get("/assessments", response_model=list[AssessmentRead], tags=["Catálogo"])
def assessments(session: DatabaseSession, page: Page):
    return _page(session, Assessment, page)


@router.get("/assessments/{assessment_id}", response_model=AssessmentRead, tags=["Catálogo"])
def assessment(assessment_id: Identifier, session: DatabaseSession):
    return _entity(session, Assessment, assessment_id)


@router.get("/topics", response_model=list[TopicRead], tags=["Catálogo"])
def topics(session: DatabaseSession, page: Page):
    return _page(session, Topic, page)


@router.get("/topics/{topic_id}", response_model=TopicRead, tags=["Catálogo"])
def topic(topic_id: Identifier, session: DatabaseSession):
    return _entity(session, Topic, topic_id)


def _general_results(scope: AcademicScope):
    return result_query(
        scope, AssessmentResult.student_id, AssessmentResult.assessment_id,
        AssessmentResult.class_id, AssessmentResult.score, Assessment.max_score,
    )


@router.get("/results", response_model=list[ResultRead], tags=["Desempenho"])
def results(session: DatabaseSession, query: Annotated[ResultsQuery, Query()]):
    statement = _general_results(query.as_scope()).order_by(
        AssessmentResult.student_id, AssessmentResult.assessment_id,
    ).offset(query.offset).limit(query.limit)
    return session.execute(statement).mappings().all()


@router.get("/results/{student_id}/{assessment_id}", response_model=ResultDetail, tags=["Desempenho"])
def result(student_id: Identifier, assessment_id: Identifier, session: DatabaseSession):
    scope = AcademicScope(student_id=student_id, assessment_id=assessment_id)
    general = session.execute(_general_results(scope)).mappings().one_or_none()
    if general is None:
        raise HTTPException(404, "Resultado não encontrado.")
    statement = (
        result_query(
            scope, TopicResult.topic_id, Topic.label, TopicResult.score,
            AssessmentTopic.max_score, include_topics=True,
        )
        .join(Topic, Topic.id == TopicResult.topic_id)
        .order_by(Topic.label, Topic.id)
    )
    return {**general, "topics": session.execute(statement).mappings().all()}


@router.get("/filters", response_model=FilterOptions, tags=["Desempenho"])
def filters(session: DatabaseSession, query: Annotated[ScopeQuery, Query()]):
    return filter_options(session, query.as_scope())
