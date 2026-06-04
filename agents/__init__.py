from agents.builder import BuilderAgent
from agents.guardian import GuardianAgent
from agents.thinker import ThinkerAgent
from llm.ollama import OllamaClient, OllamaConfig


def create_agents(seed: int = 42, use_llm: bool = False, ollama: OllamaClient | None = None) -> list:
    client = ollama
    if use_llm and client is None:
        client = OllamaClient(OllamaConfig.from_env())
    return [
        ThinkerAgent("thinker", seed=seed),
        BuilderAgent("builder-schedule", seed=seed + 1, use_llm=use_llm, ollama=client),
        BuilderAgent("builder-optimize", seed=seed + 2, use_llm=use_llm, ollama=client),
        GuardianAgent("guardian", seed=seed + 3),
    ]