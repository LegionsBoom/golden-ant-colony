"""Per-tick LLM token budget (Phase 2)."""

from __future__ import annotations

from config import LLM_MAX_TOKENS_PER_CALL, LLM_TOKEN_BUDGET_PER_TICK


class TokenBudget:
    def __init__(
        self,
        per_tick: int = LLM_TOKEN_BUDGET_PER_TICK,
        per_call: int = LLM_MAX_TOKENS_PER_CALL,
    ) -> None:
        self.per_tick = per_tick
        self.per_call = per_call
        self.prompt_used = 0
        self.completion_used = 0

    def reset_tick(self) -> None:
        self.prompt_used = 0
        self.completion_used = 0

    @property
    def total_used(self) -> int:
        return self.prompt_used + self.completion_used

    def can_spend(self, prompt_tokens: int, completion_tokens: int) -> bool:
        projected = self.total_used + prompt_tokens + completion_tokens
        if projected > self.per_tick:
            return False
        if prompt_tokens + completion_tokens > self.per_call:
            return False
        return True

    def spend(self, prompt_tokens: int, completion_tokens: int) -> bool:
        if not self.can_spend(prompt_tokens, completion_tokens):
            return False
        self.prompt_used += prompt_tokens
        self.completion_used += completion_tokens
        return True

    def snapshot(self) -> dict[str, int]:
        return {
            "prompt_used": self.prompt_used,
            "completion_used": self.completion_used,
            "total_used": self.total_used,
            "per_tick_limit": self.per_tick,
        }