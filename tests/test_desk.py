import json
from pathlib import Path

import openpyxl
import pytest

from packline import desk, reports, site
from packline.__main__ import main, settings

ROOT = Path(__file__).parents[1]
CONFIG = ROOT / "config.yml"


@pytest.fixture()
def d():
    return desk.load(settings(CONFIG))


@pytest.fixture()
def copy(tmp_path):
    for name in ("programmes", "plan", "actions", "money"):
        path = tmp_path / f"data/programmes/{name}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text((ROOT / f"data/programmes/{name}.csv").read_text(encoding="utf8"), encoding="utf8")
    (tmp_path / "config.yml").write_text(CONFIG.read_text(encoding="utf8"), encoding="utf8")
    return tmp_path


def change(folder, name, old, new):
    path = folder / f"data/programmes/{name}.csv"
    text = path.read_text(encoding="utf8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf8")


def test_health_is_worst_first(d):
    h = desk.health(d)
    assert [x["slip"] for x in h] == sorted((x["slip"] for x in h), reverse=True)
    assert {x["programme"]: x["colour"] for x in h} == {"Ferry": "red", "Kite": "red", "Loom": "amber", "Bison": "green", "Comet": "green"}


def test_chase_lists_only_tasks_that_can_move_now(d):
    for x in desk.chase(d, 99):
        tasks = d.programmes[x["programme"]].tasks
        t = tasks[x["task"]]
        assert t.done is None
        assert t.started is not None or all(tasks[n].done is not None for n, _, _ in t.needs)


def test_chase_respects_the_weekly_limit(d):
    assert len(desk.chase(d)) <= d.cfg["follow_up"]["a_week"]
    late = [x["days_late"] for x in desk.chase(d)]
    assert late == sorted(late, reverse=True)


def test_actions_escalate_when_old_or_when_a_customer_waits(d):
    got = {a["id"]: (a["state"], a["overdue"]) for a in desk.actions(d)}
    assert got["A01"] == ("Escalate", 10)  # old
    assert got["A03"] == ("Escalate", 2)  # new, but the customer waits
    assert got["A04"] == ("Overdue", 3)
    assert got["A05"] == ("Open", 0)
    assert got["A06"] == ("Closed", 0)


def test_a_payment_moves_with_its_task(d):
    before = {(m["programme"], m["what"]): m for m in desk.money(d)}
    ferry = before[("Ferry", "50% at pilot sign-off")]
    assert ferry["days_late"] == next(x["days_late"] for x in desk.health(d) if x["programme"] == "Ferry")
    assert before[("Kite", "Development order from customer")]["received"]


def test_what_if_moves_the_line_and_leaves_the_plan_alone(d):
    before = desk.health(d)
    moved = {t.id: n for t, n in desk.what_if(d, "Ferry", 7, 10)}
    assert moved == dict.fromkeys(range(7, 17), 10)
    assert desk.health(d) == before


def test_what_if_on_a_task_with_slack(d):
    moved = {t.id: n for t, n in desk.what_if(d, "Comet", 14, 1)}
    assert moved == {14: 1}


@pytest.mark.parametrize("name, task", [("Nobody", 1), ("Ferry", 1), ("Ferry", 99)])
def test_what_if_needs_an_open_task(d, name, task):
    with pytest.raises(ValueError):
        desk.what_if(d, name, task, 5)


@pytest.mark.parametrize(
    "file, old, new, message",
    [
        ("plan", "Kite,2,", "Kite,1,", "appears twice"),
        ("plan", "Kite,2,", "Swan,2,", "not in programmes.csv"),
        ("plan", ",1FS,", ",40FS,", "not in the plan"),
        ("plan", ",1FS,", ",16FS,", "wait for each other"),
        ("plan", "days_left", "remaining", "missing column days_left"),
        ("actions", "A01,Ferry", "A01,Swan", "unknown programme"),
    ],
)
def test_bad_files_are_named(copy, file, old, new, message):
    change(copy, file, old, new)
    with pytest.raises(ValueError, match=message):
        desk.actions(desk.load(settings(copy / "config.yml")))


def test_workbook_is_live(d, tmp_path):
    out = tmp_path / "t.xlsx"
    reports.tracker(d, json.loads((ROOT / "reports/results.json").read_text(encoding="utf8")), out)
    book = openpyxl.load_workbook(out)
    assert book.sheetnames == ["Programmes", "Chase this week", "Actions", "Payments", "Plan", "Which limit works", "Holidays"]
    assert [book["Programmes"][f"A{i}"].value for i in range(5, 10)] == [x["programme"] for x in desk.health(d)]
    assert book["Programmes"]["K5"].value.startswith("=IF(J5>")
    assert "NETWORKDAYS.INTL" in book["Actions"]["J5"].value
    assert book["Plan"].max_row == 4 + 5 * 16


def test_weekly_status_and_minutes(d):
    text = reports.weekly(d)
    assert text.startswith("# Weekly programme status, 15 Jan 2027")
    assert "3 of 5 programmes need attention" in text and "Rs 12 lakh" in text
    m = reports.minutes(d, "Loom")
    assert "| A04 |" in m and "| A01 |" not in m


def test_page_holds_its_data(d, tmp_path):
    result = json.loads((ROOT / "reports/results.json").read_text(encoding="utf8"))
    site.build(site.page_data(d, result), tmp_path / "index.html")
    page = (tmp_path / "index.html").read_text(encoding="utf8")
    assert "/*DATA*/null" not in page and '"Ferry"' in page
    assert len(result["quiz"]) == 12 and sum(q["end"] > 0.05 for q in result["quiz"]) == 6


@pytest.mark.parametrize(
    "words, want",
    [(["status"], "Ferry"), (["chase", "--top", "1"], "enclosures"), (["actions"], "Escalate"), (["what-if", "Ferry", "7", "3"], "+3 days"), (["minutes", "Kite"], "# Kite")],
)
def test_commands(capsys, words, want):
    assert main(["--config", str(CONFIG), *words]) == 0
    assert want in capsys.readouterr().out


def test_a_mistake_gives_a_message_not_a_crash(caplog):
    assert main(["--config", str(CONFIG), "minutes", "Swan"]) == 1
    assert "no programme called" in caplog.text


def test_readme_numbers_match_the_results():
    r = json.loads((ROOT / "reports/results.json").read_text(encoding="utf8"))
    text = (ROOT / "README.md").read_text(encoding="utf8")
    for k, v in r["limits"].items():
        if 0.01 <= float(k) <= 0.1:
            row = next(x for x in text.splitlines() if x.replace("*", "").startswith(f"| {float(k):.0%} |"))
            assert f"{v['found']:.0%}" in row and f"{v['false_alarm']:.0%}" in row
