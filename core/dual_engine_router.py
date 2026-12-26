"""Voice engine preferences and retry control. Provider calls use core.gemini."""
from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DOWNLOADS_DIR = Path.home() / "Downloads"
CONFIG_PATH = DOWNLOADS_DIR / "telegram_call_config.json"


@dataclass
class EngineConfig:
    enable_gemini: bool = True
    enable_groq: bool = True
    enable_smart_barge_in: bool = True
    primary_engine: str = "auto"  # "auto" (Gemini LLM + Groq STT), "groq", "gemini"
    groq_api_key: str = ""
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_llm_model: str = "llama-3.1-8b-instant"
    gemini_keys: tuple[str, ...] = ()


class _ConfigHotCache:
    """Thread-safe mtime-cached config loader (zero redundant disk reads)."""

    def __init__(self, path: Path = CONFIG_PATH) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._last_mtime: float = -1.0
        self._cached: EngineConfig = EngineConfig()

    def get(self) -> EngineConfig:
        with self._lock:
            try:
                mtime = self.path.stat().st_mtime if self.path.exists() else 0.0
            except OSError:
                mtime = 0.0

            if mtime != self._last_mtime:
                data: dict[str, Any] = {}
                if self.path.exists():
                    try:
                        data = json.loads(self.path.read_text(encoding="utf-8"))
                    except Exception:
                        data = {}

                g_keys = [
                    str(data.get("gemini_api_key_1") or os.environ.get("GEMINI_API_KEY_1") or "").strip(),
                    str(data.get("gemini_api_key_2") or os.environ.get("GEMINI_API_KEY_2") or "").strip(),
                ]
                self._cached = EngineConfig(
                    enable_gemini=bool(data.get("enable_gemini_engine", True)),
                    enable_groq=bool(data.get("enable_groq_engine", True)),
                    enable_smart_barge_in=bool(data.get("enable_smart_barge_in", True)),
                    primary_engine=str(data.get("primary_voice_engine") or "auto").strip().lower(),
                    groq_api_key=str(data.get("groq_api_key") or os.environ.get("GROQ_API_KEY") or "").strip(),
                    groq_stt_model=str(data.get("groq_stt_model") or "whisper-large-v3-turbo").strip(),
                    groq_llm_model=str(data.get("groq_llm_model") or "llama-3.1-8b-instant").strip(),
                    gemini_keys=tuple(k for k in g_keys if k),
                )
                self._last_mtime = mtime
            return self._cached


class CircuitBreaker:
    """Prevents wasted timeout latency when an upstream provider is down/rate-limited."""

    def __init__(self, failure_threshold: int = 3, cooldown_s: float = 60.0) -> None:
        self.failure_threshold = failure_threshold
        self.cooldown_s = cooldown_s
        self._failures = 0
        self._open_until = 0.0
        self._lock = threading.Lock()

    def allow(self) -> bool:
        with self._lock:
            if time.monotonic() < self._open_until:
                return False
            return True

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._open_until = 0.0

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.failure_threshold:
                self._open_until = time.monotonic() + self.cooldown_s
                self._failures = 0



class DualEngineRouter:
    def __init__(self, config_path: Path = CONFIG_PATH):
        self.cfg_cache = _ConfigHotCache(config_path)
        self.breaker = CircuitBreaker()

    def get_config(self):
        return self.cfg_cache.get()

    def reply(self, prompt, gemini):
        cfg = self.get_config()
        if not (cfg.enable_gemini or cfg.enable_groq) or not self.breaker.allow():
            return ""
        try:
            result = gemini.text(prompt, timeout_ms=7000)
            if result:
                self.breaker.record_success()
                return str(result)
        except Exception:
            pass
        self.breaker.record_failure()
        return ""
