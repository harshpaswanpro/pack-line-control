"""The daily desk: programme health, who to chase, open actions and payments."""

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .finish import outlook, warn
from .plan import Calendar, Task, forecast, links, order, waiting


@dataclass
class Programme:
    name: str
    product: str
    customer: str
    tasks: dict[int, Task]
    stage: dict[int, str]
    team: dict[int, str]


@dataclass
class Desk:
    cfg: dict
    cal: Calendar
    today: int
    programmes: dict[str, Programme]
    actions: list[dict]
    money: list[dict]

    def date(self, day: int) -> str:
        return str(self.cal.date(day))


def rows(path: Path, need: set[str]) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        out = list(csv.DictReader(f))
    missing = need - set(out[0] if out else {})
    if missing:
        raise ValueError(f"{path.name}: missing column {', '.join(sorted(missing))}")
    return out


def load(cfg: dict) -> Desk:
    folder = cfg["programmes"]
    cal = Calendar(str(cfg["calendar"]["week"]), cfg["calendar"].get("holidays") or [])
    today = cal.day(cfg["today"])
    head = {r["programme"]: r for r in rows(folder / "programmes.csv", {"programme", "product", "customer"})}
    out = {n: Programme(n, r["product"], r["customer"], {}, {}, {}) for n, r in head.items()}
    for line, r in enumerate(rows(folder / "plan.csv", {"programme", "task", "name", "start", "finish", "needs", "started", "done", "days_left", "part_done"}), 2):
        where = f"plan.csv line {line}"
        if r["programme"] not in out:
            raise ValueError(f"{where}: {r['programme']!r} is not in programmes.csv")
        p, i = out[r["programme"]], int(r["task"])
        if i in p.tasks:
            raise ValueError(f"{where}: task {i} appears twice in {p.name}")
        t = Task(i, r["name"], cal.day(r["start"]), cal.day(r["finish"]), links(r["needs"], str(cfg["calendar"]["week"]).count("1")))
        if t.finish < t.start:
            raise ValueError(f"{where}: finishes before it starts")
        for field in ("started", "done"):
            if r[field]:
                day = cal.day(r[field])
                if day > today:
                    raise ValueError(f"{where}: {field} date {r[field]} is after today")
                setattr(t, field, day)
        if t.done is not None and (t.started is None or t.done < t.started):
            raise ValueError(f"{where}: done before it started")
        t.left = int(r["days_left"]) if r["days_left"] else None
        t.part = float(r["part_done"] or 0)
        p.tasks[i], p.stage[i], p.team[i] = t, r["stage"], r["team"]
    for p in out.values():
        for t in p.tasks.values():
            lost = [n for n, _, _ in t.needs if n not in p.tasks]
            if lost:
                raise ValueError(f"{p.name}: task {t.id} needs task {lost[0]}, which is not in the plan")
        order(p.tasks)
    actions = rows(folder / "actions.csv", {"id", "programme", "action", "owner", "due", "closed", "task"})
    return Desk(cfg, cal, today, out, actions, rows(folder / "money.csv", {"programme", "document", "what", "amount_inr", "planned", "received", "task"}))


def health(d: Desk) -> list[dict]:
    """One line per programme, worst first."""
    out = []
    for p in d.programmes.values():
        o = outlook(p.tasks, d.today)
        colour, late = warn(o, d.cfg["warning"]["amber"], d.cfg["warning"]["red"])
        running = [t for t in p.tasks.values() if t.done is None]
        now = min(running, key=lambda t: (t.started is None, t.finish)) if running else None
        out.append(
            {
                "programme": p.name,
                "product": p.product,
                "customer": p.customer,
                "stage": p.stage[now.id] if now else "Finished",
                "done": o["done"],
                "should": o["should"],
                "planned": d.date(o["last"]),
                "expected": d.date(o["last"] + late),
                "days_late": late,
                "slip": late / o["length"],
                "colour": colour,
            }
        )
    return sorted(out, key=lambda x: -x["slip"])


def chase(d: Desk, k: int | None = None) -> list[dict]:
    """Tasks to follow up first: only those that can move now, biggest expected delay first."""
    out = []
    for p in d.programmes.values():
        ahead, behind = forecast(p.tasks, d.today), waiting(p.tasks)
        for t in p.tasks.values():
            start, end = ahead[t.id]
            blocked = t.started is None and any(k == "FS" and p.tasks[n].done is None for n, k, _ in t.needs)
            if t.done is not None or blocked or start > d.today + 6:
                continue
            why = f"{max(t.start - d.today, 0)} days to start" if t.started is None and t.start > d.today else "should have started" if t.started is None else f"{t.part:.0%} done"
            out.append(
                {
                    "programme": p.name,
                    "task": t.id,
                    "name": t.name,
                    "team": p.team[t.id],
                    "planned": d.date(t.finish),
                    "expected": d.date(end),
                    "days_late": end - t.finish,
                    "waiting": behind[t.id],
                    "state": why,
                }
            )
    out.sort(key=lambda x: (-x["days_late"], -x["waiting"], x["planned"]))
    return out[: k or d.cfg["follow_up"]["a_week"]]


def actions(d: Desk) -> list[dict]:
    """The action log with overdue days. Old or customer-facing items go to the programme manager."""
    out = []
    for a in d.actions:
        if a["programme"] not in d.programmes:
            raise ValueError(f"actions.csv: {a['id']} names an unknown programme {a['programme']!r}")
        over = 0 if a["closed"] else max(d.today - d.cal.day(a["due"]), 0)
        customer = a.get("customer_waiting", "").lower() == "yes"
        state = "Closed" if a["closed"] else "Escalate" if over >= d.cfg["follow_up"]["escalate_after"] or (over and customer) else "Overdue" if over else "Open"
        out.append({**a, "overdue": over, "customer": customer, "state": state})
    rank = {"Escalate": 0, "Overdue": 1, "Open": 2, "Closed": 3}
    return sorted(out, key=lambda a: (rank[a["state"]], -a["overdue"], a["due"]))


def money(d: Desk) -> list[dict]:
    """Quotations, orders and payments. A payment tied to a task moves when the task moves."""
    out = []
    ahead = {n: forecast(p.tasks, d.today) for n, p in d.programmes.items()}
    for m in d.money:
        p = d.programmes[m["programme"]]
        if m["task"]:
            t = int(m["task"])
            planned, expected = p.tasks[t].finish, ahead[p.name][t][1]
        else:
            planned = d.cal.day(m["planned"])
            expected = max(planned, d.today)
        got = d.cal.day(m["received"]) if m["received"] else None
        out.append(
            {
                "programme": p.name,
                "document": m["document"],
                "what": m["what"],
                "amount": int(m["amount_inr"]),
                "planned": d.date(planned),
                "expected": d.date(expected if got is None else got),
                "days_late": max((expected if got is None else got) - planned, 0),
                "received": got is not None,
            }
        )
    return out


def what_if(d: Desk, name: str, task: int, extra: int) -> list[tuple[Task, int]]:
    """Which tasks move, and by how many days, if one task needs extra days."""
    if name not in d.programmes:
        raise ValueError(f"no programme called {name!r}, choose from {', '.join(d.programmes)}")
    tasks = d.programmes[name].tasks
    if task not in tasks or tasks[task].done is not None:
        raise ValueError(f"task {task} is not open in {name}")
    before = forecast(tasks, d.today)
    t = tasks[task]
    old = (t.finish, t.left)
    try:
        if t.started is None:
            t.finish += extra
        else:
            t.left = before[task][1] - d.today + extra
        after = forecast(tasks, d.today)
    finally:
        t.finish, t.left = old
    return [(tasks[i], after[i][1] - before[i][1]) for i in sorted(tasks) if after[i][1] != before[i][1]]


def say(date: str) -> str:
    """2027-01-15 becomes 15 Jan 2027."""
    return np.datetime64(date).astype(object).strftime("%d %b %Y").lstrip("0")
