import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from app.core.config import settings
from app.core.profiler import profile, logger


class LLMService:
    """
    Service responsible for communicating
    with the local LLM.
    """

    def __init__(self):
        self.base_url = settings.OLLAMA_URL
        self.model = settings.OLLAMA_MODEL
        self.last_usage = {}

    def generate(
        self,
        prompt: str,
        json_mode: bool = False,
        *,
        schema: dict | None = None,
        max_tokens: int | None = None,
        timeout: int = 120,
    ) -> str:

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "30m",
        }

        if max_tokens is not None:
            payload["options"] = {"num_predict": max_tokens}
        if schema is not None:
            payload["format"] = schema
            payload["options"] = {"temperature": 0, "num_predict": max_tokens or 768}
        elif json_mode:
            payload["format"] = "json"
            payload["options"] = {
                "temperature": 0,
                "num_predict": 256,
            }

        request = Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with profile("llm.generate"):
                with urlopen(request, timeout=timeout) as response:
                    data = json.loads(response.read().decode("utf-8"))

        except URLError as exc:
            raise RuntimeError("Could not connect to Ollama.") from exc

        # Ollama inference metrics
        total_duration = data.get("total_duration", 0) or 0

        load_duration = data.get("load_duration", 0) or 0

        prompt_eval_duration = data.get("prompt_eval_duration", 0) or 0

        eval_duration = data.get("eval_duration", 0) or 0

        prompt_tokens = data.get("prompt_eval_count", 0) or 0

        generated_tokens = data.get("eval_count", 0) or 0

        self.last_usage = {
            "load_ms": round(load_duration / 1e6, 2),
            "prompt_ms": round(prompt_eval_duration / 1e6, 2),
            "generation_ms": round(eval_duration / 1e6, 2),
            "prompt_tokens": data.get("prompt_eval_count"),
            "generated_tokens": data.get("eval_count"),
        }

        tokens_per_second = (
            generated_tokens * 1e9 / eval_duration if eval_duration > 0 else 0
        )

        logger.info(
            "[LLM] model=%s | total=%.2f ms | "
            "load=%.2f ms | prompt_eval=%.2f ms | "
            "generation=%.2f ms | "
            "prompt_tokens=%s | generated_tokens=%s | "
            "speed=%.2f tokens/sec",
            self.model,
            total_duration / 1e6,
            load_duration / 1e6,
            prompt_eval_duration / 1e6,
            eval_duration / 1e6,
            prompt_tokens,
            generated_tokens,
            tokens_per_second,
        )

        answer = data.get("response")

        if not answer:
            raise RuntimeError("Ollama returned an empty response.")

        return answer.strip()
