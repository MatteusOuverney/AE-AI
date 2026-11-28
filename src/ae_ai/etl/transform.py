"""Validação e normalização das linhas de resultados acadêmicos."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from numbers import Real
import re

import pandas as pd


IDENTIFIER_COLUMNS = ("id_aluno", "id_turma", "id_disciplina", "id_avaliacao", "id_topico")
SCORE_COLUMNS = ("nota_topico", "nota_maxima_topico", "nota_geral", "nota_maxima_avaliacao")
REQUIRED_COLUMNS = (
    "id_aluno", "nome_aluno", "id_turma", "turma", "periodo_letivo",
    "id_disciplina", "disciplina", "id_avaliacao", "avaliacao", "data_avaliacao",
    "id_topico", "topico", *SCORE_COLUMNS,
)
RESULT_KEY = ["id_aluno", "id_avaliacao"]
TOPIC_RESULT_KEY = [*RESULT_KEY, "id_topico"]
MAX_SCORE = Decimal("999999.9999")
SCORE_PRECISION = Decimal("0.0001")
IDENTIFIER_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
PERIOD_PATTERN = re.compile(r"[0-9]{4}\.[1-9][0-9]{0,10}")
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

ENTITY_RULES = (
    (["id_aluno"], ["nome_aluno"]),
    (["id_turma"], ["turma", "periodo_letivo", "id_disciplina"]),
    (["id_disciplina"], ["disciplina"]),
    (["id_avaliacao"], ["avaliacao", "data_avaliacao", "id_turma", "nota_maxima_avaliacao"]),
    (["id_topico"], ["topico", "id_disciplina"]),
    (["id_avaliacao", "id_topico"], ["nota_maxima_topico"]),
)


class InvalidCSVStructure(ValueError):
    """O cabeçalho do CSV não corresponde ao formato acadêmico aceito."""


@dataclass(frozen=True)
class ValidationIssue:
    row_number: int
    code: str
    message: str
    column: str | None = None


@dataclass(frozen=True)
class TransformationResult:
    records: pd.DataFrame
    issues: tuple[ValidationIssue, ...]
    total_rows: int

    @property
    def valid_count(self) -> int:
        return len(self.records)

    @property
    def invalid_count(self) -> int:
        return self.total_rows - self.valid_count


def _normalize_score(value: object) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, Decimal, Real)):
        raise ValueError("A nota deve ser numérica.")
    try:
        score = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError("A nota deve ser numérica.") from None

    if not score.is_finite() or not 0 <= score <= MAX_SCORE:
        raise ValueError("A nota deve ser finita e estar entre 0 e 999999,9999.")

    normalized = score.quantize(SCORE_PRECISION)
    if normalized != score:
        raise ValueError("A nota pode ter até quatro casas decimais significativas.")
    return normalized


def _normalize_date(value: object) -> date:
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        parsed = value
    elif isinstance(value, str) and DATE_PATTERN.fullmatch(value.strip()):
        try:
            parsed = date.fromisoformat(value.strip())
        except ValueError:
            raise ValueError("A data informada não existe.") from None
    else:
        raise ValueError("Informe a data no formato AAAA-MM-DD.")

    if parsed.year < 1000:
        raise ValueError("O ano da avaliação deve ser de 1000 a 9999.")
    return parsed


def _normalize_field(column: str, value: object) -> str | date | Decimal:
    if column in SCORE_COLUMNS:
        return _normalize_score(value)
    if column == "data_avaliacao":
        return _normalize_date(value)
    if column == "periodo_letivo":
        # A inferência do Pandas pode ler o período atual como número decimal.
        period = str(value).strip()
        if not PERIOD_PATTERN.fullmatch(period):
            raise ValueError("Informe o período letivo no formato AAAA.N.")
        return period
    if not isinstance(value, str):
        raise ValueError("O campo deve ser texto.")
    value = value.strip()
    if column in IDENTIFIER_COLUMNS:
        if not IDENTIFIER_PATTERN.fullmatch(value):
            raise ValueError("Use de 1 a 64 caracteres ASCII alfanuméricos, hífen ou sublinhado.")
    elif not 1 <= len(value) <= 160 or "\x00" in value:
        raise ValueError("O rótulo deve conter de 1 a 160 caracteres e não conter caracteres nulos.")
    return value


def _normalize_rows(frame: pd.DataFrame, issues: list[ValidationIssue]) -> pd.DataFrame:
    rows = {}
    values_by_row = frame.loc[:, list(REQUIRED_COLUMNS)].itertuples(index=False, name=None)
    for row_number, values in enumerate(values_by_row, start=2):
        issue_count = len(issues)
        normalized = {}
        for column, value in zip(REQUIRED_COLUMNS, values, strict=True):
            if pd.api.types.is_scalar(value) and pd.isna(value):
                issues.append(ValidationIssue(row_number, "missing_value", "O campo é obrigatório.", column))
                continue
            if isinstance(value, str) and not value.strip():
                issues.append(ValidationIssue(row_number, "missing_value", "O campo é obrigatório.", column))
                continue
            try:
                normalized[column] = _normalize_field(column, value)
            except ValueError as error:
                issues.append(ValidationIssue(row_number, "invalid_value", str(error), column))

        if len(issues) != issue_count:
            continue
        bounds = (("nota_topico", "nota_maxima_topico"), ("nota_geral", "nota_maxima_avaliacao"))
        for score, maximum in bounds:
            if normalized[maximum] <= 0 or normalized[score] > normalized[maximum]:
                issues.append(ValidationIssue(
                    row_number, "score_out_of_bounds",
                    f"{score} deve estar entre zero e {maximum}, que deve ser positiva.", score,
                ))
        if len(issues) == issue_count:
            rows[row_number] = normalized

    return pd.DataFrame.from_dict(rows, orient="index", columns=REQUIRED_COLUMNS)


def _report_rows(
    issues: list[ValidationIssue], rows: pd.DataFrame, code: str, message: str
) -> None:
    issues.extend(ValidationIssue(row_number, code, message) for row_number in rows.index)


def _exclude_reported_rows(rows: pd.DataFrame, issues: list[ValidationIssue]) -> pd.DataFrame:
    excluded = {issue.row_number for issue in issues}
    return rows.loc[~rows.index.isin(excluded)]


def _validate_duplicate_keys(rows: pd.DataFrame, issues: list[ValidationIssue]) -> pd.DataFrame:
    duplicate_rows = rows.loc[rows.duplicated(TOPIC_RESULT_KEY, keep=False)]
    for _, group in duplicate_rows.groupby(TOPIC_RESULT_KEY, sort=False):
        if len(group.drop_duplicates()) == 1:
            _report_rows(issues, group.iloc[1:], "duplicate_row", "Linha repetida. A primeira ocorrência foi mantida.")
        else:
            _report_rows(issues, group, "conflicting_duplicate", "A chave do resultado por tópico tem valores conflitantes.")
    return _exclude_reported_rows(rows, issues)


def _validate_entities(rows: pd.DataFrame, issues: list[ValidationIssue]) -> pd.DataFrame:
    for key, attributes in ENTITY_RULES:
        variants = rows.loc[:, [*key, *attributes]].drop_duplicates()
        conflicts = variants.loc[variants.duplicated(key, keep=False), key].drop_duplicates()
        if conflicts.empty:
            continue
        affected = rows.loc[rows.set_index(key).index.isin(conflicts.set_index(key).index)]
        _report_rows(
            issues, affected, "inconsistent_entity",
            f"A chave {' + '.join(key)} possui valores divergentes em {' / '.join(attributes)}.",
        )
    return _exclude_reported_rows(rows, issues)


def _validate_result_totals(rows: pd.DataFrame, issues: list[ValidationIssue]) -> pd.DataFrame:
    for _, group in rows.groupby(RESULT_KEY, sort=False):
        if group["nota_geral"].nunique() != 1:
            _report_rows(issues, group, "inconsistent_general_score", "A nota geral varia no mesmo resultado acadêmico.")
            continue
        if (
            sum(group["nota_topico"]) != group["nota_geral"].iat[0]
            or sum(group["nota_maxima_topico"]) != group["nota_maxima_avaliacao"].iat[0]
        ):
            _report_rows(
                issues, group, "inconsistent_total",
                "A soma das notas ou dos máximos por tópico diverge do total da avaliação.",
            )
    return _exclude_reported_rows(rows, issues)


def _validate_topic_sets(rows: pd.DataFrame, issues: list[ValidationIssue]) -> pd.DataFrame:
    topics_by_result = rows.groupby(RESULT_KEY, sort=False)["id_topico"].agg(frozenset)
    variants = topics_by_result.groupby(level="id_avaliacao", sort=False).nunique()
    inconsistent = rows.loc[rows["id_avaliacao"].isin(variants[variants > 1].index)]
    _report_rows(
        issues, inconsistent, "inconsistent_topic_set",
        "A avaliação tem conjuntos de tópicos diferentes entre resultados dos alunos.",
    )
    return rows.drop(index=inconsistent.index)


def transform(frame: pd.DataFrame) -> TransformationResult:
    """Retorna os registros válidos e os motivos de exclusão por posição no CSV."""
    expected = set(REQUIRED_COLUMNS)
    actual = set(frame.columns)
    if expected != actual or frame.columns.has_duplicates:
        missing = ", ".join(sorted(expected - actual)) or "nenhuma"
        unexpected = ", ".join(sorted(map(str, actual - expected))) or "nenhuma"
        duplicate = " Cabeçalho com nomes repetidos." if frame.columns.has_duplicates else ""
        raise InvalidCSVStructure(f"Colunas ausentes: {missing}. Colunas inesperadas: {unexpected}.{duplicate}")

    issues: list[ValidationIssue] = []
    rows = _normalize_rows(frame, issues)
    rows = _validate_duplicate_keys(rows, issues)
    rows = _validate_entities(rows, issues)
    rows = _validate_result_totals(rows, issues)
    rows = _validate_topic_sets(rows, issues)
    return TransformationResult(
        rows.reset_index(drop=True),
        tuple(sorted(issues, key=lambda issue: issue.row_number)),
        len(frame),
    )
