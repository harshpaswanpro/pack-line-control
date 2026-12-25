import pytest

from packline.finish import outlook, warn
from packline.plan import Calendar, Task, forecast, links, order, waiting


def chain():
    return {1: Task(1, "a", 0, 9), 2: Task(2, "b", 10, 14, [(1, "FS", 0)]), 3: Task(3, "c", 10, 11, [(1, "FS", 0)]), 4: Task(4, "d", 15, 19, [(2, "FS", 0), (3, "FS", 0)])}


@pytest.mark.parametrize(
    "text, want",
    [("", []), ("5", [(5, "FS", 0)]), ("3FS+2d; 8ss-1w", [(3, "FS", 2), (8, "SS", -5)]), ("1FS+1w 1d", [(1, "FS", 6)]), ("2FF+8h", [(2, "FF", 1)])],
)
def test_links(text, want):
    assert links(text) == want


def test_a_link_nobody_can_read_is_an_error():
    with pytest.raises(ValueError, match="cannot read the link"):
        links("after task 3")


def test_calendar_skips_sundays_and_holidays():
    cal = Calendar("1111110", ["2027-01-26"])
    assert cal.day("2027-01-27") - cal.day("2027-01-23") == 2
    assert str(cal.date(cal.day("2027-01-24"))) == "2027-01-25"


def test_a_loop_is_an_error():
    t = chain()
    t[1].needs = [(4, "FS", 0)]
    with pytest.raises(ValueError, match="wait for each other"):
        order(t)


def test_on_plan_nothing_moves():
    t = chain()
    t[1].started, t[1].left = 0, 5
    assert forecast(t, 4) == {1: (0, 9), 2: (10, 14), 3: (10, 11), 4: (15, 19)}


def test_a_late_task_pushes_what_waits_for_it():
    t = chain()
    t[1].started, t[1].left = 0, 8
    assert forecast(t, 4)[4] == (18, 22)


def test_slack_soaks_up_a_small_delay():
    t = chain()
    t[1].started, t[1].done = 0, 9
    t[2].started, t[2].left, t[3].started, t[3].left = 10, 4, 10, 3
    ahead = forecast(t, 10)
    assert ahead[3][1] == 13 and ahead[4] == (15, 19)


@pytest.mark.parametrize("kind, lag, want", [("SS", 2, (7, 11)), ("FF", 1, (6, 11)), ("SF", 9, (6, 14)), ("FS", 0, (11, 15))])
def test_every_kind_of_link(kind, lag, want):
    t = {1: Task(1, "a", 0, 9, started=5, left=5), 2: Task(2, "b", 5, 9, [(1, kind, lag)])}
    assert forecast(t, 5)[2] == want


def test_waiting_counts_down_the_whole_line():
    assert waiting(chain()) == {1: 3, 2: 1, 3: 1, 4: 0}


@pytest.mark.parametrize("left, colour", [(5, "green"), (6, "red")])
def test_warning_colour(left, colour):
    t = chain()
    t[1].started, t[1].left, t[1].part = 0, left, 0.5
    o = outlook(t, 4)
    assert o["length"] == 20
    assert warn(o, 0.02, 0.049) == (colour, left - 5)


def test_finished_plan_is_done_and_on_time():
    t = chain()
    for x in t.values():
        x.started, x.done, x.part = x.start, x.finish, 1
    o = outlook(t, 25)
    assert o["done"] == 1 and o["roll"] == 0
