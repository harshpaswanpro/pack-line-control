"""When will a programme finish? Three ways to answer, all using only what is known today."""

from .plan import Task, forecast

METHODS = {
    "roll": "Roll the plan forward",
    "slip": "Add the delay so far",
    "pace": "Assume today's pace continues",
}


def share(t: Task) -> float:
    return 1.0 if t.done is not None else min(max(t.part, 0.0), 1.0) if t.started is not None else 0.0


def outlook(tasks: dict[int, Task], today: int) -> dict:
    """Progress against time, and the working days late that each method expects."""
    first, last = min(t.start for t in tasks.values()), max(t.finish for t in tasks.values())
    length, used = last - first + 1, max(today - first + 1, 1)
    total = sum(t.days for t in tasks.values())
    earned = sum(share(t) * t.days for t in tasks.values())

    def planned(day: int) -> int:
        return sum(min(max(day - t.start + 1, 0), t.days) for t in tasks.values())

    low, high = 0, length  # the plan day on which this much work should have been done
    while low < high:
        mid = (low + high) // 2
        if planned(first + mid - 1) >= earned - 1e-9:
            high = mid
        else:
            low = mid + 1
    speed = low / used
    past = today - last if earned < total - 1e-9 else -length
    return {
        "length": length,
        "used": used,
        "last": last,
        "done": earned / total,
        "should": planned(today) / total,
        "speed": speed,
        "roll": max(end for _, end in forecast(tasks, today).values()) - last,
        "slip": max(used - low, past),
        "pace": max(round(length / max(speed, 0.1)) - length, past),
    }


def warn(o: dict, amber: float, red: float) -> tuple[str, int]:
    """Colour and expected working days late. The study shows why the amber limit is so low."""
    x = o["roll"] / o["length"]
    return ("red" if x > red else "amber" if x > amber else "green"), o["roll"]
