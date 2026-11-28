"""Contratos do extrator e das regras de integridade do CSV."""

from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import sys

import pandas as pd
import pytest

from ae_ai.etl.extract import CSVExtractor
from ae_ai.etl.load import main as import_csv
from ae_ai.etl.transform import InvalidCSVStructure, transform


DATASET = Path(__file__).resolve().parents[1] / "data/raw/edumetrics_notas_simuladas.csv"


@pytest.fixture
def academic_rows():
    baseline = {
        "id_aluno": "S1",
        "nome_aluno": "Aluno de teste",
        "id_turma": "T1",
        "turma": "Turma de teste",
        "periodo_letivo": " 2026.2 ",
        "id_disciplina": "D1",
        "disciplina": "Disciplina de teste",
        "id_avaliacao": "A1",
        "avaliacao": "Avaliação de teste",
        "data_avaliacao": " 2026-09-10 ",
        "nota_geral": "3.1",
        "nota_maxima_avaliacao": "5.0",
    }
    return pd.DataFrame([
        {**baseline, "id_topico": " P1 ", "topico": "Tópico 1", "nota_topico": "1.1", "nota_maxima_topico": "2"},
        {**baseline, "id_topico": "P2", "topico": "Tópico 2", "nota_topico": "2.0", "nota_maxima_topico": "3"},
    ])


def test_extract_reads_original_and_preserves_shape():
    assert CSVExtractor(DATASET).read().shape == (1440, 16)


def test_extract_reports_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        CSVExtractor(tmp_path / "missing.csv").read()


def test_transform_original_preserves_all_valid_rows():
    frame = CSVExtractor(DATASET).read(as_text=True)
    result = transform(frame)

    assert result.total_rows == result.valid_count == 1440
    assert result.invalid_count == 0
    assert result.issues == ()
    assert result.records[["id_aluno", "id_avaliacao"]].drop_duplicates().shape[0] == 360
    assert frame["periodo_letivo"].iat[0] == "2026.2"


def test_transform_normalizes_text_dates_and_exact_scores(academic_rows):
    result = transform(academic_rows)

    assert result.valid_count == 2
    first = result.records.iloc[0]
    assert first["id_topico"] == "P1"
    assert first["periodo_letivo"] == "2026.2"
    assert first["data_avaliacao"] == date(2026, 9, 10)
    assert isinstance(first["nota_topico"], Decimal)
    assert first["nota_topico"] == Decimal("1.1000")
    assert academic_rows.iloc[0]["id_topico"] == " P1 "


def test_transform_rejects_unrecognized_csv_structure(academic_rows):
    malformed = academic_rows.rename(columns={"id_topico": "unknown"})

    with pytest.raises(InvalidCSVStructure, match=r"id_topico.+unknown"):
        transform(malformed)


@pytest.mark.parametrize(("column", "value", "code"), [
    ("nota_topico", None, "missing_value"),
    ("nota_topico", " ", "missing_value"),
    ("nota_topico", "-1", "invalid_value"),
    ("nota_topico", "inf", "invalid_value"),
    ("nota_topico", "1.10001", "invalid_value"),
    ("nota_topico", "2.1", "score_out_of_bounds"),
    ("nota_topico", "a", "invalid_value"),
    ("nota_maxima_topico", "0", "score_out_of_bounds"),
    ("data_avaliacao", "2026-02-30", "invalid_value"),
    ("id_aluno", "Nome em vez de ID", "invalid_value"),
])
def test_transform_reports_invalid_inputs_and_excludes_incomplete_result(academic_rows, column, value, code):
    academic_rows.loc[0, column] = value
    result = transform(academic_rows)

    assert result.invalid_count == 2
    assert result.valid_count == 0
    assert [(i.row_number, i.code) for i in result.issues] == [(2, code), (3, "inconsistent_total")]


def test_transform_preserves_first_exact_duplicate(academic_rows):
    frame = pd.concat([academic_rows, academic_rows.iloc[[0]]])
    result = transform(frame)

    assert result.valid_count == 2
    assert result.invalid_count == 1
    assert [(i.row_number, i.code) for i in result.issues] == [(4, "duplicate_row")]


def test_transform_reports_each_conflicting_duplicate(academic_rows):
    conflict = academic_rows.iloc[[0]].assign(nota_topico="1.2")
    result = transform(pd.concat([academic_rows, conflict]))

    assert result.valid_count == 0
    assert {(i.row_number, i.code) for i in result.issues} == {
        (2, "conflicting_duplicate"), (3, "inconsistent_total"), (4, "conflicting_duplicate"),
    }


def test_transform_reports_conflicting_entity_metadata(academic_rows):
    academic_rows.loc[1, "turma"] = "Nome conflitante"
    result = transform(academic_rows)

    assert result.valid_count == 0
    assert [(i.row_number, i.code) for i in result.issues] == [(2, "inconsistent_entity"), (3, "inconsistent_entity")]


def test_transform_reports_divergent_repeated_general_scores(academic_rows):
    academic_rows.loc[1, "nota_geral"] = "3.2"
    result = transform(academic_rows)

    assert result.valid_count == 0
    assert {i.code for i in result.issues} == {"inconsistent_general_score"}


def test_transform_reports_divergent_sum_of_topic_scores(academic_rows):
    result = transform(academic_rows.assign(nota_geral="3.2"))

    assert result.valid_count == 0
    assert {i.code for i in result.issues} == {"inconsistent_total"}


def test_transform_rejects_incompatible_topic_sets(academic_rows):
    another_student = academic_rows.assign(id_aluno="S2", nome_aluno="Outro estudante").copy()
    another_student.loc[0, ["id_topico", "topico"]] = ["P3", "Tópico 3"]
    result = transform(pd.concat([academic_rows, another_student]))

    assert result.valid_count == 0
    assert result.invalid_count == 4
    assert {i.code for i in result.issues} == {"inconsistent_topic_set"}


def test_transform_handles_header_only_csv(academic_rows):
    result = transform(academic_rows.iloc[0:0])
    assert result.records.empty
    assert result.total_rows == result.invalid_count == 0
    assert result.issues == ()


def test_extract_text_preserves_leading_zeros_and_literal_period(tmp_path, academic_rows):
    path = tmp_path / "input.csv"
    academic_rows.assign(id_aluno="001", periodo_letivo="2026.10").to_csv(path, index=False)

    frame = CSVExtractor(path).read(as_text=True)
    result = transform(frame)

    assert result.records.iloc[0]["id_aluno"] == "001"
    assert result.records.iloc[0]["periodo_letivo"] == "2026.10"


def test_extract_duplicate_csv_heading_is_rejected(tmp_path, academic_rows):
    path = tmp_path / "duplicate.csv"
    pd.concat([academic_rows, academic_rows[["id_topico"]]], axis=1).to_csv(path, index=False)

    with pytest.raises(InvalidCSVStructure, match=r"id_topico\.1"):
        transform(CSVExtractor(path).read(as_text=True))


def test_extract_rejects_extra_fields_in_data(tmp_path):
    path = tmp_path / "malformed.csv"
    path.write_text("a,b\n1,2,3\n", encoding="utf-8")

    with pytest.raises(pd.errors.ParserError, match="mais campos"):
        CSVExtractor(path).read(as_text=True)


def test_import_reports_empty_csv_without_connecting(tmp_path, monkeypatch):
    source = tmp_path / "empty.csv"
    source.touch()
    report = tmp_path / "processed" / "report.json"
    monkeypatch.setattr(sys, "argv", ["load", "--source", str(source), "--report", str(report)])

    with pytest.raises(SystemExit) as stopped:
        import_csv()

    assert stopped.value.code == 2
    assert json.loads(report.read_text(encoding="utf-8"))["error"]
    assert list(report.parent.iterdir()) == [report]


def test_import_protects_original_csv_as_report_target(tmp_path, monkeypatch):
    source = tmp_path / "other.csv"
    monkeypatch.setattr(sys, "argv", ["load", "--source", str(source), "--report", str(DATASET)])

    with pytest.raises(SystemExit) as stopped:
        import_csv()

    assert stopped.value.code == 2
    assert CSVExtractor(DATASET).read().shape == (1440, 16)
