"""Pure date and checklist logic; no Home Assistant dependencies."""
from datetime import date, datetime, time, timedelta

COLORS = ("black", "blue", "brown", "green", "grey", "pink", "red", "yellow", "purple", "orange", "white")

def parse_manual_dates(text: str) -> dict[str, list[str]]:
    """Parse date,colour[,colour] lines; exact dates preserve holidays."""
    result: dict[str, set[str]] = {c: set() for c in COLORS}
    for line_no, line in enumerate(text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        cols = [x.strip().lower().removesuffix(" bin") for x in line.split(",")]
        if len(cols) < 2:
            raise ValueError(f"Line {line_no}: enter date,colour.")
        try:
            day = date.fromisoformat(cols[0]).isoformat()
        except ValueError as err:
            raise ValueError(f"Line {line_no}: use YYYY-MM-DD.") from err
        for c in cols[1:]:
            if c not in COLORS:
                raise ValueError(f"Line {line_no}: unknown bin colour {c}.")
            result[c].add(day)
    if sum(len(v) for v in result.values()) > 2000:
        raise ValueError("Enter no more than 2,000 collection dates.")
    return {c: sorted(v) for c, v in result.items()}

def deadline_passed(now: datetime, target: str) -> bool:
    if not target:
        return False
    day = date.fromisoformat(target)
    return now.date() > day or (now.date() == day and now.time() >= time(5))

def next_task(now: datetime, source: dict[str, list[str]], enabled: list[str]) -> tuple[str,list[str]]:
    """Only prepare tomorrow's task at/after local midday."""
    tomorrow = (now.date() + timedelta(days=1)).isoformat()
    if now.time() < time(12):
        return tomorrow, []
    return tomorrow, [c for c in COLORS if c in enabled and tomorrow in source.get(c, [])]

def record_close(state: dict, now: datetime) -> bool:
    """Close once at the cutoff; retain the due and missed history."""
    target = state.get("target_date", "")
    if not target or not deadline_passed(now, target) or state.get("closed_date") == target:
        return False
    owing = set(state.get("remaining", []))
    due = state.get("due", [])
    state["missed"] = [c for c in COLORS if c in owing]
    event = {"date": target, "out": [c for c in due if c not in owing],
             "missed": [c for c in due if c in owing]}
    history = state.setdefault("history", [])
    if not any(x["date"] == target for x in history):
        history.append(event)
    state["remaining"] = []
    state["closed_date"] = target
    return True

def prepare(state: dict, now: datetime, source: dict[str,list[str]], enabled: list[str]) -> bool:
    target, due = next_task(now, source, enabled)
    if not due:
        return False
    if state.get("target_date") == target:
        # A previously unavailable calendar may confirm another bin later.
        added=[c for c in due if c not in state.get("due", [])]
        if not added:
            return False
        state["due"] += added
        state["remaining"] += added
        return True
    # A prior task must be closed, not silently overwritten.
    if state.get("remaining"):
        return False
    state.update(target_date=target, due=due, remaining=due.copy(), missed=[])
    return True

def mark_out(state: dict, now: datetime, colour: str) -> bool:
    target = state.get("target_date", "")
    if not target or deadline_passed(now, target) or state.get("closed_date") == target:
        return False
    if colour not in (*COLORS, "all"):
        return False
    remaining = state.get("remaining", [])
    updated = [] if colour == "all" else [c for c in remaining if c != colour]
    if updated == remaining:
        return False
    state["remaining"] = updated
    return True

def calendar_health(source: dict[str,list[str]], enabled: list[str], unavailable: list[str], now: datetime) -> dict:
    """Report observable dates only, not the upstream provider's freshness."""
    today = now.date()
    end = today + timedelta(days=21)
    missing, distant = [], []
    for colour in enabled:
        if colour in unavailable:
            continue
        future = [date.fromisoformat(d) for d in source.get(colour, []) if d >= today.isoformat()]
        if not future:
            missing.append(colour)
        elif min(future) > end:
            distant.append(colour)
    return {"unavailable": list(unavailable), "no_future_dates": missing, "beyond_21_days": distant}
