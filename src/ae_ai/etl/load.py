"""Importação transacional dos registros acadêmicos validados."""

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd
from sqlalchemy import Connection, Engine, Table, insert, select, text, tuple_
from sqlalchemy.exc import SQLAlchemyError

from ae_ai.database.config import DatabaseConfigurationError
from ae_ai.database.session import create_database_engine
from ae_ai.etl.extract import CSVExtractor
from ae_ai.etl.transform import InvalidCSVStructure, transform
from ae_ai.models import (
    Assessment, AssessmentResult, AssessmentTopic, Base, ClassOffering,
    Enrollment, Student, Subject, Topic, TopicResult,
)

DEFAULT_SOURCE = Path("data/raw/edumetrics_notas_simuladas.csv")
DEFAULT_REPORT = Path("data/processed/import-report.json")
LOCK_NAME = "CONCAT('ae-ai:', LEFT(SHA2(DATABASE(), 256), 56))"
BATCH_SIZE = 500

TABLE_COLUMNS = (
    (Student, {"id_aluno": "id", "nome_aluno": "name"}),
    (Subject, {"id_disciplina": "id", "disciplina": "name"}),
    (ClassOffering, {
        "id_turma": "id", "id_disciplina": "subject_id", "turma": "label", "periodo_letivo": "period",
    }),
    (Enrollment, {"id_aluno": "student_id", "id_turma": "class_id"}),
    (Assessment, {
        "id_avaliacao": "id", "id_turma": "class_id", "id_disciplina": "subject_id",
        "avaliacao": "label", "data_avaliacao": "held_on", "nota_maxima_avaliacao": "max_score",
    }),
    (Topic, {"id_topico": "id", "id_disciplina": "subject_id", "topico": "label"}),
    (AssessmentTopic, {
        "id_avaliacao": "assessment_id", "id_topico": "topic_id",
        "id_disciplina": "subject_id", "nota_maxima_topico": "max_score",
    }),
    (AssessmentResult, {
        "id_aluno": "student_id", "id_avaliacao": "assessment_id", "id_turma": "class_id",
        "nota_geral": "score",
    }),
    (TopicResult, {
        "id_aluno": "student_id", "id_avaliacao": "assessment_id", "id_topico": "topic_id",
        "nota_topico": "score",
    }),
)


class ImportConflict(ValueError):
    """A mesma chave já possui dados diferentes ou há outra carga em andamento."""


@dataclass(frozen=True)
class LoadReport:
    inserted: dict[str, int]


def _insert_new_rows(connection: Connection, table: Table, rows: list[dict]) -> int:
    primary_key = tuple(table.primary_key.columns)
    key_names = tuple(column.name for column in primary_key)
    inserted = 0
    for start in range(0, len(rows), BATCH_SIZE):
        batch = rows[start:start + BATCH_SIZE]
        keys = [tuple(row[name] for name in key_names) for row in batch]
        if len(primary_key) == 1:
            key_filter = primary_key[0].in_([key[0] for key in keys])
        else:
            key_filter = tuple_(*primary_key).in_(keys)

        existing = {
            tuple(row[name] for name in key_names): dict(row)
            for row in connection.execute(select(table).where(key_filter)).mappings()
        }
        new_rows = []
        for key, candidate in zip(keys, batch, strict=True):
            previous = existing.get(key)
            if previous is None:
                new_rows.append(candidate)
            elif previous != candidate:
                raise ImportConflict(f"A tabela {table.name} já contém dados diferentes para a chave {key!r}.")
        if new_rows:
            connection.execute(insert(table), new_rows)
            inserted += len(new_rows)
    return inserted


def load_records(engine: Engine, records: pd.DataFrame) -> LoadReport:
    """Carrega o resultado de transform(), mantendo registros existentes idênticos."""
    inserted = {}
    with engine.connect() as connection:
        # O bloqueio consultivo serializa importações do mesmo banco, inclusive entre processos.
        acquired = connection.scalar(text(f"SELECT GET_LOCK({LOCK_NAME}, 15)"))
        connection.commit()
        if acquired != 1:
            raise ImportConflict("O banco está ocupado com outra importação.")

        try:
            with connection.begin():
                for model, columns in TABLE_COLUMNS:
                    rows = (
                        records.loc[:, list(columns)]
                        .drop_duplicates()
                        .rename(columns=columns)
                        .to_dict(orient="records")
                    )
                    table = model.__table__
                    inserted[table.name] = _insert_new_rows(connection, table, rows)
        finally:
            if not connection.invalidated:
                connection.scalar(text(f"SELECT RELEASE_LOCK({LOCK_NAME})"))

    return LoadReport(inserted)


def _write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    file = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temporary = Path(file.name)
    try:
        with file:
            file.write(content)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Valida e importa um CSV acadêmico no MySQL local.")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="Caminho do CSV original.")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT, help="Caminho do relatório JSON.")
    parser.add_argument("--allow-rejected", action="store_true", help="Importa as linhas válidas mesmo se houver rejeições.")
    args = parser.parse_args()
    destination = args.report.resolve()
    if destination == args.source.resolve() or destination.is_relative_to(DEFAULT_SOURCE.parent.resolve()):
        parser.exit(2, "O relatório deve ser gravado fora dos arquivos brutos.\n")
    try:
        result = transform(CSVExtractor(args.source).read(as_text=True))
    except (InvalidCSVStructure, pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeError, OSError) as error:
        _write_report(args.report, {"error": str(error)})
        parser.exit(2, f"Falha ao ler o CSV. Consulte {args.report}.\n")

    _write_report(args.report, {
        "total_rows": result.total_rows, "valid_rows": result.valid_count,
        "rejected_rows": result.invalid_count, "issues": [asdict(issue) for issue in result.issues],
    })
    print(f"Linhas lidas: {result.total_rows}, válidas: {result.valid_count}, rejeitadas: {result.invalid_count}.")
    if not result.valid_count or (result.invalid_count and not args.allow_rejected):
        parser.exit(2, f"Importação interrompida. Consulte {args.report}.\n")

    try:
        engine = create_database_engine()
        try:
            # DDL é independente da transação que grava os dados no MySQL.
            Base.metadata.create_all(engine)
            loaded = load_records(engine, result.records)
        finally:
            engine.dispose()
    except (DatabaseConfigurationError, ImportConflict) as error:
        parser.exit(1, f"Importação interrompida. {error}\n")
    except SQLAlchemyError:
        parser.exit(1, "Falha no MySQL durante a importação. Verifique o serviço e a configuração local.\n")

    print("Novas linhas por tabela:")
    for table_name, count in loaded.inserted.items():
        print(f"  {table_name}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
