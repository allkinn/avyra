from __future__ import annotations
import os
import time
from typing import Any
from urllib.parse import quote, urlencode, urlparse
import httpx
from backend.app.ai.domain import AIMessage, GenerationRequest, GenerationResult, ModelInfo, ProviderError

DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "deepseek": "https://api.deepseek.com",
    "ollama": os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/"),
}
PROVIDER_LABELS = {"openai": "OpenAI", "anthropic": "Anthropic · Claude", "gemini": "Google Gemini", "deepseek": "DeepSeek", "ollama": "Ollama"}

def validate_local_ollama_url(value: str | None) -> str:
    candidate = (value or DEFAULT_BASE_URLS["ollama"]).strip().rstrip("/")
    parsed = urlparse(candidate)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("URL Ollama lokal harus menggunakan http://localhost, 127.0.0.1, atau ::1.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("URL Ollama tidak boleh memuat kredensial, query, atau fragment.")
    return candidate

class ProviderAdapter:
    provider: str

    def _headers(self, api_key: str | None) -> dict[str, str]:
        raise NotImplementedError

    def _base(self, base_url: str | None) -> str:
        return (base_url or DEFAULT_BASE_URLS[self.provider]).rstrip("/")

    def _raise_status(self, response: httpx.Response) -> None:
        if response.is_success:
            return
        code = response.status_code
        if code in {401, 403}:
            message = "Autentikasi ditolak. Periksa API key dan akses model."
        elif code == 402:
            message = "Saldo atau billing provider tidak mencukupi. Periksa akun API."
        elif code == 404:
            message = "Endpoint atau model tidak ditemukan. Periksa model ID."
        elif code == 429:
            message = "Batas penggunaan provider tercapai. Periksa kuota atau billing."
        elif code >= 500:
            message = "Provider sedang mengalami gangguan."
        else:
            message = "Provider menolak permintaan. Periksa parameter dan kapabilitas model."
        raise ProviderError(f"{PROVIDER_LABELS[self.provider]} HTTP {code}: {message}", retryable=code == 429 or code >= 500)

    def _request(self, method: str, url: str, *, api_key: str | None, payload: dict | None = None, timeout: float = 30) -> dict:
        try:
            response = httpx.request(
                method, url, headers=self._headers(api_key), json=payload,
                timeout=httpx.Timeout(timeout, connect=5), follow_redirects=False,
            )
            self._raise_status(response)
            return response.json()
        except ProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise ProviderError(f"Koneksi ke {PROVIDER_LABELS[self.provider]} mengalami timeout.", retryable=True) from exc
        except httpx.RequestError as exc:
            raise ProviderError(f"Tidak dapat menghubungi {PROVIDER_LABELS[self.provider]}.", retryable=True) from exc
        except ValueError as exc:
            raise ProviderError(f"Respons {PROVIDER_LABELS[self.provider]} tidak valid.") from exc

    def list_models(self, api_key: str | None, base_url: str | None = None) -> list[ModelInfo]:
        raise NotImplementedError

    def generate(self, api_key: str | None, request: GenerationRequest, base_url: str | None = None) -> GenerationResult:
        raise NotImplementedError

    @staticmethod
    def _messages(messages: list[AIMessage]) -> list[dict[str, str]]:
        return [{"role": msg.role, "content": msg.content} for msg in messages]

class OpenAIAdapter(ProviderAdapter):
    provider = "openai"
    def _headers(self, api_key: str | None) -> dict[str, str]:
        if not api_key:
            raise ProviderError("OpenAI membutuhkan API key.")
        return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    def list_models(self, api_key: str | None, base_url: str | None = None) -> list[ModelInfo]:
        data = self._request("GET", f"{self._base(base_url)}/models", api_key=api_key)
        return [ModelInfo(x["id"], x["id"], {"text_input": True, "text_output": True, "streaming": False, "metadata_verified": False}) for x in data.get("data", []) if isinstance(x, dict) and isinstance(x.get("id"), str)]

    def generate(self, api_key: str | None, request: GenerationRequest, base_url: str | None = None) -> GenerationResult:
        messages = self._messages(request.messages)
        if request.system_instruction:
            messages.insert(0, {"role": "system", "content": request.system_instruction})
        body: dict[str, Any] = {"model": request.model_id, "input": messages, "max_output_tokens": request.max_output_tokens}
        if request.temperature is not None:
            body["temperature"] = request.temperature
        started = time.perf_counter()
        data = self._request("POST", f"{self._base(base_url)}/responses", api_key=api_key, payload=body, timeout=120)
        text = "".join(
            str(block.get("text", ""))
            for item in data.get("output", []) if item.get("type") == "message"
            for block in item.get("content", []) if block.get("type") == "output_text"
        )
        usage = data.get("usage") or {}
        return GenerationResult(text, self.provider, request.model_id, usage.get("input_tokens"), usage.get("output_tokens"), data.get("status"), int((time.perf_counter()-started)*1000), data.get("id"))

class AnthropicAdapter(ProviderAdapter):
    provider = "anthropic"
    def _headers(self, api_key: str | None) -> dict[str, str]:
        if not api_key:
            raise ProviderError("Anthropic membutuhkan API key.")
        return {"x-api-key": api_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}

    def list_models(self, api_key: str | None, base_url: str | None = None) -> list[ModelInfo]:
        result = []
        cursor = None
        seen = set()
        for _ in range(50):
            url = f"{self._base(base_url)}/models"
            if cursor:
                url += "?" + urlencode({"after_id": cursor})
            data = self._request("GET", url, api_key=api_key)
            for item in data.get("data", []):
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    result.append(ModelInfo(item["id"], item.get("display_name") or item["id"],
                        {"text_input": True, "text_output": True, "streaming": False, "metadata_verified": False},
                        item.get("max_input_tokens"), item.get("max_tokens")))
            if not data.get("has_more"):
                return result
            cursor = data.get("last_id")
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                raise ProviderError("Daftar model Anthropic tidak lengkap. Coba tes koneksi lagi.")
            seen.add(cursor)
        raise ProviderError("Daftar model Anthropic terlalu panjang. Coba lagi.")

    def generate(self, api_key: str | None, request: GenerationRequest, base_url: str | None = None) -> GenerationResult:
        body: dict[str, Any] = {"model": request.model_id, "max_tokens": request.max_output_tokens, "messages": self._messages(request.messages)}
        if request.system_instruction:
            body["system"] = request.system_instruction
        if request.temperature is not None:
            body["temperature"] = request.temperature
        started = time.perf_counter()
        data = self._request("POST", f"{self._base(base_url)}/messages", api_key=api_key, payload=body, timeout=120)
        text = "".join(str(x.get("text", "")) for x in data.get("content", []) if x.get("type") == "text")
        usage = data.get("usage") or {}
        return GenerationResult(text, self.provider, request.model_id, usage.get("input_tokens"), usage.get("output_tokens"), data.get("stop_reason"), int((time.perf_counter()-started)*1000), data.get("id"))

class GeminiAdapter(ProviderAdapter):
    provider = "gemini"
    def _headers(self, api_key: str | None) -> dict[str, str]:
        if not api_key:
            raise ProviderError("Gemini membutuhkan API key.")
        return {"x-goog-api-key": api_key, "Content-Type": "application/json"}

    def list_models(self, api_key: str | None, base_url: str | None = None) -> list[ModelInfo]:
        result = []
        cursor = None
        seen = set()
        for _ in range(50):
            url = f"{self._base(base_url)}/models"
            if cursor:
                url += "?" + urlencode({"pageToken": cursor})
            data = self._request("GET", url, api_key=api_key)
            for item in data.get("models", []):
                if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                    continue
                methods = item.get("supportedGenerationMethods", [])
                if "generateContent" not in methods:
                    continue
                name = item["name"].removeprefix("models/")
                result.append(ModelInfo(name, item.get("displayName") or name,
                    {"text_input": True, "text_output": True, "streaming": False,
                     "supported_methods": methods, "metadata_verified": False},
                    item.get("inputTokenLimit"), item.get("outputTokenLimit")))
            cursor = data.get("nextPageToken")
            if not cursor:
                return result
            if not isinstance(cursor, str) or cursor in seen:
                raise ProviderError("Daftar model Gemini tidak lengkap. Coba tes koneksi lagi.")
            seen.add(cursor)
        raise ProviderError("Daftar model Gemini terlalu panjang. Coba lagi.")

    def generate(self, api_key: str | None, request: GenerationRequest, base_url: str | None = None) -> GenerationResult:
        contents = [{"role": "model" if m.role == "assistant" else "user", "parts": [{"text": m.content}]} for m in request.messages]
        config: dict[str, Any] = {"maxOutputTokens": request.max_output_tokens}
        if request.temperature is not None:
            config["temperature"] = request.temperature
        body: dict[str, Any] = {"contents": contents, "generationConfig": config}
        if request.system_instruction:
            body["systemInstruction"] = {"parts": [{"text": request.system_instruction}]}
        started = time.perf_counter()
        model = quote(request.model_id.removeprefix("models/"), safe="")
        data = self._request("POST", f"{self._base(base_url)}/models/{model}:generateContent", api_key=api_key, payload=body, timeout=120)
        candidates = data.get("candidates") or []
        if not candidates:
            raise ProviderError("Gemini tidak mengembalikan jawaban. Periksa akses model atau filter konten, lalu coba lagi.")
        candidate = candidates[0]
        parts = (candidate.get("content") or {}).get("parts") or []
        text = "".join(str(part.get("text", "")) for part in parts if isinstance(part, dict) and not part.get("thought"))
        usage = data.get("usageMetadata") or {}
        output_tokens = usage.get("candidatesTokenCount")
        thoughts_tokens = usage.get("thoughtsTokenCount")
        if isinstance(thoughts_tokens, int):
            output_tokens = (output_tokens or 0) + thoughts_tokens
        return GenerationResult(text, self.provider, request.model_id, usage.get("promptTokenCount"),
            output_tokens, candidate.get("finishReason"),
            int((time.perf_counter()-started)*1000), data.get("responseId"))


class DeepSeekAdapter(ProviderAdapter):
    provider = "deepseek"

    def _headers(self, api_key: str | None) -> dict[str, str]:
        if not api_key:
            raise ProviderError("DeepSeek membutuhkan API key.")
        return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    def list_models(self, api_key: str | None, base_url: str | None = None) -> list[ModelInfo]:
        data = self._request("GET", f"{self._base(base_url)}/models", api_key=api_key)
        return [ModelInfo(item["id"], item.get("name") or item["id"],
            {"text_input": True, "text_output": True, "streaming": False, "metadata_verified": False},
            item.get("context_window"), item.get("max_output_tokens"))
            for item in data.get("data", []) if isinstance(item, dict) and isinstance(item.get("id"), str)]

    def generate(self, api_key: str | None, request: GenerationRequest, base_url: str | None = None) -> GenerationResult:
        messages = self._messages(request.messages)
        if request.system_instruction:
            messages.insert(0, {"role": "system", "content": request.system_instruction})
        body: dict[str, Any] = {"model": request.model_id, "messages": messages, "max_tokens": request.max_output_tokens, "stream": False}
        if request.temperature is not None:
            body["temperature"] = request.temperature
        started = time.perf_counter()
        data = self._request("POST", f"{self._base(base_url)}/chat/completions", api_key=api_key, payload=body, timeout=120)
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError("DeepSeek tidak mengembalikan jawaban. Coba lagi.")
        choice = choices[0]
        usage = data.get("usage") or {}
        return GenerationResult(str((choice.get("message") or {}).get("content") or ""), self.provider, request.model_id,
            usage.get("prompt_tokens"), usage.get("completion_tokens"), choice.get("finish_reason"),
            int((time.perf_counter()-started)*1000), data.get("id"))

class OllamaAdapter(ProviderAdapter):
    provider = "ollama"
    def _headers(self, api_key: str | None) -> dict[str, str]:
        return {"Content-Type": "application/json"}

    def list_models(self, api_key: str | None, base_url: str | None = None) -> list[ModelInfo]:
        base = validate_local_ollama_url(base_url)
        data = self._request("GET", f"{base}/api/tags", api_key=None)
        return [ModelInfo(x["name"], x.get("model") or x["name"], {"text_input": True, "text_output": True, "streaming": False, "metadata_verified": False}) for x in data.get("models", []) if isinstance(x, dict) and isinstance(x.get("name"), str)]

    def generate(self, api_key: str | None, request: GenerationRequest, base_url: str | None = None) -> GenerationResult:
        base = validate_local_ollama_url(base_url)
        messages = self._messages(request.messages)
        if request.system_instruction:
            messages.insert(0, {"role": "system", "content": request.system_instruction})
        options: dict[str, Any] = {"num_predict": request.max_output_tokens}
        if request.temperature is not None:
            options["temperature"] = request.temperature
        started = time.perf_counter()
        data = self._request("POST", f"{base}/api/chat", api_key=None, payload={"model": request.model_id, "messages": messages, "stream": False, "options": options}, timeout=180)
        msg = data.get("message") or {}
        return GenerationResult(str(msg.get("content", "")), self.provider, request.model_id, data.get("prompt_eval_count"), data.get("eval_count"), data.get("done_reason"), int((time.perf_counter()-started)*1000), None)

ADAPTERS: dict[str, ProviderAdapter] = {
    "openai": OpenAIAdapter(), "anthropic": AnthropicAdapter(),
    "gemini": GeminiAdapter(), "deepseek": DeepSeekAdapter(), "ollama": OllamaAdapter(),
}

def get_adapter(provider: str) -> ProviderAdapter:
    try:
        return ADAPTERS[provider]
    except KeyError as exc:
        raise ProviderError("Provider belum didukung AVYRA.") from exc

def managed_key_configured(provider: str) -> bool:
    names = {"openai": "AVYRA_OPENAI_API_KEY", "anthropic": "AVYRA_ANTHROPIC_API_KEY", "gemini": "AVYRA_GEMINI_API_KEY", "deepseek": "AVYRA_DEEPSEEK_API_KEY"}
    name = names.get(provider)
    return bool(name and os.getenv(name, "").strip())
