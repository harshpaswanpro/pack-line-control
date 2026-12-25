"""Build the pack hall: one self-contained page with its data inside."""

import json
from pathlib import Path

from .desk import Desk, actions, health, say
from .plan import forecast


def page_data(d: Desk, result: dict) -> dict:
    colour = {h["programme"]: h for h in health(d)}
    packs, low, high = [], d.today, d.today
    for p in d.programmes.values():
        ahead = forecast(p.tasks, d.today)
        low, high = min(low, *(t.start for t in p.tasks.values())), max(high, *(b for _, b in ahead.values()))
        packs.append(
            {
                "name": p.name,
                "product": p.product,
                "customer": p.customer,
                "expected": colour[p.name]["days_late"],
                "tasks": [[t.id, t.name, p.stage[t.id], p.team[t.id], t.start, t.finish, [list(n) for n in t.needs], t.started, t.done, t.left, t.part] for t in p.tasks.values()],
            }
        )
    high += 90
    return {
        "today": d.today,
        "low": low,
        "days": [d.date(x) for x in range(low, high + 1)],
        "amber": d.cfg["warning"]["amber"],
        "red": d.cfg["warning"]["red"],
        "packs": packs,
        "actions": [[a["programme"], a["action"], a["owner"], say(a["due"]), a["state"], a["overdue"], int(a["customer"])] for a in actions(d) if a["state"] != "Closed"],
        "quiz": result["quiz"],
        "limits": {k: [v["found"], v["false_alarm"], v["right"]] for k, v in result["limits"].items() if 0.01 <= float(k) <= 0.1},
        "slips": [s for s in result["slips"]],
        "held": result["held_out"],
        "extra": result["extra_found"],
        "early": result["early"],
        "projects": result["projects"],
        "reviews": result["reviews"],
        "ended_late": result["ended_late"],
        "follow": result["follow_ups"],
    }


def build(data: dict, out: Path) -> None:
    page = Path(__file__).with_name("site.html").read_text(encoding="utf8")
    text = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    out.write_text(page.replace("/*DATA*/null", text), encoding="utf8", newline="\n")
