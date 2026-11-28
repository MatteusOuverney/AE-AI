"""Esquema relacional dos resultados acadêmicos."""

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint, Date, ForeignKey, ForeignKeyConstraint, Numeric, String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ID = String(64, collation="utf8mb4_bin")
LABEL = String(160)
SCORE = Numeric(10, 4)


class Base(DeclarativeBase):
    pass


class Student(Base):
    __tablename__ = "students"

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    name: Mapped[str] = mapped_column(LABEL)


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    name: Mapped[str] = mapped_column(LABEL)


class ClassOffering(Base):
    __tablename__ = "class_offerings"
    __table_args__ = (UniqueConstraint("id", "subject_id", name="uq_class_subject"),)

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    subject_id: Mapped[str] = mapped_column(ID, ForeignKey("subjects.id"))
    label: Mapped[str] = mapped_column(LABEL)
    period: Mapped[str] = mapped_column(String(16), index=True)

    subject: Mapped[Subject] = relationship()


class Enrollment(Base):
    __tablename__ = "enrollments"

    student_id: Mapped[str] = mapped_column(ID, ForeignKey("students.id"), primary_key=True)
    class_id: Mapped[str] = mapped_column(ID, ForeignKey("class_offerings.id"), primary_key=True)


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["class_id", "subject_id"], ["class_offerings.id", "class_offerings.subject_id"],
            name="fk_assessment_class_subject",
        ),
        UniqueConstraint("id", "class_id", name="uq_assessment_class"),
        UniqueConstraint("id", "subject_id", name="uq_assessment_subject"),
        CheckConstraint("max_score > 0", name="ck_assessment_max_positive"),
    )

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    class_id: Mapped[str] = mapped_column(ID)
    subject_id: Mapped[str] = mapped_column(ID)
    label: Mapped[str] = mapped_column(LABEL)
    held_on: Mapped[date] = mapped_column(Date)
    max_score: Mapped[Decimal] = mapped_column(SCORE)

    class_offering: Mapped[ClassOffering] = relationship()


class Topic(Base):
    __tablename__ = "topics"
    __table_args__ = (UniqueConstraint("id", "subject_id", name="uq_topic_subject"),)

    id: Mapped[str] = mapped_column(ID, primary_key=True)
    subject_id: Mapped[str] = mapped_column(ID, ForeignKey("subjects.id"))
    label: Mapped[str] = mapped_column(LABEL)

    subject: Mapped[Subject] = relationship()


class AssessmentTopic(Base):
    __tablename__ = "assessment_topics"
    __table_args__ = (
        ForeignKeyConstraint(
            ["assessment_id", "subject_id"], ["assessments.id", "assessments.subject_id"],
            name="fk_assessment_topic_assessment",
        ),
        ForeignKeyConstraint(
            ["topic_id", "subject_id"], ["topics.id", "topics.subject_id"],
            name="fk_assessment_topic_topic",
        ),
        CheckConstraint("max_score > 0", name="ck_assessment_topic_max_positive"),
    )

    assessment_id: Mapped[str] = mapped_column(ID, primary_key=True)
    topic_id: Mapped[str] = mapped_column(ID, primary_key=True)
    subject_id: Mapped[str] = mapped_column(ID)
    max_score: Mapped[Decimal] = mapped_column(SCORE)

    assessment: Mapped[Assessment] = relationship(viewonly=True)
    topic: Mapped[Topic] = relationship(viewonly=True)


class AssessmentResult(Base):
    __tablename__ = "assessment_results"
    __table_args__ = (
        ForeignKeyConstraint(
            ["assessment_id", "class_id"], ["assessments.id", "assessments.class_id"],
            name="fk_result_assessment_class",
        ),
        ForeignKeyConstraint(
            ["student_id", "class_id"], ["enrollments.student_id", "enrollments.class_id"],
            name="fk_result_enrollment",
        ),
        CheckConstraint("score >= 0", name="ck_result_score_nonnegative"),
    )

    student_id: Mapped[str] = mapped_column(ID, primary_key=True)
    assessment_id: Mapped[str] = mapped_column(ID, primary_key=True)
    class_id: Mapped[str] = mapped_column(ID)
    score: Mapped[Decimal] = mapped_column(SCORE)

    assessment: Mapped[Assessment] = relationship(viewonly=True)
    enrollment: Mapped[Enrollment] = relationship(viewonly=True)


class TopicResult(Base):
    __tablename__ = "topic_results"
    __table_args__ = (
        ForeignKeyConstraint(
            ["student_id", "assessment_id"], ["assessment_results.student_id", "assessment_results.assessment_id"],
            name="fk_topic_result_general",
        ),
        ForeignKeyConstraint(
            ["assessment_id", "topic_id"], ["assessment_topics.assessment_id", "assessment_topics.topic_id"],
            name="fk_topic_result_assessment_topic",
        ),
        CheckConstraint("score >= 0", name="ck_topic_result_score_nonnegative"),
    )

    student_id: Mapped[str] = mapped_column(ID, primary_key=True)
    assessment_id: Mapped[str] = mapped_column(ID, primary_key=True)
    topic_id: Mapped[str] = mapped_column(ID, primary_key=True)
    score: Mapped[Decimal] = mapped_column(SCORE)

    assessment_result: Mapped[AssessmentResult] = relationship(viewonly=True)
    assessment_topic: Mapped[AssessmentTopic] = relationship(viewonly=True)
