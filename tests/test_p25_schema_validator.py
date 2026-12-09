"""P25: позитивный и негативные кейсы для валидатора. Сеть не используется.

Фикстуры и описание ожидаемого поведения: tests/fixtures/p25/README.md.
Обе найденные ошибки (невозможная дата и противоречивая хронология кейса)
исправлены, маркеры xfail сняты.
"""

from __future__ import annotations

import copy
import json
import os
import sys

import pytest
from jsonschema import Draft7Validator

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from legal_agent_harness import CaseValidationError, load_cases, validate_case  # noqa: E402

FIXTURES = os.path.join(ROOT, "tests", "fixtures", "p25")


def _fixture(name: str) -> str:
    return os.path.join(FIXTURES, name + ".jsonl")


@pytest.fixture(scope="module")
def case_schema():
    with open(
        os.path.join(ROOT, "schemas", "calibration_case.schema.json"), encoding="utf-8"
    ) as stream:
        schema = json.load(stream)
    Draft7Validator.check_schema(schema)
    return Draft7Validator(schema)


def test_schema_accepts_shipped_non_amendment_predicates(case_schema):
    cases = load_cases(os.path.join(ROOT, "examples", "cases.jsonl"))
    for case in cases:
        case_schema.validate(case)


@pytest.mark.parametrize(
    "doc_type, predicate, accepted",
    [
        ("amending_act", "изменена", True),
        ("amending_act", "дополнена", True),
        ("amending_act", "введена", True),
        ("amending_act", "изложена_в_новой_редакции", True),
        ("amending_act", "признана_утратившей_силу", True),
        ("amending_act", "исключена", True),
        ("amending_act", "уточнена", True),
        ("amending_act", "отсылает_к", False),
        ("amending_act", "предоставляет_охрану", False),
        ("amending_act", "влечёт_изменение", False),
        ("amending_act", "требует_приведения_в_соответствие", False),
        ("amending_act", "заменена", False),
        ("amending_act", " дополнена ", False),
        ("statute", "любой_предикат", True),
        ("statute", " требует ", True),
        ("statute", "\ufeff", True),
        ("statute", "", False),
        ("statute", " \t\r\n", False),
        ("statute", "\u001c\u0085\u00a0", False),
        ("statute", "\u1680\u2000\u2028\u2029\u202f\u205f\u3000", False),
        ("amending-act", "отсылает_к", True),
        ("amending_act ", "отсылает_к", True),
    ],
)
def test_schema_predicate_rules_match_validate_case(
    case_schema, doc_type, predicate, accepted
):
    (case,) = load_cases(_fixture("valid"))
    case["source"]["doc_type"] = doc_type
    case["expected"]["predicate"] = predicate
    if accepted:
        assert validate_case(case) is case
    else:
        with pytest.raises(CaseValidationError, match="predicate"):
            validate_case(case)
    assert case_schema.is_valid(case) is accepted


def test_valid_case_accepted():
    (case,) = load_cases(_fixture("valid"))
    assert case["expected"]["predicate"] == "дополнена"


def test_unknown_predicate_rejected():
    with pytest.raises(CaseValidationError, match="predicate"):
        load_cases(_fixture("invalid_predicate"))


def test_impossible_date_rejected():
    """Дата 2013-02-30 отвергается (календарная проверка добавлена в P25)."""
    with pytest.raises(CaseValidationError, match="effective_from"):
        load_cases(_fixture("invalid_date"))


@pytest.mark.parametrize(
    "field, value",
    [
        ("effective_from", "2013-07-01"),  # раньше source.effective_date
        ("effective_to", "2013-07-31"),  # раньше effective_from
    ],
)
def test_inconsistent_chronology_rejected(field, value):
    (case,) = load_cases(_fixture("valid"))
    case = copy.deepcopy(case)
    case["expected"][field] = value
    with pytest.raises(CaseValidationError, match=f"хронология: {field}"):
        validate_case(case)


@pytest.mark.parametrize(
    "field, value",
    [
        ("effective_from", "2013"),  # год источника: противоречия нет
        ("effective_from", "2013-08"),  # месяц источника: противоречия нет
        ("effective_to", None),  # отсутствие даты — не ошибка
    ],
)
def test_partial_or_missing_dates_are_not_a_chronology_error(field, value):
    (case,) = load_cases(_fixture("valid"))
    case = copy.deepcopy(case)
    case["expected"][field] = value
    assert validate_case(case) is case
