from abc import ABC, abstractmethod
from ai_data_assistant.models import QueryPlan

class ProviderUnavailableError(RuntimeError):
    pass

class AIProvider(ABC):
    name: str
    @abstractmethod
    def plan(self, question: str) -> QueryPlan: ...
