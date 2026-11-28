"""Operações de escrita para cadastros sem vínculos acadêmicos."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ae_ai.models import Enrollment, Student


class StudentNotFound(LookupError):
    pass


class StudentConflict(ValueError):
    pass


def create_student(session: Session, student_id: str, name: str) -> dict:
    session.add(Student(id=student_id, name=name))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise StudentConflict("O identificador já está cadastrado.") from None
    return {"id": student_id, "name": name}


def _unlinked_student(session: Session, student_id: str) -> Student:
    student = session.scalar(select(Student).where(Student.id == student_id).with_for_update())
    if student is None:
        raise StudentNotFound("Aluno não encontrado.")
    linked = session.scalar(select(Enrollment.student_id).where(Enrollment.student_id == student_id).limit(1))
    if linked is not None:
        raise StudentConflict("O cadastro possui vínculo acadêmico.")
    return student


def update_student(session: Session, student_id: str, name: str) -> dict:
    student = _unlinked_student(session, student_id)
    student.name = name
    session.commit()
    return {"id": student_id, "name": name}


def delete_student(session: Session, student_id: str) -> None:
    session.delete(_unlinked_student(session, student_id))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise StudentConflict("O cadastro possui vínculo acadêmico.") from None
