"""Structured patch validation — invalid LLM output never reaches the artifact."""

from __future__ import annotations

from typing import Any


class PatchValidationError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


def validate_patch(domain: str, patch: dict[str, Any]) -> tuple[bool, str | None]:
    try:
        if domain == "schedule":
            _validate_schedule_patch(patch)
        elif domain == "story":
            _validate_story_patch(patch)
        elif domain == "code":
            _validate_code_patch(patch)
        else:
            return False, f"unknown domain: {domain}"
        return True, None
    except PatchValidationError as exc:
        return False, exc.message


def _validate_schedule_patch(patch: dict[str, Any]) -> None:
    if not isinstance(patch, dict):
        raise PatchValidationError("patch must be an object")
    if "assignments" not in patch or "region" not in patch:
        raise PatchValidationError("schedule patch requires assignments and region")
    if not isinstance(patch["assignments"], dict):
        raise PatchValidationError("assignments must be an object")
    region = patch["region"]
    if not isinstance(region, str) or not region:
        raise PatchValidationError("region must be a non-empty string")
    if region not in patch["assignments"]:
        raise PatchValidationError(f"assignments missing region {region}")
    slot = patch["assignments"][region]
    if not isinstance(slot, dict):
        raise PatchValidationError("assignment entry must be an object")
    if "room" not in slot or "start_slot" not in slot:
        raise PatchValidationError("assignment requires room and start_slot")
    if patch.get("mode") not in (None, "llm", "heuristic", "heuristic-fallback"):
        raise PatchValidationError("invalid mode")


def _validate_story_patch(patch: dict[str, Any]) -> None:
    if not isinstance(patch, dict):
        raise PatchValidationError("patch must be an object")
    if "paragraphs" not in patch or "region" not in patch:
        raise PatchValidationError("story patch requires paragraphs and region")
    region = patch["region"]
    if not isinstance(region, str) or not region:
        raise PatchValidationError("region must be a non-empty string")
    paragraphs = patch["paragraphs"]
    if not isinstance(paragraphs, dict):
        raise PatchValidationError("paragraphs must be an object")
    if region not in paragraphs:
        raise PatchValidationError(f"paragraphs missing region {region}")
    text = paragraphs[region]
    if not isinstance(text, str) or not text.strip():
        raise PatchValidationError("paragraph must be non-empty string")
    if "[TODO]" in text:
        raise PatchValidationError("paragraph must not contain [TODO]")
    if len(text.split()) < 8:
        raise PatchValidationError("paragraph too short (min 8 words)")
    if patch.get("mode") not in (None, "llm", "heuristic", "heuristic-fallback"):
        raise PatchValidationError("invalid mode")


def _validate_code_patch(patch: dict[str, Any]) -> None:
    if not isinstance(patch, dict):
        raise PatchValidationError("patch must be an object")
    if "contents" not in patch or "region" not in patch:
        raise PatchValidationError("code patch requires contents and region")
    region = patch["region"]
    if not isinstance(region, str) or not region:
        raise PatchValidationError("region must be a non-empty string")
    contents = patch["contents"]
    if not isinstance(contents, dict):
        raise PatchValidationError("contents must be an object")
    if region not in contents:
        raise PatchValidationError(f"contents missing region {region}")
    src = contents[region]
    if not isinstance(src, str) or not src.strip():
        raise PatchValidationError("source must be non-empty string")
    if "NotImplementedError" in src:
        raise PatchValidationError("source must not raise NotImplementedError")
    if patch.get("mode") not in (None, "llm", "heuristic", "heuristic-fallback"):
        raise PatchValidationError("invalid mode")


def validate_patch_for_artifact(
    domain: str,
    artifact: dict[str, Any],
    patch: dict[str, Any],
) -> tuple[bool, str | None]:
    """Schema + domain consistency checks."""
    ok, err = validate_patch(domain, patch)
    if not ok:
        return ok, err
    if domain == "schedule":
        if patch["region"] not in {m["id"] for m in artifact.get("meetings", [])}:
            return False, "region not in meetings"
        if patch["assignments"][patch["region"]]["room"] not in artifact.get("rooms", []):
            return False, "invalid room"
        if patch["assignments"][patch["region"]]["start_slot"] not in artifact.get("slots", []):
            return False, "invalid start_slot"
    elif domain == "story":
        if patch["region"] not in {b["id"] for b in artifact.get("beats", [])}:
            return False, "region not in beats"
    elif domain == "code":
        if patch["region"] not in {f["id"] for f in artifact.get("files", [])}:
            return False, "region not in files"
    return True, None