"""Route upstream SDK-style one-shot calls through Jarvis's bounded model gateway.

This deliberately owns no credentials or global vendor client. Each request uses
the current configured provider/key pool and reports an exhausted ladder as an
error, allowing action-specific failure handling to work.
"""
from google.genai import types
from core import gemini


def configure(**_kwargs):
    """Legacy SDK compatibility; credentials remain in config_manager."""


class Client:
    def __init__(self, **_kwargs):
        self.models = self

    def generate_content(self, *, model=None, contents=None, config=None, **_kwargs):
        result = gemini.call(contents, tier=model or gemini.SMART, config=config,
                             timeout_ms=45_000)
        if result is None:
            raise RuntimeError("No configured model answered within the request deadline.")
        return result


class GenerativeModel:
    def __init__(self, model_name=None, system_instruction=None, **_kwargs):
        self.model = model_name
        self.system = system_instruction

    def generate_content(self, contents, generation_config=None, **_kwargs):
        config = dict(generation_config or {})
        if self.system:
            config["system_instruction"] = self.system
        return Client().generate_content(model=self.model, contents=contents, config=config or None)
