"""
AI Personal Finance Manager - High-Speed Groq-First LLM Client

Uses httpx connection pooling (sync + async), Groq JSON object mode,
task-based model routing (llama-3.1-8b-instant vs llama-3.3-70b-versatile),
and Server-Sent Events streaming.
"""

import json
import os
import time
from dataclasses import dataclass
from typing import Dict, Any, Optional, List, Generator, AsyncGenerator

import httpx

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class LLMResponse:
    content: str
    model: str
    usage: Dict[str, int]
    finish_reason: Optional[str] = None
    latency_ms: float = 0.0


class LLMClient:
    """Pooled, fast LLM client optimized for Groq LPU inference with fallbacks."""

    PROVIDER_ENDPOINTS = {
        "groq": "https://api.groq.com/openai/v1/chat/completions",
        "openrouter": "https://openrouter.ai/api/v1/chat/completions",
        "together": "https://api.together.xyz/v1/chat/completions",
        "deepinfra": "https://api.deepinfra.com/v1/openai/chat/completions",
    }

    DEFAULT_MODELS = {
        "groq": "qwen/qwen3.8-27b",
        "openrouter": "deepseek/deepseek-chat",
        "together": "meta-llama/Llama-3.1-70B-Instruct-Turbo",
        "deepinfra": "meta-llama/Meta-Llama-3.1-70B-Instruct",
    }

    FAST_MODELS = {
        "groq": "qwen/qwen3.8-27b",
        "openrouter": "deepseek/deepseek-chat",
        "together": "meta-llama/Llama-3.1-8B-Instruct-Turbo",
        "deepinfra": "meta-llama/Meta-Llama-3.1-8B-Instruct",
    }

    GROQ_FALLBACK_MODELS = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]

    _sync_client: Optional[httpx.Client] = None
    _async_client: Optional[httpx.AsyncClient] = None

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        timeout: int = 25,
    ):
        # Auto-select groq whenever GROQ_API_KEY is available
        env_provider = os.environ.get("AI_MODEL_PROVIDER", "").lower()
        if provider:
            self.provider = provider.lower()
        elif os.environ.get("GROQ_API_KEY"):
            self.provider = "groq"
        elif env_provider in self.PROVIDER_ENDPOINTS:
            self.provider = env_provider
        else:
            self.provider = "groq"

        self.model = model or self.DEFAULT_MODELS.get(self.provider, "qwen/qwen3.8-27b")
        self.fast_model = self.FAST_MODELS.get(self.provider, self.model)
        self.api_key = api_key or self._get_api_key()
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout

        if not self.api_key:
            logger.warning(f"No API key configured for provider={self.provider}")

    @classmethod
    def _get_sync_client(cls, timeout: int = 25) -> httpx.Client:
        if cls._sync_client is None or cls._sync_client.is_closed:
            cls._sync_client = httpx.Client(
                timeout=httpx.Timeout(timeout, connect=5.0),
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
            )
        return cls._sync_client

    @classmethod
    def _get_async_client(cls, timeout: int = 25) -> httpx.AsyncClient:
        if cls._async_client is None or cls._async_client.is_closed:
            cls._async_client = httpx.AsyncClient(
                timeout=httpx.Timeout(timeout, connect=5.0),
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
            )
        return cls._async_client

    def _get_api_key(self) -> Optional[str]:
        env_vars = {
            "groq": "GROQ_API_KEY",
            "openrouter": "OPENROUTER_API_KEY",
            "together": "TOGETHER_API_KEY",
            "deepinfra": "DEEPINFRA_API_KEY",
        }
        env_var = env_vars.get(self.provider)
        key = os.environ.get(env_var) if env_var else None
        if not key and self.provider != "groq" and os.environ.get("GROQ_API_KEY"):
            self.provider = "groq"
            self.model = self.DEFAULT_MODELS["groq"]
            self.fast_model = self.FAST_MODELS["groq"]
            return os.environ.get("GROQ_API_KEY")
        return key

    def _build_headers(self) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self.provider == "openrouter":
            headers["HTTP-Referer"] = "https://aifinancemanager.local"
            headers["X-Title"] = "AI Finance Manager"
        return headers

    def _build_payload(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        json_mode: bool = False,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens if max_tokens is None else max_tokens,
        }
        if stream:
            payload["stream"] = True
        if json_mode and self.provider in ("groq", "openrouter"):
            payload["response_format"] = {"type": "json_object"}
        return payload

    def chat(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> LLMResponse:
        if not self.api_key:
            raise ValueError(f"No API key configured for {self.provider}")

        endpoint = self.PROVIDER_ENDPOINTS[self.provider]
        client = self._get_sync_client(self.timeout)
        models_to_try = [model or self.model]
        for fb in (self.GROQ_FALLBACK_MODELS if self.provider == "groq" else [self.fast_model]):
            if fb not in models_to_try:
                models_to_try.append(fb)

        last_err: Optional[Exception] = None
        for idx, candidate_model in enumerate(models_to_try):
            payload = self._build_payload(
                messages, model=candidate_model, temperature=temperature,
                max_tokens=max_tokens, stream=False, json_mode=json_mode,
            )
            t0 = time.perf_counter()
            try:
                resp = client.post(endpoint, headers=self._build_headers(), json=payload)
                resp.raise_for_status()
                data = resp.json()
                latency_ms = round((time.perf_counter() - t0) * 1000, 1)
                choice = (data.get("choices") or [{}])[0]
                content = choice.get("message", {}).get("content", "")
                usage = data.get("usage", {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
                return LLMResponse(
                    content=content,
                    model=data.get("model", candidate_model),
                    usage=usage,
                    finish_reason=choice.get("finish_reason"),
                    latency_ms=latency_ms,
                )
            except Exception as e:
                last_err = e
                logger.warning(f"LLM attempt {idx + 1} failed ({candidate_model}): {e}")
                if idx == 0:
                    time.sleep(0.15)
        raise last_err  # type: ignore

    async def achat(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> LLMResponse:
        if not self.api_key:
            raise ValueError(f"No API key configured for {self.provider}")

        endpoint = self.PROVIDER_ENDPOINTS[self.provider]
        client = self._get_async_client(self.timeout)
        models_to_try = [model or self.model]
        for fb in (self.GROQ_FALLBACK_MODELS if self.provider == "groq" else [self.fast_model]):
            if fb not in models_to_try:
                models_to_try.append(fb)

        last_err: Optional[Exception] = None
        for idx, candidate_model in enumerate(models_to_try):
            payload = self._build_payload(
                messages, model=candidate_model, temperature=temperature,
                max_tokens=max_tokens, stream=False, json_mode=json_mode,
            )
            t0 = time.perf_counter()
            try:
                resp = await client.post(endpoint, headers=self._build_headers(), json=payload)
                resp.raise_for_status()
                data = resp.json()
                latency_ms = round((time.perf_counter() - t0) * 1000, 1)
                choice = (data.get("choices") or [{}])[0]
                content = choice.get("message", {}).get("content", "")
                usage = data.get("usage", {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
                return LLMResponse(
                    content=content,
                    model=data.get("model", candidate_model),
                    usage=usage,
                    finish_reason=choice.get("finish_reason"),
                    latency_ms=latency_ms,
                )
            except Exception as e:
                last_err = e
                logger.warning(f"Async LLM attempt {idx + 1} failed ({candidate_model}): {e}")
        raise last_err  # type: ignore

    async def achat_stream(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        if not self.api_key:
            raise ValueError(f"No API key configured for {self.provider}")

        endpoint = self.PROVIDER_ENDPOINTS[self.provider]
        client = self._get_async_client(self.timeout)
        payload = self._build_payload(
            messages, model=model or self.model, temperature=temperature,
            max_tokens=max_tokens, stream=True, json_mode=False,
        )
        async with client.stream("POST", endpoint, headers=self._build_headers(), json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                data_str = line[6:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    data = json.loads(data_str)
                    choices = data.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta", {}).get("content", "")
                        if delta:
                            yield delta
                except json.JSONDecodeError:
                    continue

    def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        fast: bool = False,
        **kwargs,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        target_model = self.fast_model if fast else kwargs.pop("model", self.model)
        return self.chat(messages, model=target_model, **kwargs).content

    async def acomplete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        fast: bool = False,
        **kwargs,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        target_model = self.fast_model if fast else kwargs.pop("model", self.model)
        resp = await self.achat(messages, model=target_model, **kwargs)
        return resp.content

    def json_complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        fast: bool = True,
        **kwargs,
    ) -> Dict[str, Any]:
        sys_p = (system_prompt or "") + " Respond strictly with valid JSON only."
        content = self.complete(prompt, system_prompt=sys_p.strip(), fast=fast, json_mode=True, **kwargs)
        return self._extract_json(content)

    async def ajson_complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        fast: bool = True,
        **kwargs,
    ) -> Dict[str, Any]:
        sys_p = (system_prompt or "") + " Respond strictly with valid JSON only."
        content = await self.acomplete(prompt, system_prompt=sys_p.strip(), fast=fast, json_mode=True, **kwargs)
        return self._extract_json(content)

    @staticmethod
    def _extract_json(content: str) -> Dict[str, Any]:
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}") + 1
            if start >= 0 and end > start:
                try:
                    return json.loads(content[start:end])
                except json.JSONDecodeError as e:
                    return {"error": str(e), "raw_response": content}
            return {"error": "No JSON found", "raw_response": content}


_llm_client: Optional[LLMClient] = None


def get_llm_client(provider: Optional[str] = None, model: Optional[str] = None) -> LLMClient:
    global _llm_client
    if _llm_client is None or provider is not None or model is not None:
        _llm_client = LLMClient(provider=provider, model=model)
    return _llm_client
