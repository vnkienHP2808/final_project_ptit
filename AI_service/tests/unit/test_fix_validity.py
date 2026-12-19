import json
import re
from datetime import date
from pathlib import Path

import pytest

from scripts import fix_validity

PLAN = json.loads((Path(fix_validity.__file__).parent / "validity_plan_2026-12-18.json").read_text(encoding="utf-8"))


def patterns(document: str) -> list[tuple[str, str]]:
    items = [i for i in PLAN["article_level"] if i["document"] == document]
    return [(fix_validity.path_pattern(i), i["effective_to"]) for i in items]


@pytest.mark.parametrize("item, path, expected", [
    ({"articles": [1]}, "Điều 1 > Khoản 2", True),
    ({"articles": [1]}, "Điều 1 (phần 1/3)", True),
    ({"articles": [1]}, "Điều 1", True),
    ({"articles": [1]}, "Điều 10", False),
    ({"articles": [1]}, "Điều 12 > Khoản 1", False),
    ({"path_pattern": "^Điều 5 > Khoản 12"}, "Điều 5 > Khoản 12", True),
    ({"path_pattern": "^Điều 5 > Khoản 12"}, "Điều 5 > Khoản 1–4", False),
])
def test_a_plan_item_selects_whole_articles_or_one_pattern(item, path, expected):
    assert bool(re.search(fix_validity.path_pattern(item), path)) is expected


@pytest.mark.parametrize("document, path, end", [
    ("12/2015/NĐ-CP", "Điều 5 > Khoản 1–4", "2020-12-05"),
    ("12/2015/NĐ-CP", "Điều 5 > Khoản 12", "2022-07-01"),
    ("12/2015/NĐ-CP", "Điều 5", "2022-07-01"),
    ("12/2015/NĐ-CP", "Điều 4 > Khoản 1–3", None),
    ("92/2015/TT-BTC", "Điều 18", "2026-07-01"),
    ("92/2015/TT-BTC", "Điều 8 > Khoản 2 > Điểm a", "2021-08-01"),
    ("92/2015/TT-BTC", "Phụ lục 01 (phần 1/3)", "2021-08-01"),
    ("92/2015/TT-BTC", "Mẫu số: 02/KK-TNCN (phần 1/2)", "2022-01-01"),
    ("130/2016/TT-BTC", "Điều 4", None),
])
def test_the_december_plan_gives_each_passage_one_end(document, path, end):
    assert [to for pattern, to in patterns(document) if re.search(pattern, path)] == ([end] if end else [])


def test_every_item_has_evidence_and_a_real_date():
    for item in PLAN["article_level"]:
        assert item["evidence"] and date.fromisoformat(item["effective_to"])
