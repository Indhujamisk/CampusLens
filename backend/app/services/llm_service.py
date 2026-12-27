import os
import re
import subprocess
import threading
import time
from typing import Optional

import httpx

from app.config import (
    LLAMA_BASE_URL,
    LLAMA_CTX_SIZE,
    LLAMA_HOST,
    LLAMA_MAX_TOKENS,
    LLAMA_N_GPU_LAYERS,
    LLAMA_PORT,
    LLAMA_SERVER_BIN,
    LLAMA_TEMPERATURE,
    LLAMA_THREADS,
    LLM_LICENSE,
    LLM_MODEL_FILE,
    LLM_MODEL_NAME,
    LLM_MODEL_PATH,
    LLM_MODEL_SOURCE,
    LLM_PARAMETER_COUNT,
    LLM_QUANTIZATION,
)

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def strip_thinking(text: str) -> str:
    """Remove any Qwen3 <think>...</think> reasoning block so output is crisp and clean."""
    cleaned = _THINK_BLOCK_RE.sub("", text)
    # Also strip unclosed <think> tag if generation truncated early
    if "<think>" in cleaned.lower():
        idx = cleaned.lower().find("<think>")
        cleaned = cleaned[:idx]
    return cleaned.strip()


class LLMService:
    """Manages local llama.cpp server running Qwen3-1.7B-Q4_K_M.gguf (NO cloud API)."""

    def __init__(self) -> None:
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
        self.status: str = "loading"
        self.error: Optional[str] = None
        self.load_time_seconds: float = 0.0
        self.last_response_time_seconds: float = 0.0
        self.server_pid: Optional[int] = None
        self.started_by_app: bool = False

    def _is_healthy(self, timeout: float = 2.0) -> bool:
        try:
            r = httpx.get(f"{LLAMA_BASE_URL}/health", timeout=timeout)
            return r.status_code == 200
        except Exception:
            return False

    def start(self, wait_timeout: float = 60.0) -> None:
        with self._lock:
            if self._is_healthy():
                self.status = "ready"
                self.error = None
                return

            if not LLM_MODEL_PATH.exists():
                self.status = "error"
                self.error = (
                    f"Model file not found at {LLM_MODEL_PATH}. "
                    f"Run scripts/download_model.ps1 to download {LLM_MODEL_FILE} "
                    f"from {LLM_MODEL_SOURCE}."
                )
                return

            if not LLAMA_SERVER_BIN.exists():
                self.status = "error"
                self.error = (
                    f"llama-server binary not found at {LLAMA_SERVER_BIN}. "
                    f"Run scripts/download_llama.ps1 to install llama.cpp."
                )
                return

            self.status = "loading"
            self.error = None
            t0 = time.perf_counter()

            cmd = [
                str(LLAMA_SERVER_BIN),
                "--model", str(LLM_MODEL_PATH),
                "--host", LLAMA_HOST,
                "--port", str(LLAMA_PORT),
                "--ctx-size", str(LLAMA_CTX_SIZE),
                "--threads", str(LLAMA_THREADS),
                "--threads-batch", str(max(LLAMA_THREADS, os.cpu_count() or 8)),
                "--batch-size", "512",
                "--n-gpu-layers", str(LLAMA_N_GPU_LAYERS),
                "--no-webui",
            ]

            creation_flags = 0
            if os.name == "nt":
                creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

            try:
                self._proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    creationflags=creation_flags,
                )
                self.server_pid = self._proc.pid
                self.started_by_app = True

                deadline = time.time() + wait_timeout
                while time.time() < deadline:
                    if self._proc.poll() is not None:
                        stderr = (
                            self._proc.stderr.read().decode("utf-8", errors="ignore")
                            if self._proc.stderr
                            else ""
                        )
                        self.status = "error"
                        self.error = f"llama-server exited early (code {self._proc.returncode}): {stderr[-400:]}"
                        return
                    if self._is_healthy():
                        self.load_time_seconds = round(time.perf_counter() - t0, 2)
                        self.status = "ready"
                        self.error = None
                        return
                    time.sleep(0.5)

                self.status = "error"
                self.error = f"llama-server did not become ready within {wait_timeout}s."
            except Exception as exc:
                self.status = "error"
                self.error = str(exc)

    def stop(self) -> None:
        with self._lock:
            if self._proc is not None and self.started_by_app:
                try:
                    self._proc.terminate()
                    self._proc.wait(timeout=5)
                except Exception:
                    try:
                        self._proc.kill()
                    except Exception:
                        pass
                self._proc = None
                self.server_pid = None

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = LLAMA_MAX_TOKENS,
        temperature: float = LLAMA_TEMPERATURE,
        timeout: float = 120.0,
    ) -> tuple[str, float]:
        """Generate completion strictly from local llama-server (127.0.0.1). Returns (text, elapsed_ms)."""
        if self.status != "ready":
            if self._is_healthy():
                self.status = "ready"
            else:
                raise RuntimeError(self.error or "Local LLM server is not ready.")

        payload = {
            "model": LLM_MODEL_NAME,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
            # Disable Qwen3 internal chain-of-thought for fast, direct laptop inference
            "chat_template_kwargs": {"enable_thinking": False},
        }

        t0 = time.perf_counter()
        try:
            r = httpx.post(
                f"{LLAMA_BASE_URL}/v1/chat/completions",
                json=payload,
                timeout=timeout,
            )
            r.raise_for_status()
            data = r.json()
            raw = data["choices"][0]["message"]["content"]
            text = strip_thinking(raw)
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            self.last_response_time_seconds = round(elapsed_ms / 1000.0, 2)
            return text, elapsed_ms
        except Exception as exc:
            # Check if server crashed
            if not self._is_healthy():
                self.status = "error"
                self.error = f"Lost connection to local llama-server: {exc}"
            raise

    def get_status(self) -> dict:
        if self.status == "ready" and not self._is_healthy(timeout=1.0):
            self.status = "error"
            self.error = "Local llama-server stopped responding."
        model_size_mb = (
            round(LLM_MODEL_PATH.stat().st_size / (1024 * 1024), 1)
            if LLM_MODEL_PATH.exists()
            else 0.0
        )
        return {
            "model_name": LLM_MODEL_NAME,
            "model_file": LLM_MODEL_FILE,
            "model_source": LLM_MODEL_SOURCE,
            "parameter_count": LLM_PARAMETER_COUNT,
            "quantization": LLM_QUANTIZATION,
            "license": LLM_LICENSE,
            "model_size_mb": model_size_mb,
            "model_present": LLM_MODEL_PATH.exists(),
            "runtime": "llama.cpp (llama-server)",
            "endpoint": LLAMA_BASE_URL,
            "device": "CPU" if LLAMA_N_GPU_LAYERS == 0 else f"Hybrid GPU ({LLAMA_N_GPU_LAYERS} layers)",
            "threads": LLAMA_THREADS,
            "ctx_size": LLAMA_CTX_SIZE,
            "status": self.status,
            "local_only": True,
            "load_time_seconds": self.load_time_seconds,
            "last_response_time_seconds": self.last_response_time_seconds,
            "error": self.error,
        }


llm_service = LLMService()
