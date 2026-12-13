"""Ollama local-model integration with a strict tool allow-list."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .inspector import TOOL_DEFINITIONS, TOOL_FUNCTIONS


SYSTEM_PROMPT = """You are a careful Linux hardware assistant.
Answer only from inspection results returned by the available tools.
If information is absent, say it is unavailable; never guess a hardware specification.
Use tools before answering factual hardware questions. For follow-up questions,
reuse conversation context only when it contains relevant verified tool results;
otherwise inspect again.
Never ask the user to run arbitrary shell commands. Tools are read-only.
Do not claim a motherboard's maximum RAM capacity, free RAM slots, upgrade limits,
or exact SSD interface unless the inspection data explicitly establishes it.
Explain technical terms briefly and answer in plain language.
"""


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, model: str = "llama3.1:8b", base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url.rstrip("/")

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            self.base_url + "/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise OllamaError(
                "Cannot reach Ollama. Start it with 'ollama serve' and ensure the model is installed."
            ) from exc
        except (TimeoutError, json.JSONDecodeError) as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc

    def chat(self, messages: list[dict[str, Any]]) -> str:
        conversation = [{"role": "system", "content": SYSTEM_PROMPT}, *messages]
        # Limit the loop to prevent a malformed model from repeatedly calling tools.
        for _ in range(5):
            result = self._post({
                "model": self.model,
                "messages": conversation,
                "tools": TOOL_DEFINITIONS,
                "stream": False,
            })
            message = result.get("message", {})
            tool_calls = message.get("tool_calls", [])
            if not tool_calls:
                return message.get("content", "").strip() or "I could not produce an answer from the available data."

            conversation.append(message)
            for call in tool_calls:
                function = call.get("function", {})
                name = function.get("name")
                arguments = function.get("arguments") or {}
                # Crucial: never execute a model-supplied command. Only fixed functions.
                if name not in TOOL_FUNCTIONS:
                    output = {"error": f"Tool '{name}' is not allowed"}
                else:
                    try:
                        output = TOOL_FUNCTIONS[name]()
                    except Exception as exc:  # Return tool failure, do not crash the chat.
                        output = {"error": f"Inspection failed: {type(exc).__name__}: {exc}"}
                conversation.append({
                    "role": "tool",
                    "content": json.dumps(output, ensure_ascii=False),
                })
        raise OllamaError("The model exceeded the maximum number of tool-calling rounds.")
