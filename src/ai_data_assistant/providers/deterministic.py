from ai_data_assistant.intents import DeterministicIntentEngine
from .base import AIProvider

class DeterministicProvider(AIProvider):
    name = "deterministic"
    def __init__(self): self.engine = DeterministicIntentEngine()
    def plan(self, question: str): return self.engine.plan(question)
