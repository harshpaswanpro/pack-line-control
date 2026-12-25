"""Read the DSLIB workbooks: 235 real projects with their plans and dated reviews.

The files are not in this repository. See data/README.md for where to get them.
"""

import logging
import math
import re
import warnings
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

from .plan import Calendar, Task, links, order

log = logging.getLogger("packline")


@dataclass
class Project:
    code: str
    sector: str
    end: dict[int, int]  # real finish of every task
    reviews: list[tuple[int, dict[int, Task]]]  # status day and what was known then


class Skip(Exception):
    """The project cannot be used, with the reason."""


def hours(value, a_day: float) -> float:
    return sum(float(n) * {"d": a_day, "h": 1, "m": 1 / 60}[u] for n, u in re.findall(r"([\d.]+)\s*([dhm])", str(value or "")))


def read(path: Path, sector: str) -> Project:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        book = load_workbook(path, read_only=True, data_only=True)
    names = [n for n in book.sheetnames if n.startswith(("TP", "Project Control - TP"))]
    if len(names) < 3:
        raise Skip("fewer than 3 reviews")
    agenda = [r for r in book["Agenda"].iter_rows(min_row=2, values_only=True) if r]
    a_day = sum(1 for r in agenda if ":" in str(r[0]) and r[1] == "Yes") or 8
    week = [r[4] == "Yes" for r in agenda if len(r) > 4 and r[3]]
    cal = Calendar("".join("01"[w] for w in week) or "1111100", [r[6] for r in agenda if len(r) > 6 and isinstance(r[6], datetime)])

    def days(value) -> int:
        return max(math.ceil(hours(value, a_day) / a_day - 1e-6), 1)

    base = {r[0]: r for r in book["Baseline Schedule"].iter_rows(min_row=3, values_only=True) if r and len(r) > 6 and r[0] is not None}
    sheets = []
    for n in names:
        rows = [r for r in book[n].iter_rows(values_only=True)]
        head = next(i for i, r in enumerate(rows) if r and r[0] == "ID")
        sheets.append((rows[0][2], {r[0]: r for r in rows[head + 1 :] if r and len(r) > 21 and r[0] is not None}))
    final = sheets[-1][1]
    if 0 not in final or (final[0][20] or 0) < 0.999:
        raise Skip("not finished at the last review")
    work = [i for i, r in final.items() if i and r[21] is not None and i in base]
    end = {i: cal.day(final[i][11]) + days(final[i][12]) - 1 for i in work if isinstance(final[i][11], datetime)}
    if len(end) < 0.9 * len(work) or not work:
        raise Skip("real dates missing")
    try:
        needs = {i: [x for x in links(base[i][3], sum(week) or 5, a_day) if x[0] in final and x[0] in base and final[x[0]][21] is not None] for i in work}
    except ValueError as err:
        raise Skip(str(err)) from err
    reviews = []
    for date, rows in sheets[:-1]:
        if not isinstance(date, datetime):
            continue
        tasks = {}
        for i in work:
            if i not in rows:
                continue
            start = cal.day(base[i][5])
            t = Task(i, str(base[i][1]), start, max(cal.day(base[i][6]), start), needs[i])
            r = rows[i]
            if isinstance(r[11], datetime) and r[11] <= date:  # later dates are guesses, not facts
                t.started = cal.day(r[11])
                if r[21] == "Finished":
                    t.done = t.started + days(r[12]) - 1
                else:
                    t.left, t.part = days(r[15]) if r[15] else None, float(r[20] or 0)
            tasks[i] = t
        try:
            order(tasks)
        except ValueError as err:
            raise Skip(str(err)) from err
        reviews.append((cal.day(date), tasks))
    return Project(path.stem.split()[0], sector, end, reviews)


def attempt(job: tuple[Path, str]) -> Project | str:
    try:
        return read(*job)
    except Skip as why:
        return str(why)


def load(folder: Path) -> Iterator[Project]:
    """Projects whose tracking the researchers graded green or yellow, read from their own workbooks."""
    root = next((p.parent for p in folder.rglob("DSLIB_Analysis_Sheet.xlsx")), None)
    if root is None:
        raise FileNotFoundError(f"DSLIB_Analysis_Sheet.xlsx is not under {folder}")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sheet = load_workbook(root / "DSLIB_Analysis_Sheet.xlsx", read_only=True, data_only=True)["DSLIB"]
    info = {r[0]: r for r in sheet.iter_rows(values_only=True) if r and str(r[0]).startswith("C20")}
    jobs = [(f, str(info[c][3])) for f in sorted((root / "Excel").glob("C*.xlsx")) if (c := f.stem.split()[0]) in info and info[c][9] in ("G", "Y")]
    reasons: dict[str, int] = {}
    with ProcessPoolExecutor(5) as pool:
        for x in pool.map(attempt, jobs, chunksize=4):
            if isinstance(x, str):
                x = "a plan link could not be read" if "link" in x else "tasks wait for each other" if "wait" in x else x
                reasons[x] = reasons.get(x, 0) + 1
            else:
                yield x
    log.info("%d projects with trusted tracking; left out: %s", len(jobs), reasons or "none")
