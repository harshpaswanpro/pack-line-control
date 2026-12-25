"""Commands: status, chase, actions, what-if, minutes, report, study."""

import argparse
import json
import logging
import sys
from pathlib import Path

import yaml

from . import charts, desk, dslib, reports, site
from .study import study

log = logging.getLogger("packline")


def settings(path: Path) -> dict:
    cfg = yaml.safe_load(path.read_text(encoding="utf8"))
    cfg["programmes"] = path.parent / cfg["programmes"]
    if not 0 <= cfg["warning"]["amber"] <= cfg["warning"]["red"]:
        raise ValueError("config.yml: the amber limit must not be above the red limit")
    return cfg


def save(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pack", description="Programme desk for products going from design to pilot build")
    p.add_argument("--config", type=Path, default=Path("config.yml"))
    p.add_argument("--today", help="write reports for this day, YYYY-MM-DD")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="every programme, worst first")
    c = sub.add_parser("chase", help="tasks to follow up first")
    c.add_argument("--top", type=int)
    sub.add_parser("actions", help="the action log, items to escalate first")
    w = sub.add_parser("what-if", help="what moves if one task needs more days")
    w.add_argument("programme")
    w.add_argument("task", type=int)
    w.add_argument("days", type=int)
    m = sub.add_parser("minutes", help="minutes of meeting for one programme")
    m.add_argument("programme")
    sub.add_parser("report", help="Excel tracker, weekly status, chart and page")
    s = sub.add_parser("study", help="repeat the study on the DSLIB files")
    s.add_argument("folder", type=Path)
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        cfg = settings(a.config)
        cfg["today"] = a.today or cfg["today"]
        root = a.config.resolve().parent
        if a.command == "study":
            out = study(dslib.load(a.folder), cfg)
            save(root / "reports/results.json", json.dumps(out, indent=1) + "\n")
            log.info("a %.0f%% limit found %.0f%% of late projects", cfg["warning"]["amber"] * 100, out["limits"][str(cfg["warning"]["amber"])]["found"] * 100)
            return 0
        d = desk.load(cfg)
        if a.command == "status":
            for x in desk.health(d):
                print(
                    f"{x['colour']:6s}{x['programme']:8s}{x['stage']:11s}{x['done']:>4.0%} done, expected {desk.say(x['expected'])}, {x['days_late']:+d} working days ({x['slip']:.1%})"
                )
        elif a.command == "chase":
            for x in desk.chase(d, a.top):
                print(f"{x['days_late']:>+4d} days  {x['programme']:8s}{x['name']} ({x['team']}), {x['state']}, {x['waiting']} waiting")
        elif a.command == "actions":
            for x in desk.actions(d):
                print(f"{x['state']:9s}{x['overdue']:>3d}  {x['programme']:8s}{x['action']} ({x['owner']})")
        elif a.command == "what-if":
            for t, moved in desk.what_if(d, a.programme, a.task, a.days):
                print(f"{moved:>+4d} days  {t.id:>2d} {t.name}")
        elif a.command == "minutes":
            print(reports.minutes(d, a.programme), end="")
        else:
            result = json.loads((root / "reports/results.json").read_text(encoding="utf8"))
            reports.tracker(d, result, root / "reports/programme_tracker.xlsx")
            save(root / "reports/weekly_status.md", reports.weekly(d))
            save(root / "reports/minutes_example.md", reports.minutes(d, desk.health(d)[0]["programme"]))
            charts.limits(result, root / "assets/limits.png")
            site.build(site.page_data(d, result), root / "docs/index.html")
            log.info("tracker, weekly status, minutes, chart and page written")
    except (FileNotFoundError, ValueError, KeyError) as err:
        log.error("%s", err)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
