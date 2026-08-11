from .base import AIProvider, ProviderUnavailableError

class OpenAICompatibleProvider(AIProvider):
    name = "openai_compatible"
    def plan(self, question: str):
        raise ProviderUnavailableError("El proveedor OpenAI-compatible no está integrado en la Fase 1.")
