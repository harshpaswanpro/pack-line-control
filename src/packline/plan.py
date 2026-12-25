"""Roll a plan forward from today: a late task pushes every task that waits for it."""

import re
from dataclasses import dataclass, field

import numpy as np

EPOCH = np.datetime64("2000-01-03")
LINK = re.compile(r"^\s*(\d+)\s*(FS|SS|FF|SF)?\s*(?:([+-])\s*((?:\d+(?:\.\d+)?\s*[wdh]?\s*)+))?$", re.I)


class Calendar:
    """Turns dates into working-day numbers, so all plan arithmetic is on whole numbers."""

    def __init__(self, week: str = "1111100", holidays=()):
        self.cal = np.busdaycalendar(week, [np.datetime64(h, "D") for h in holidays])

    def day(self, date) -> int:
        """Number of working days before this date. A weekend date counts as the next working day."""
        return int(np.busday_count(EPOCH, np.datetime64(date, "D"), busdaycal=self.cal))

    def date(self, day: int) -> np.datetime64:
        return np.busday_offset(EPOCH, day, roll="forward", busdaycal=self.cal)


@dataclass
class Task:
    id: int
    name: str
    start: int  # planned, as working-day numbers
    finish: int
    needs: list[tuple[int, str, int]] = field(default_factory=list)
    started: int | None = None
    done: int | None = None
    left: int | None = None  # working days still needed, as reported
    part: float = 0.0  # share finished, 0 to 1

    @property
    def days(self) -> int:
        return max(self.finish - self.start + 1, 1)


def links(text, week: int = 5, hours: int = 8) -> list[tuple[int, str, int]]:
    """'3FS+2d; 5; 8SS+1w' becomes [(3, 'FS', 2), (5, 'FS', 0), (8, 'SS', 5)]. A bare number means days."""
    size = {"w": week, "d": 1, "h": 1 / hours, "": 1}
    out = []
    for part in re.split(r"[;,]", str(text or "")):
        if not part.strip():
            continue
        m = LINK.match(part)
        if not m:
            raise ValueError(f"cannot read the link {part.strip()!r}, use for example 12FS+3")
        lag = round(sum(float(n) * size[u.lower()] for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*([wdh]?)", m[4] or "", re.I)))
        out.append((int(m[1]), (m[2] or "FS").upper(), -lag if m[3] == "-" else lag))
    return out


def order(tasks: dict[int, Task]) -> list[int]:
    """Every task after the ones it needs. A loop in the plan is an error, not a guess."""
    out, state = [], {}
    for root in tasks:
        stack = [(root, iter([n for n, _, _ in tasks[root].needs if n in tasks]))] if root not in state else []
        state.setdefault(root, 1)
        while stack:
            i, rest = stack[-1]
            n = next(rest, None)
            if n is None:
                state[i] = 2
                out.append(i)
                stack.pop()
            elif state.get(n) == 1:
                raise ValueError(f"tasks {n} and {i} wait for each other")
            elif n not in state:
                state[n] = 1
                stack.append((n, iter([m for m, _, _ in tasks[n].needs if m in tasks])))
    return out


def forecast(tasks: dict[int, Task], today: int) -> dict[int, tuple[int, int]]:
    """Expected start and finish of every task, given what is known today."""
    out = {}
    for i in order(tasks):
        t = tasks[i]
        if t.done is not None:
            out[i] = (t.started if t.started is not None else t.start, t.done)
            continue
        if t.started is not None:
            left = t.left if t.left is not None else max(t.days - (today - t.started + 1), 1)
            out[i] = (t.started, today + max(left, 1))
            continue
        begin, end = max(t.start, today + 1), 0
        for n, kind, lag in t.needs:
            if n not in out:
                continue
            a, b = out[n]
            if kind == "FS":
                begin = max(begin, b + 1 + lag)
            elif kind == "SS":
                begin = max(begin, a + lag)
            elif kind == "FF":
                end = max(end, b + lag)
            else:
                end = max(end, a + lag)
        out[i] = (begin, max(begin + t.days - 1, end))
    return out


def waiting(tasks: dict[int, Task]) -> dict[int, int]:
    """How many open tasks sit behind each one, directly or further down the line."""
    after = {i: set() for i in tasks}
    for i in reversed(order(tasks)):
        for n, _, _ in tasks[i].needs:
            if n in after:
                after[n] |= after[i] | ({i} if tasks[i].done is None else set())
    return {i: len(s) for i, s in after.items()}
