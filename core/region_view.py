"""Minimal region slice — agents avoid loading full artifact context when possible."""

from __future__ import annotations

from typing import Any


def schedule_region_view(artifact: dict[str, Any], region_id: str) -> dict[str, Any]:
    meeting = next((m for m in artifact.get("meetings", []) if m["id"] == region_id), None)
    return {
        "domain": "schedule",
        "region": region_id,
        "meeting": meeting,
        "assignment": artifact.get("assignments", {}).get(region_id),
        "rooms": artifact.get("rooms", []),
        "slots": artifact.get("slots", []),
        "assignment_count": len(artifact.get("assignments", {})),
        "meeting_count": len(artifact.get("meetings", [])),
    }


def code_region_view(artifact: dict[str, Any], region_id: str) -> dict[str, Any]:
    meta = next((f for f in artifact.get("files", []) if f["id"] == region_id), None)
    src = artifact.get("contents", {}).get(region_id, "")
    return {
        "domain": "code",
        "region": region_id,
        "module": meta.get("module") if meta else region_id,
        "source_preview": src[:200],
        "assignment_count": sum(
            1 for fid, body in artifact.get("contents", {}).items() if "NotImplementedError" not in body
        ),
        "file_count": len(artifact.get("files", [])),
    }


def story_region_view(artifact: dict[str, Any], region_id: str) -> dict[str, Any]:
    beat = next((b for b in artifact.get("beats", []) if b["id"] == region_id), None)
    paragraphs = artifact.get("paragraphs", {})
    return {
        "domain": "story",
        "region": region_id,
        "beat": beat,
        "paragraph": paragraphs.get(region_id, ""),
        "min_words": artifact.get("min_words", 18),
        "title": artifact.get("title", ""),
        "other_beats": [k for k in paragraphs if k != region_id],
    }