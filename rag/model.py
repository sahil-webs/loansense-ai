"""Talk to the free AI model, which runs on this computer in Ollama."""
import os

import requests

OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
MODEL = os.environ.get("LOANSENSE_MODEL", "qwen3.5:4b")


class ModelFailed(Exception):
    """The model could not be used, or what it wrote could not be trusted."""


def chat(messages: list[dict], **options) -> dict:
    """Send the conversation and return the model's next message.

    Options: format (a JSON form to fill in) or tools (functions the model may ask for).
    """
    try:
        response = requests.post(f"{OLLAMA}/api/chat", timeout=150, json={
            "model": MODEL,
            "messages": messages,
            "think": False,
            "stream": False,
            # temperature 0: the same question gets the same answer.
            "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 300},
        } | options)
    except requests.Timeout as error:
        raise ModelFailed("The AI model took too long.") from error
    except requests.RequestException as error:
        raise ModelFailed("Ollama is not running, so the AI wrote nothing.") from error
    if response.status_code == 404:
        raise ModelFailed(f"The AI model is missing. Run: ollama pull {MODEL}")
    try:
        response.raise_for_status()
        return response.json()["message"]
    except (requests.RequestException, KeyError) as error:
        raise ModelFailed("The AI model returned an error.") from error
