"""Integração opt-in com uma base MySQL local destinada apenas aos testes."""

from dataclasses import replace
from decimal import Decimal
import os
from pathlib import Path
import re

import pandas as pd
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from ae_ai.database.config import DatabaseSettings
from ae_ai.database.session import create_database_engine
from ae_ai.etl.extract import CSVExtractor
from ae_ai.etl.load import ImportConflict, load_records
from ae_ai.etl.transform import transform
from ae_ai.models import Base


pytestmark = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data/raw/edumetrics_notas_simuladas.csv"


@pytest.fixture(scope="module")
def mysql_engine():
    database = os.environ.get("AE_AI_TEST_DATABASE")
    if not database:
        pytest.skip("Defina AE_AI_TEST_DATABASE para validar um schema MySQL de teste local.")
    if not re.fullmatch(r"ae_ai_test(?:_[a-z0-9_]{1,40})?", database):
        pytest.fail("Use um schema dedicado chamado ae_ai_test ou ae_ai_test_<sufixo>.")

    settings = DatabaseSettings.from_env()
    if settings.database.casefold() == database.casefold():
        pytest.fail("O schema de teste deve ser diferente do banco configurado para a aplicação.")
    if settings.host not in {"127.0.0.1", "localhost", "::1"}:
        pytest.fail("Este conjunto de testes de integração requer MySQL local.")

    engine = create_database_engine(replace(settings, database=database))
    try:
        # O lock é da sessão. Mantemos essa conexão para serializar a preparação do schema.
        with engine.connect() as guard:
            lock_name = f"ae-ai-test:{database}"
            lock = guard.scalar(text("SELECT GET_LOCK(:name, 5)"), {"name": lock_name})
            if lock != 1:
                pytest.fail("O schema dedicado está reservado por outra execução.")
            try:
                if guard.exec_driver_sql("SHOW FULL TABLES").first() is not None:
                    pytest.fail("O schema de teste deve estar vazio. Tabelas existentes foram preservadas.")
                try:
                    Base.metadata.create_all(engine)
                    yield engine
                finally:
                    Base.metadata.drop_all(engine)
            finally:
                guard.execute(text("SELECT RELEASE_LOCK(:name)"), {"name": lock_name})
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def imported_records(mysql_engine):
    raw = CSVExtractor(DATASET).read(as_text=True)
    result = transform(raw)
    assert result.invalid_count == 0
    load_records(mysql_engine, result.records)
    return result.records


def _result_counts(connection):
    return tuple(connection.exec_driver_sql(
        """
        SELECT (SELECT COUNT(*) FROM assessment_results),
               (SELECT COUNT(*) FROM topic_results)
        """
    ).one())


def _run_named_script(connection, filename):
    # Os scripts do repositório delimitam explicitamente cada instrução com um nome.
    script = (ROOT / "sql" / filename).read_text(encoding="utf-8")
    results = {}
    for block in script.split("-- name: ")[1:]:
        name, statement = block.split("\n", 1)
        result = connection.exec_driver_sql(statement.strip())
        if result.returns_rows:
            results[name] = result.mappings().all()
    return results


def test_import_stores_distinct_general_and_topic_results(mysql_engine, imported_records):
    assert len(imported_records) == 1440
    with mysql_engine.connect() as connection:
        assert _result_counts(connection) == (360, 1440)


def test_reimport_is_idempotent(mysql_engine, imported_records):
    report = load_records(mysql_engine, imported_records)

    assert not any(report.inserted.values())
    with mysql_engine.connect() as connection:
        assert _result_counts(connection) == (360, 1440)


def test_conflicting_import_rolls_back_new_rows(mysql_engine, imported_records):
    first = imported_records.iloc[0]
    original = imported_records.loc[
        imported_records["id_aluno"].eq(first["id_aluno"])
        & imported_records["id_avaliacao"].eq(first["id_avaliacao"])
    ]
    new_student_id = "SQL-DEMO-IMPORT-ROLLBACK"
    new_student = original.assign(id_aluno=new_student_id, nome_aluno="Aluno de teste de reversão")
    conflict = original.copy()
    first_index = conflict.index[0]
    delta = (
        Decimal("0.1") if first["nota_topico"] < first["nota_maxima_topico"]
        else Decimal("-0.1")
    )
    conflict.loc[first_index, "nota_topico"] += delta
    conflict["nota_geral"] += delta

    with pytest.raises(ImportConflict):
        load_records(mysql_engine, pd.concat([new_student, conflict], ignore_index=True))

    with mysql_engine.connect() as connection:
        assert _result_counts(connection) == (360, 1440)
        assert connection.scalar(
            text("SELECT COUNT(*) FROM students WHERE id = :id"), {"id": new_student_id},
        ) == 0
        observed_score = connection.scalar(
            text("SELECT score FROM assessment_results WHERE student_id = :student AND assessment_id = :assessment"),
            {"student": first["id_aluno"], "assessment": first["id_avaliacao"]},
        )
        assert observed_score == first["nota_geral"]


def test_result_requires_matching_enrollment(mysql_engine, imported_records):
    first = imported_records.iloc[0]
    student_id = "SQL-DEMO-NO-ENROLLMENT"
    values = {"student": student_id, "assessment": first["id_avaliacao"], "class": first["id_turma"]}
    with pytest.raises(IntegrityError, match="fk_result_enrollment"), mysql_engine.begin() as connection:
        connection.execute(text("INSERT INTO students (id, name) VALUES (:student, 'Aluno sem matrícula')"), values)
        connection.execute(text(
            """
            INSERT INTO assessment_results (student_id, assessment_id, class_id, score)
            VALUES (:student, :assessment, :class, 0)
            """
        ), values)

    with mysql_engine.connect() as connection:
        assert connection.scalar(text("SELECT COUNT(*) FROM students WHERE id = :student"), values) == 0
        assert _result_counts(connection) == (360, 1440)


def test_sql_queries_match_imported_data(mysql_engine, imported_records):
    with mysql_engine.connect() as connection:
        results = _run_named_script(connection, "01_read_only.sql")

    assert "fk_result_enrollment" in results["modelo_resultados"][0]["Create Table"]
    assert "fk_topic_result_assessment_topic" in results["modelo_topicos"][0]["Create Table"]
    assert [row["period"] for row in results["periodos"]] == ["2026.2"]

    offers = results["desempenho_por_oferta"]
    assert len(offers) == 8
    assert sum(row["resultados"] for row in offers) == 360
    for row in offers:
        general = (
            imported_records.loc[imported_records["id_turma"].eq(row["oferta_id"])]
            .drop_duplicates(["id_aluno", "id_avaliacao"])
        )
        ratios = 100 * general["nota_geral"] / general["nota_maxima_avaliacao"]
        assert float(row["media_pct"]) == pytest.approx(float(sum(ratios) / len(ratios)), abs=0.0051)
        assert row["minimo_pct"] == min(ratios)
        assert row["maximo_pct"] == max(ratios)

    subjects = results["desempenho_por_disciplina"]
    assert len(subjects) == 4
    assert sum(row["resultados"] for row in subjects) == 360

    topics = results["aproveitamento_por_topico"]
    assert len(topics) == 40
    assert sum(row["resultados"] for row in topics) == 1440
    for row in topics:
        source = imported_records.loc[imported_records["id_topico"].eq(row["topico_id"])]
        assert row["pontos_obtidos"] == sum(source["nota_topico"])
        assert row["pontos_possiveis"] == sum(source["nota_maxima_topico"])
        expected = 100 * row["pontos_obtidos"] / row["pontos_possiveis"]
        assert float(row["aproveitamento_pct"]) == pytest.approx(float(expected), abs=0.0051)

    expected_critical = {
        row["topico_id"] for row in topics
        if 100 * row["pontos_obtidos"] < 60 * row["pontos_possiveis"]
    }
    assert {row["topico_id"] for row in results["topicos_criticos"]} == expected_critical

    assert len(results["avaliacoes_por_aluno"]) == 120
    assert {row["avaliacoes_com_resultado"] for row in results["avaliacoes_por_aluno"]} == {3}
    assert len(results["evolucao"]) == 24
    assert sum(row["resultados"] for row in results["evolucao"]) == 360


def test_controlled_crud_sql_leaves_no_student(mysql_engine, imported_records):
    with mysql_engine.connect() as connection:
        results = _run_named_script(connection, "02_controlled_crud.sql")
        updated = results["conferir_atualizacao"][0]
        assert updated["id"].startswith("SQL-DEMO-")
        assert updated["name"] == "Aluno de demonstração atualizado"
        assert results["conferir_exclusao"][0]["restantes"] == 0
        assert results["conferir_reversao"][0]["restantes"] == 0

    with mysql_engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM students").scalar_one() == 30
