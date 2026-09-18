import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from app.core.config import settings


class LLMService:
    """
    Service responsible for communicating with the local LLM.
    """

    def __init__(self):
        self.base_url = settings.OLLAMA_URL
        self.model = settings.OLLAMA_MODEL

    def generate(self, prompt: str) -> str:
        """
        Generate a response using the configured Ollama model.
        """

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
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
            with urlopen(request, timeout=120) as response:
                data = json.loads(
                    response.read().decode("utf-8")
                )

        except URLError as exc:
            raise RuntimeError(
                "Could not connect to Ollama."
            ) from exc

        answer = data.get("response")

        if not answer:
            raise RuntimeError(
                "Ollama returned an empty response."
            )

        return answer.strip()