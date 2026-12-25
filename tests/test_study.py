import json
from pathlib import Path

import pytest

from packline.dslib import Project
from packline.plan import Task
from packline.study import alarm, follow, held_out, outcome, ranking, reviews, weights


def row(code, roll, real, length=100):
    return {"code": code, "roll": roll, "real": real, "length": length}


ROWS = [row("a", 10, 20), row("b", 3, 15), row("c", 0, 30), row("d", 0, 0), row("e", 8, 1), row("f", 0, -5)]


def test_alarm_counts():
    assert alarm(ROWS, "roll", 0.02, 0.05) == {"found": 0.667, "false_alarm": 0.333, "right": 0.667}
    assert alarm(ROWS, "roll", 0.05, 0.05)["found"] == 0.333


def test_each_project_counts_once():
    assert weights(["a", "a", "b"]).tolist() == [0.5, 0.5, 1]
    many = ROWS + [ROWS[0]] * 9
    assert alarm(many, "roll", 0.02, 0.05) == alarm(ROWS, "roll", 0.02, 0.05)


def test_ranking_runs_from_half_to_one():
    same = [row("a", 5, 20), row("b", 5, 0)]
    clear = [row("a", 9, 20), row("b", 1, 0)]
    assert ranking(same, "roll", 0.05) == 0.5
    assert ranking(clear, "roll", 0.05) == 1


def test_outcome_of_a_group():
    assert outcome(ROWS, 0.02, 0.2, 0.05) == {"reviews": 3, "projects": 3, "ended_late": 0.667, "median_end": 0.15}


def test_held_out_finds_a_planted_limit():
    rows = [row(f"l{i}", 4, 20) for i in range(20)] + [row(f"f{i}", 1, 0) for i in range(20)]
    h = held_out(rows, [0.0, 0.02, 0.05], 0.05, 0.05, 1, 20)
    assert h["most_chosen"] == 0.02 and h["found"] == 1 and h["usual_found"] == 0


def test_follow_ranks_by_the_rule():
    tasks = [{"due": i, "roll": -i, "waiting": 0, "late": i >= 5} for i in range(10)]
    assert follow([{"code": "a", "tasks": tasks}], "roll", 5, 1) == 1
    assert follow([{"code": "a", "tasks": tasks}], "due", 5, 1) == 0


def test_a_review_uses_only_what_was_known():
    tasks = {1: Task(1, "a", 0, 9, started=0, left=7, part=0.4), 2: Task(2, "b", 10, 19, [(1, "FS", 0)])}
    rows, _ = reviews([Project("x", "IT", {1: 14, 2: 30}, [(5, tasks)])])
    assert rows[0]["roll"] == 3 and rows[0]["real"] == 11


def test_saved_results_support_the_claims():
    r = json.loads((Path(__file__).parents[1] / "reports/results.json").read_text(encoding="utf8"))
    assert (r["projects"], r["reviews"], r["early"]["reviews"]) == (116, 1255, 646)
    assert r["extra_found"][0] > 0.1
    assert r["held_out"]["found"] == pytest.approx(0.60, abs=0.01)
