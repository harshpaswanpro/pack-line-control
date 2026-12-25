"""Go back to every review of real, finished projects and check which warning would have been right."""

from collections import Counter
from collections.abc import Iterable

import numpy as np

from .dslib import Project
from .finish import METHODS, outlook
from .plan import forecast, waiting

RULES = {
    "roll": "Biggest expected delay",
    "due": "Due soonest",
    "waiting": "Most tasks waiting",
    "random": "Any open task",
}


def reviews(projects: Iterable[Project]) -> tuple[list[dict], list[dict]]:
    """One row per review: what each method said, and what happened. A second list for the follow-up rules."""
    rows, picks = [], []
    for p in projects:
        for today, tasks in p.reviews:
            o = outlook(tasks, today)
            if not 0.02 < o["done"] < 0.98 or today < min(t.start for t in tasks.values()):
                continue
            rows.append({"code": p.code, "sector": p.sector, "real": max(p.end.values()) - o["last"], **o})
            ahead, behind = forecast(tasks, today), waiting(tasks)
            open_ = [t for t in tasks.values() if t.done is None and t.finish > today and t.id in p.end]
            if len(open_) >= 8:
                picks.append(
                    {
                        "code": p.code,
                        "tasks": [{"due": t.finish, "roll": -(ahead[t.id][1] - t.finish), "waiting": -behind[t.id], "late": p.end[t.id] - t.finish > 5} for t in open_],
                    }
                )
    return rows, picks


def weights(codes: list[str]) -> np.ndarray:
    """Every project counts once, however many reviews it had."""
    n = Counter(codes)
    return np.array([1 / n[c] for c in codes])


def spread(rows: list[dict], f, seed: int, rounds: int = 1000) -> list[float]:
    """Middle 95% of f when whole projects are drawn again at random."""
    rng = np.random.default_rng(seed)
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["code"], []).append(r)
    groups = list(by.values())
    out = []
    for _ in range(rounds):
        take = []
        for n, g in enumerate(rng.integers(0, len(groups), len(groups))):
            take += [{**r, "code": n} for r in groups[g]]
        out.append(f(take))
    return [round(float(v), 3) for v in np.quantile(out, [0.025, 0.975])]


def alarm(rows: list[dict], method: str, limit: float, late_by: float) -> dict:
    """Warn when the method expects a delay above the limit. How many late projects get a warning, and how often is it right?"""
    w = weights([r["code"] for r in rows])
    said = np.array([r[method] / r["length"] > limit for r in rows])
    late = np.array([r["real"] / r["length"] > late_by for r in rows])
    return {
        "found": round(float((w * said * late).sum() / max((w * late).sum(), 1e-9)), 3),
        "false_alarm": round(float((w * said * ~late).sum() / max((w * ~late).sum(), 1e-9)), 3),
        "right": round(float((w * said * late).sum() / max((w * said).sum(), 1e-9)), 3),
    }


def ranking(rows: list[dict], method: str, late_by: float) -> float:
    """Chance that a late project gets a bigger number than one that was fine. 0.5 is guessing."""
    w = weights([r["code"] for r in rows])
    x = np.array([r[method] / r["length"] for r in rows])
    late = np.array([r["real"] / r["length"] > late_by for r in rows])
    pairs = w[late][:, None] * w[~late]
    wins = (x[late][:, None] > x[~late]) + 0.5 * (x[late][:, None] == x[~late])
    return round(float((wins * pairs).sum() / pairs.sum()), 3)


def held_out(rows: list[dict], limits: list[float], usual: float, late_by: float, seed: int, rounds: int = 200) -> dict:
    """Choose the limit on half of the projects, then judge it on the other half."""
    rng = np.random.default_rng(seed)
    codes = sorted({r["code"] for r in rows})
    chosen, new, old = Counter(), [], []
    for _ in range(rounds):
        half = set(rng.permutation(codes)[: len(codes) // 2])
        learn, check = [r for r in rows if r["code"] in half], [r for r in rows if r["code"] not in half]

        def worth(limit: float, part: list[dict] = learn) -> float:
            a = alarm(part, "roll", limit, late_by)
            return a["found"] - a["false_alarm"]

        limit = max(limits, key=worth)
        chosen[limit] += 1
        for out, v in ((new, limit), (old, usual)):
            a = alarm(check, "roll", v, late_by)
            out.append((a["found"], a["false_alarm"]))
    gain = [(a[0] - a[1]) - (b[0] - b[1]) for a, b in zip(new, old, strict=True)]
    return {
        "most_chosen": chosen.most_common(1)[0][0],
        "times_chosen": round(chosen.most_common(1)[0][1] / rounds, 2),
        "found": round(float(np.mean([a[0] for a in new])), 3),
        "false_alarm": round(float(np.mean([a[1] for a in new])), 3),
        "usual_found": round(float(np.mean([b[0] for b in old])), 3),
        "usual_false_alarm": round(float(np.mean([b[1] for b in old])), 3),
        "better_in": round(float(np.mean([g > 0 for g in gain])), 3),
    }


def outcome(rows: list[dict], low: float, high: float, late_by: float) -> dict:
    """What became of projects whose rolled plan showed a delay between low and high."""
    part = [r for r in rows if low < r["roll"] / r["length"] <= high]
    w = weights([r["code"] for r in part])
    real = np.array([r["real"] / r["length"] for r in part])
    o = np.argsort(real)
    middle = real[o][np.searchsorted(np.cumsum(w[o]), w.sum() / 2)]
    return {
        "reviews": len(part),
        "projects": len({r["code"] for r in part}),
        "ended_late": round(float(np.average(real > late_by, weights=w)), 3),
        "median_end": round(float(middle), 3),
    }


def follow(picks: list[dict], rule: str, k: int, seed: int) -> float:
    """Share of the first k tasks on the list that finished more than a week late."""
    rng = np.random.default_rng(seed)
    hit = []
    for p in picks:
        mixed = [p["tasks"][i] for i in rng.permutation(len(p["tasks"]))]
        chosen = mixed if rule == "random" else sorted(mixed, key=lambda t: (t[rule], t["due"]))
        hit.append(np.mean([t["late"] for t in chosen[:k]]))
    return float(np.average(hit, weights=weights([p["code"] for p in picks])))


def study(projects: Iterable[Project], cfg: dict) -> dict:
    s = cfg["study"]
    rows, picks = reviews(projects)
    late_by, seed, k, limit, usual = s["late_by"], s["seed"], s["follow_ups"], cfg["warning"]["amber"], s["usual_limit"]
    last = {r["code"]: r["real"] / r["length"] for r in rows}
    early = [r for r in rows if r["done"] < 0.5]
    rest = [r for r in rows if r["done"] >= 0.5]
    edges = [-9.0, limit, usual, 0.1, 0.2, 99.0]
    out = {
        "projects": len(last),
        "reviews": len(rows),
        "sectors": dict(Counter({r["code"]: r["sector"].split(" (")[0].capitalize().replace("It", "IT") for r in rows}.values()).most_common()),
        "late_by": late_by,
        "limit": limit,
        "usual_limit": usual,
        "ended_late": round(float(np.mean([v > 0 for v in last.values()])), 3),
        "ended_well_late": round(float(np.mean([v > late_by for v in last.values()])), 3),
        "early": {"reviews": len(early), "projects": len({r["code"] for r in early})},
        "limits": {str(c): alarm(early, "roll", c, late_by) for c in s["limits"]},
        "limits_second_half": {str(c): alarm(rest, "roll", c, late_by) for c in (limit, usual)},
        "extra_found": spread(early, lambda x: alarm(x, "roll", limit, late_by)["found"] - alarm(x, "roll", usual, late_by)["found"], seed),
        "extra_false": spread(early, lambda x: alarm(x, "roll", limit, late_by)["false_alarm"] - alarm(x, "roll", usual, late_by)["false_alarm"], seed),
        "held_out": held_out(early, s["limits"], usual, late_by, seed),
        "slips": [{"over": a, "up_to": b, **outcome(early, a, b, late_by)} for a, b in zip(edges, edges[1:], strict=False)],
        "methods": {m: {"ranking": ranking(early, m, late_by), **alarm(early, m, usual, late_by)} for m in METHODS},
        "follow_ups": {
            "k": k,
            "reviews": len(picks),
            "projects": len({p["code"] for p in picks}),
            "late": {r: round(follow(picks, r, k, seed), 3) for r in RULES},
            "gap": spread(picks, lambda x: follow(x, "roll", k, seed) - follow(x, "due", k, seed), seed, 400),
        },
    }
    rng = np.random.default_rng(seed)
    some = [r for r in early if r["used"] / r["length"] > 0.15]
    show = []
    for group, n in (([r for r in some if r["real"] / r["length"] > late_by], 6), ([r for r in some if r["real"] / r["length"] <= late_by], 6)):
        for c in rng.choice(sorted({r["code"] for r in group}), n, replace=False):
            mine = [r for r in group if r["code"] == c]
            r = mine[int(rng.integers(len(mine)))]
            show.append(
                {"time": round(r["used"] / r["length"], 2), "done": round(r["done"], 2), "slip": round(r["roll"] / r["length"], 3), "end": round(r["real"] / r["length"], 2)}
            )
    out["quiz"] = [show[i] for i in rng.permutation(len(show))]
    return out
