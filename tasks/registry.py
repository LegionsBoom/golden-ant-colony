"""Domain registry — schedule, story, future plugins."""

from __future__ import annotations

from core.domain import DomainPlugin
from tasks.code_domain import CodeDomain
from tasks.schedule_domain import ScheduleDomain
from tasks.story_domain import StoryDomain

DOMAINS: dict[str, DomainPlugin] = {
    "schedule": ScheduleDomain(),
    "story": StoryDomain(),
    "code": CodeDomain(),
}

DEFAULT_DOMAIN = "schedule"


def get_domain(name: str) -> DomainPlugin:
    if name not in DOMAINS:
        raise KeyError(f"Unknown domain '{name}'. Choose from: {list(DOMAINS)}")
    return DOMAINS[name]