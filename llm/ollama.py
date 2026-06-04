"""Ollama-backed patch generation with retries and token budget."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from config import LLM_MAX_RETRIES, OLLAMA_TIMEOUT_S
from core.token_budget import TokenBudget


@dataclass
class OllamaConfig:
    host: str = "http://localhost:11434"
    model: str = "qwen2.5:0.5b"
    timeout_s: float = OLLAMA_TIMEOUT_S

    @classmethod
    def from_env(cls) -> OllamaConfig:
        return cls(
            host=os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/"),
            model=os.environ.get("OLLAMA_MODEL", "qwen2.5:0.5b"),
            timeout_s=float(os.environ.get("OLLAMA_TIMEOUT_S", OLLAMA_TIMEOUT_S)),
        )


@dataclass
class LlmResult:
    payload: dict[str, Any] | None
    raw: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    error: str | None = None
    attempts: int = 1

    @property
    def assignment(self) -> dict[str, str] | None:
        if self.payload and "room" in self.payload:
            return {"room": str(self.payload["room"]), "start_slot": str(self.payload["start_slot"])}
        return None

    @property
    def paragraph(self) -> str | None:
        if self.payload and "paragraph" in self.payload:
            text = str(self.payload["paragraph"]).strip()
            return text if text else None
        return None

    @property
    def source_code(self) -> str | None:
        if self.payload and "source" in self.payload:
            text = str(self.payload["source"]).strip()
            return text if text else None
        return None


class OllamaClient:
    def __init__(
        self,
        config: OllamaConfig | None = None,
        budget: TokenBudget | None = None,
    ) -> None:
        self.config = config or OllamaConfig.from_env()
        self.budget = budget or TokenBudget()
        self._available: bool | None = None
        self.stats: dict[str, int] = {
            "calls": 0,
            "successes": 0,
            "failures": 0,
            "budget_denied": 0,
        }

    def available(self) -> bool:
        if self._available is not None:
            return self._available
        try:
            req = urllib.request.Request(f"{self.config.host}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=3) as resp:
                self._available = resp.status == 200
        except (urllib.error.URLError, TimeoutError, OSError):
            self._available = False
        return self._available

    def propose_assignment(
        self,
        schedule: dict[str, Any],
        meeting_id: str,
        local_pressure: float,
    ) -> LlmResult:
        meeting = next(m for m in schedule["meetings"] if m["id"] == meeting_id)
        prompt = (
            "You are a stigmergic scheduling ant. Output JSON only.\n"
            'Schema: {"room": "A", "start_slot": "T0"}\n\n'
            f"Pressure: {local_pressure:.3f}\n"
            f"Rooms: {schedule['rooms']}\n"
            f"Slots: {schedule['slots']}\n"
            f"Assignments: {json.dumps(schedule['assignments'])}\n"
            f"Place meeting: {json.dumps(meeting)}\n"
            "No overlapping bookings."
        )

        def parse(raw: str) -> dict[str, Any] | None:
            obj = _parse_json_object(raw)
            if not obj or "room" not in obj or "start_slot" not in obj:
                return None
            if obj["room"] not in schedule["rooms"]:
                return None
            if obj["start_slot"] not in schedule["slots"]:
                return None
            start = schedule["slots"].index(obj["start_slot"])
            if start + meeting["duration_slots"] > len(schedule["slots"]):
                return None
            return {"room": str(obj["room"]), "start_slot": str(obj["start_slot"])}

        return self._generate_with_retries(prompt, parse)

    def propose_paragraph(
        self,
        story: dict[str, Any],
        beat_id: str,
        local_pressure: float,
    ) -> LlmResult:
        beat = next(b for b in story["beats"] if b["id"] == beat_id)
        min_words = story.get("min_words", 18)
        prior = {
            k: v[:120] + ("..." if len(v) > 120 else "")
            for k, v in story.get("paragraphs", {}).items()
        }
        prompt = (
            "You are a stigmergic story-writing ant. Output JSON only.\n"
            f'Schema: {{"paragraph": "your prose here"}}\n\n'
            f"Story title: {story.get('title')}\n"
            f"Beat id: {beat_id}\n"
            f"Role: {beat['role']}\n"
            f"Prompt: {beat['prompt']}\n"
            f"Min words: {min_words}\n"
            f"Pressure: {local_pressure:.3f}\n"
            f"Prior beats (excerpt): {json.dumps(prior)}\n"
            "Write one vivid paragraph. No [TODO]. No markdown."
        )

        def parse(raw: str) -> dict[str, Any] | None:
            obj = _parse_json_object(raw)
            if not obj or "paragraph" not in obj:
                return None
            text = str(obj["paragraph"]).strip()
            if "[TODO]" in text or len(text.split()) < min(8, min_words):
                return None
            return {"paragraph": text}

        return self._generate_with_retries(prompt, parse)

    def propose_code_module(
        self,
        code_artifact: dict[str, Any],
        file_id: str,
        local_pressure: float,
    ) -> LlmResult:
        from tasks.code_domain import _run_module_tests

        meta = next((f for f in code_artifact.get("files", []) if f["id"] == file_id), None)
        module = meta.get("module", file_id) if meta else file_id
        stub = code_artifact.get("contents", {}).get(file_id, "")
        prompt = (
            "You are a stigmergic code-writing ant. Output JSON only.\n"
            'Schema: {"source": "python module source as a single string"}\n\n'
            f"File id: {file_id}\n"
            f"Module: {module}\n"
            f"Pressure: {local_pressure:.3f}\n"
            f"Current stub:\n{stub}\n\n"
            "Implement all functions. No NotImplementedError. No TODO. "
            "Only standard library. Valid Python 3."
        )

        def parse(raw: str) -> dict[str, Any] | None:
            obj = _parse_json_object(raw)
            if not obj or "source" not in obj:
                return None
            source = str(obj["source"]).strip()
            if "NotImplementedError" in source or "TODO" in source:
                return None
            if not _run_module_tests(file_id, source):
                return None
            return {"source": source}

        return self._generate_with_retries(prompt, parse, max_retries=LLM_MAX_RETRIES)

    def _generate_with_retries(
        self,
        prompt: str,
        parser: Any,
        max_retries: int = LLM_MAX_RETRIES,
    ) -> LlmResult:
        last_error = "no_attempt"
        last_raw = ""
        total_prompt = 0
        total_completion = 0

        for attempt in range(1, max_retries + 1):
            self.stats["calls"] += 1
            result = self._call_ollama(prompt)
            last_raw = result.get("raw", "")
            pt = int(result.get("prompt_tokens", 0))
            ct = int(result.get("completion_tokens", 0))
            total_prompt += pt
            total_completion += ct

            if result.get("error"):
                last_error = result["error"]
                continue
            if not self.budget.spend(pt, ct):
                self.stats["budget_denied"] += 1
                return LlmResult(
                    payload=None,
                    raw=last_raw,
                    prompt_tokens=total_prompt,
                    completion_tokens=total_completion,
                    error="token_budget_exceeded",
                    attempts=attempt,
                )

            payload = parser(last_raw)
            if payload:
                self.stats["successes"] += 1
                return LlmResult(
                    payload=payload,
                    raw=last_raw,
                    prompt_tokens=total_prompt,
                    completion_tokens=total_completion,
                    attempts=attempt,
                )
            last_error = "parse_or_validation_failed"

        self.stats["failures"] += 1
        return LlmResult(
            payload=None,
            raw=last_raw,
            prompt_tokens=total_prompt,
            completion_tokens=total_completion,
            error=last_error,
            attempts=max_retries,
        )

    def _call_ollama(self, prompt: str) -> dict[str, Any]:
        try:
            body = json.dumps(
                {
                    "model": self.config.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.25, "num_predict": 256},
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{self.config.host}/api/generate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.config.timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return {
                "raw": data.get("response", ""),
                "prompt_tokens": int(data.get("prompt_eval_count", 0)),
                "completion_tokens": int(data.get("eval_count", 0)),
            }
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            return {"raw": "", "error": str(exc), "prompt_tokens": 0, "completion_tokens": 0}


def _parse_json_object(text: str) -> dict[str, Any] | None:
    text = text.strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{[^{}]*\}", text, re.DOTALL)
    if match:
        try:
            obj = json.loads(match.group(0))
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            return None
    return None