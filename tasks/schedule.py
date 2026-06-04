"""Meeting-room scheduling demo (Govcraft pressure-field experiment)."""

from __future__ import annotations

from typing import Any


def default_problem() -> dict[str, Any]:
    rooms = ["A", "B", "C"]
    slots = [f"T{i}" for i in range(4)]
    meetings = [
        {"id": "M1", "title": "Standup", "duration_slots": 1, "attendees": 6},
        {"id": "M2", "title": "Design review", "duration_slots": 2, "attendees": 10},
        {"id": "M3", "title": "1:1 block", "duration_slots": 1, "attendees": 2},
        {"id": "M4", "title": "All-hands", "duration_slots": 2, "attendees": 25},
        {"id": "M5", "title": "Workshop", "duration_slots": 1, "attendees": 12},
    ]
    return {"rooms": rooms, "slots": slots, "meetings": meetings, "assignments": {}}


def measure_quality(schedule: dict[str, Any]) -> dict[str, float]:
    """Q(δ) per meeting — higher means more pressure to act."""
    slots = schedule["slots"]
    assignments = schedule["assignments"]
    occupied: dict[tuple[str, int], str] = {}
    for mid, assign in assignments.items():
        room = assign["room"]
        start = slots.index(assign["start_slot"])
        meeting = next(m for m in schedule["meetings"] if m["id"] == mid)
        for offset in range(meeting["duration_slots"]):
            occupied[(room, start + offset)] = mid

    assigned_count = len(assignments)
    utilization_gap = max(0.0, 1.0 - assigned_count / max(len(schedule["meetings"]), 1))
    n_rooms = len(schedule["rooms"])
    n_slots = len(slots)

    out: dict[str, float] = {}
    for meeting in schedule["meetings"]:
        mid = meeting["id"]
        if mid not in assignments:
            out[mid] = 0.35 + utilization_gap + 0.1 * (meeting["attendees"] / 25.0)
            continue
        conflict = 0.0
        assign = assignments[mid]
        room = assign["room"]
        start = slots.index(assign["start_slot"])
        for offset in range(meeting["duration_slots"]):
            key = (room, start + offset)
            if key in occupied and occupied[key] != mid:
                conflict += 1.0
        room_load = sum(1 for (r, _), owner in occupied.items() if r == room)
        balance = abs(room_load - (assigned_count / max(n_rooms, 1))) / max(n_slots, 1)
        out[mid] = conflict * 3.0 + balance + utilization_gap * 0.5
    return out


def conflict_score(schedule: dict[str, Any]) -> dict[str, float]:
    """Raw overlap conflicts per meeting (0 = clean)."""
    slots = schedule["slots"]
    assignments = schedule["assignments"]
    occupied: dict[tuple[str, int], str] = {}
    for mid, assign in assignments.items():
        room = assign["room"]
        start = slots.index(assign["start_slot"])
        meeting = next(m for m in schedule["meetings"] if m["id"] == mid)
        for offset in range(meeting["duration_slots"]):
            occupied[(room, start + offset)] = mid
    out: dict[str, float] = {}
    for meeting in schedule["meetings"]:
        mid = meeting["id"]
        if mid not in assignments:
            out[mid] = 1.0
            continue
        conflict = 0.0
        assign = assignments[mid]
        room = assign["room"]
        start = slots.index(assign["start_slot"])
        for offset in range(meeting["duration_slots"]):
            key = (room, start + offset)
            if key in occupied and occupied[key] != mid:
                conflict += 1.0
        out[mid] = conflict
    return out


def is_solved(schedule: dict[str, Any]) -> bool:
    if len(schedule["assignments"]) < len(schedule["meetings"]):
        return False
    return all(v == 0.0 for v in conflict_score(schedule).values())


def apply_assignment(
    schedule: dict[str, Any],
    meeting_id: str,
    proposal: dict[str, str],
) -> dict[str, Any] | None:
    """Merge one assignment and return full assignments if globally improved."""
    trial = dict(schedule["assignments"])
    trial[meeting_id] = proposal
    before_c = max(conflict_score(schedule).values(), default=0.0)
    after_c = max(conflict_score({**schedule, "assignments": trial}).values(), default=0.0)
    if after_c > before_c and meeting_id in schedule["assignments"]:
        return None
    return trial


def greedy_patch(schedule: dict[str, Any], meeting_id: str, seed: int) -> dict[str, Any] | None:
    import random

    rng = random.Random(seed)
    meeting = next(m for m in schedule["meetings"] if m["id"] == meeting_id)
    rooms = list(schedule["rooms"])
    slots = list(schedule["slots"])
    rng.shuffle(rooms)
    best: dict[str, Any] | None = None
    best_score = float("inf")
    for room in rooms:
        for start_idx in range(len(slots) - meeting["duration_slots"] + 1):
            trial = dict(schedule["assignments"])
            trial[meeting_id] = {"room": room, "start_slot": slots[start_idx]}
            trial_schedule = {**schedule, "assignments": trial}
            q = measure_quality(trial_schedule)
            score = max(q.values())
            if score < best_score:
                best_score = score
                best = trial
    if best is None:
        return None
    before_c = max(conflict_score(schedule).values(), default=0.0)
    after_c = max(conflict_score({**schedule, "assignments": best}).values(), default=0.0)
    if after_c >= before_c - 1e-9 and len(best) <= len(schedule["assignments"]):
        return None
    return best