"""The Excel tracker, the weekly status report and the minutes."""

from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.formatting.rule import DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .desk import Desk, actions, chase, health, money, say
from .plan import forecast


def fill(colour: str) -> PatternFill:
    return PatternFill("solid", fgColor=colour, bgColor=colour)


HEAD, INPUT, RED, AMBER, GREEN = fill("20304A"), fill("FFF6D6"), fill("F6B8AC"), fill("FFE09A"), fill("BFE5C8")
DATE = "dd mmm yyyy"


def as_date(text: str):
    return np.datetime64(text).astype(object) if text else None


def sheet(book: Workbook, name: str, note: str, head: list[tuple[str, int]]):
    ws = book.create_sheet(name)
    ws["A1"], ws["A2"] = name, note
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(head))
    ws.row_dimensions[2].height = 34
    for c, (text, width) in enumerate(head, 1):
        cell = ws.cell(4, c, text)
        cell.font, cell.fill, cell.alignment = Font(bold=True, color="FFFFFF"), HEAD, Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(c)].width = width
    ws.freeze_panes = "A5"
    ws.sheet_view.showGridLines = False
    return ws


def tracker(d: Desk, result: dict, out: Path) -> None:
    book = Workbook()
    book.remove(book.active)
    amber, red = d.cfg["warning"]["amber"], d.cfg["warning"]["red"]
    codes = str(d.cfg["calendar"]["week"]).translate(str.maketrans("01", "10"))  # Excel marks days off with 1

    ws = sheet(
        book,
        "Programmes",
        "One line per programme. Change the yellow cells and every sheet follows: today's date and the two warning limits.",
        [
            ("Programme", 13),
            ("Product", 27),
            ("Customer", 13),
            ("Stage", 12),
            ("Done", 9),
            ("Should be done", 11),
            ("Planned finish", 14),
            ("Expected finish", 14),
            ("Working days late", 11),
            ("Slip", 9),
            ("Status", 11),
        ],
    )
    for i, x in enumerate(health(d), 5):
        ws.append([x["programme"], x["product"], x["customer"], x["stage"], x["done"], x["should"], as_date(x["planned"]), as_date(x["expected"]), x["days_late"], x["slip"], None])
        ws[f"K{i}"] = f'=IF(J{i}>$N$7,"Red",IF(J{i}>$N$6,"Amber","Green"))'
        for c in "EFJ":
            ws[f"{c}{i}"].number_format = "0%" if c != "J" else "0.0%"
    last = ws.max_row
    ws["M4"], ws["N4"] = "Setting", "Value"
    for i, (k, v) in enumerate((("Today", as_date(str(d.cfg["today"]))), ("Amber above", amber), ("Red above", red)), 5):
        ws[f"M{i}"], ws[f"N{i}"] = k, v
        ws[f"N{i}"].fill = INPUT
    for c in "MN":
        ws[f"{c}4"].font, ws[f"{c}4"].fill = Font(bold=True, color="FFFFFF"), HEAD
        ws.column_dimensions[c].width = 14
    ws["N5"].number_format, ws["N6"].number_format, ws["N7"].number_format = DATE, "0%", "0%"
    for word, colour in (("Red", RED), ("Amber", AMBER), ("Green", GREEN)):
        ws.conditional_formatting.add(f"K5:K{last}", FormulaRule(formula=[f'$K5="{word}"'], fill=colour))
    ws.conditional_formatting.add(f"E5:F{last}", DataBarRule("num", 0, "num", 1, color="8FB4E3"))

    ws = sheet(
        book,
        "Chase this week",
        "Tasks that can move now, biggest expected delay first. On real projects this order found more late tasks than sorting by due date.",
        [
            ("Programme", 13),
            ("Task", 7),
            ("What", 38),
            ("Team", 15),
            ("Now", 20),
            ("Planned", 13),
            ("Expected", 13),
            ("Days late", 9),
            ("Tasks waiting behind it", 13),
            ("Answer from the team", 40),
        ],
    )
    for i, x in enumerate(chase(d), 5):
        ws.append([x["programme"], x["task"], x["name"], x["team"], x["state"], as_date(x["planned"]), as_date(x["expected"]), x["days_late"], x["waiting"], None])
        ws[f"J{i}"].fill = INPUT

    ws = sheet(
        book,
        "Actions",
        "Type a closing date in the yellow column and the state updates. Overdue days count working days only.",
        [
            ("No.", 7),
            ("Programme", 13),
            ("Raised", 13),
            ("Meeting", 16),
            ("Action", 58),
            ("Owner", 15),
            ("Due", 13),
            ("Closed", 13),
            ("Customer waiting", 11),
            ("Working days overdue", 11),
            ("State", 12),
        ],
    )
    limit = d.cfg["follow_up"]["escalate_after"]
    for i, a in enumerate(actions(d), 5):
        ws.append([a["id"], a["programme"], as_date(a["raised"]), a["meeting"], a["action"], a["owner"], as_date(a["due"]), as_date(a["closed"]), "Yes" if a["customer"] else "No"])
        ws[f"J{i}"] = f'=IF(OR(H{i}<>"",G{i}>=Programmes!$N$5),0,NETWORKDAYS.INTL(G{i},Programmes!$N$5,"{codes}",Holidays!$A$5:$A$20)-1)'.replace(
            "NETWORKDAYS.INTL", "_xlfn.NETWORKDAYS.INTL"
        )
        ws[f"K{i}"] = f'=IF(H{i}<>"","Closed",IF(OR(J{i}>={limit},AND(J{i}>0,I{i}="Yes")),"Escalate",IF(J{i}>0,"Overdue","Open")))'
        ws[f"H{i}"].fill = INPUT
    for word, colour in (("Escalate", RED), ("Overdue", AMBER), ("Closed", GREEN)):
        ws.conditional_formatting.add(f"K5:K{ws.max_row}", FormulaRule(formula=[f'$K5="{word}"'], fill=colour))

    ws = sheet(
        book,
        "Payments",
        "Quotations, customer orders and payments. A payment tied to a task moves when the task moves.",
        [("Programme", 13), ("Document", 12), ("What for", 42), ("Amount (Rs)", 14), ("Planned", 13), ("Expected or received", 14), ("Days late", 9), ("Received", 11)],
    )
    for x in money(d):
        ws.append([x["programme"], x["document"], x["what"], x["amount"], as_date(x["planned"]), as_date(x["expected"]), x["days_late"], "Yes" if x["received"] else "No"])
        ws.cell(ws.max_row, 4).number_format = "[>=10000000]##\\,##\\,##\\,##0;[>=100000]##\\,##\\,##0;##,##0"
    end = ws.max_row
    ws.append([])
    ws.append(["Payments still to come", None, None, f'=SUMIFS(D5:D{end},B5:B{end},"Payment",H5:H{end},"No")'])
    ws.append(["Of which expected late", None, None, f'=SUMIFS(D5:D{end},B5:B{end},"Payment",H5:H{end},"No",G5:G{end},">0")'])
    for r in (end + 2, end + 3):
        ws.cell(r, 1).font = ws.cell(r, 4).font = Font(bold=True)
        ws.cell(r, 4).number_format = "[>=10000000]##\\,##\\,##\\,##0;[>=100000]##\\,##\\,##0;##,##0"

    ws = sheet(
        book,
        "Plan",
        "Every task with its planned and expected dates. Expected dates come from rolling the plan forward from today.",
        [
            ("Programme", 13),
            ("Task", 7),
            ("What", 38),
            ("Stage", 12),
            ("Team", 15),
            ("Needs", 18),
            ("Planned start", 13),
            ("Planned finish", 13),
            ("Expected start", 13),
            ("Expected finish", 13),
            ("Days late", 9),
            ("State", 12),
        ],
    )
    for p in d.programmes.values():
        ahead = forecast(p.tasks, d.today)
        for t in p.tasks.values():
            a, b = ahead[t.id]
            needs = ", ".join(f"{n}{k if k != 'FS' else ''}{f'{lag:+d}' if lag else ''}" for n, k, lag in t.needs)
            ws.append(
                [
                    p.name,
                    t.id,
                    t.name,
                    p.stage[t.id],
                    p.team[t.id],
                    needs,
                    *(as_date(d.date(v)) for v in (t.start, t.finish, a, b)),
                    b - t.finish,
                    "Done" if t.done is not None else "Running" if t.started is not None else "Not started",
                ]
            )
    ws.auto_filter.ref = f"A4:L{ws.max_row}"
    ws.conditional_formatting.add(f"K5:K{ws.max_row}", FormulaRule(formula=["$K5>0"], fill=AMBER))

    e = result["early"]
    ws = sheet(
        book,
        "Which limit works",
        f"{e['reviews']} reviews in the first half of {e['projects']} real projects. Warn when the rolled plan is later than the limit. A project counts as late when it ended more than {result['late_by']:.0%} over plan.",
        [("Warn above", 13), ("Late projects that got a warning", 20), ("Fine projects that got a warning", 20), ("Warnings that were right", 18)],
    )
    for k, v in result["limits"].items():
        ws.append([float(k), v["found"], v["false_alarm"], v["right"]])
        for c in range(1, 5):
            ws.cell(ws.max_row, c).number_format = "0%"
        if float(k) == result["limit"]:
            for c in range(1, 5):
                ws.cell(ws.max_row, c).fill = GREEN

    ws = sheet(book, "Holidays", "Days off that the overdue count leaves out.", [("Date", 16)])
    for h in d.cfg["calendar"].get("holidays") or []:
        ws.append([as_date(str(h))])
    for ws in book:
        for row in ws.iter_rows(min_row=5):
            for c in row:
                if hasattr(c.value, "year"):
                    c.number_format = DATE
    book.save(out)


def rupees(n: int) -> str:
    return f"Rs {n / 100000:g} lakh"


def late_text(n: int) -> str:
    return f"{n} day{'' if n == 1 else 's'} late"


def overdue(n: int) -> str:
    return f", {n} working day{'' if n == 1 else 's'}" if n else ""


def weekly(d: Desk) -> str:
    """A one-page status report for managers and customers."""
    h, acts, pay = health(d), [a for a in actions(d) if a["state"] != "Closed"], money(d)
    late = [x for x in h if x["colour"] != "green"]
    out = [f"# Weekly programme status, {say(str(d.cfg['today']))}", ""]
    out += [
        f"**{len(late)} of {len(h)} programmes need attention.** "
        + (f"{late[0]['programme']} is worst: expected {say(late[0]['expected'])}, {late[0]['days_late']} working days late." if late else "All are on plan."),
        "",
    ]
    out += ["| Programme | Stage | Done | Planned finish | Expected finish | Status |", "|---|---|---|---|---|---|"]
    out += [
        f"| {x['programme']}, {x['product'].lower()} | {x['stage']} | {x['done']:.0%} | {say(x['planned'])} | {say(x['expected'])} | {x['colour'].capitalize()}{', ' + late_text(x['days_late']) if x['days_late'] > 0 else ''} |"
        for x in h
    ]
    out += ["", "## Chase first", ""]
    out += [
        f"- **{x['programme']}: {x['name']}** ({x['team']}). {x['state'][0].upper() + x['state'][1:]}, expected {say(x['expected'])}, {late_text(x['days_late'])}, {x['waiting']} tasks waiting."
        for x in chase(d)
        if x["days_late"] > 0
    ]
    out += ["", "## For the programme manager", ""]
    up = [a for a in acts if a["state"] == "Escalate"]
    out += [f"- **{a['programme']}:** {a['action']} ({a['owner']}, {a['overdue']} working days overdue{', customer waiting' if a['customer'] else ''})" for a in up] or [
        "- Nothing to escalate."
    ]
    slow = [x for x in pay if x["document"] == "Payment" and not x["received"] and x["days_late"]]
    out += ["", "## Payments at risk", ""]
    out += [f"- **{x['programme']}:** {rupees(x['amount'])}, {x['what']}. Planned {say(x['planned'])}, now {say(x['expected'])}." for x in slow] or ["- None."]
    return "\n".join(out) + "\n"


def minutes(d: Desk, name: str) -> str:
    """Minutes for one programme: decisions left blank, every open action with an owner and a date."""
    if name not in d.programmes:
        raise ValueError(f"no programme called {name!r}, choose from {', '.join(d.programmes)}")
    h = next(x for x in health(d) if x["programme"] == name)
    out = [
        f"# {name}: minutes of meeting, {say(str(d.cfg['today']))}",
        "",
        f"**Customer:** {h['customer']}  ",
        f"**Status:** {h['colour']}, expected finish {say(h['expected'])} against {say(h['planned'])}",
        "",
        "**Present:** _fill in_",
        "",
        "**Decisions:** _fill in_",
        "",
    ]
    out += ["| No. | Action | Owner | Due | State |", "|---|---|---|---|---|"]
    out += [f"| {a['id']} | {a['action']} | {a['owner']} | {say(a['due'])} | {a['state']}{overdue(a['overdue'])} |" for a in actions(d) if a["programme"] == name]
    out += ["", "**Next steps on the plan**", ""]
    out += [f"- {x['name']} ({x['team']}), expected {say(x['expected'])}" for x in chase(d, 99) if x["programme"] == name]
    return "\n".join(out) + "\n"
