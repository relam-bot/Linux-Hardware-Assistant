"""Interactive command-line interface."""
from __future__ import annotations

import argparse
import json
import os

from .inspector import (
    get_cpu_info, get_gpu_info, get_memory_info, get_motherboard_info,
    get_storage_info, get_system_summary,
)
from .llm import OllamaClient, OllamaError


HELP = """Commands:
  /help       Show this help
  /hardware   Print a structured hardware snapshot
  /reset      Clear conversation context
  /quit       Exit
"""


def fallback_answer(question: str) -> str:
    """Small deterministic fallback when Ollama is unavailable.

    This is deliberately not presented as an LLM; it routes a few common
    questions to the same safe inspection functions.
    """
    q = question.lower()
    if any(x in q for x in ("ram", "memory")):
        data = get_memory_info()
    elif any(x in q for x in ("ssd", "disk", "storage", "nvme")):
        data = get_storage_info()
    elif any(x in q for x in ("gpu", "graphics", "graphic card")):
        data = get_gpu_info()
    elif any(x in q for x in ("cpu", "processor", "core", "thread")):
        data = get_cpu_info()
    elif any(x in q for x in ("motherboard", "mainboard")):
        data = get_motherboard_info()
    else:
        data = get_system_summary()
    return (
        "Ollama is unavailable, so I used the basic inspection fallback. "
        "Here is the collected data (not an LLM-generated explanation):\n"
        + json.dumps(data, indent=2, ensure_ascii=False)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask questions about your Linux laptop hardware.")
    parser.add_argument("--model", default=os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
                        help="Installed Ollama model (default: llama3.1:8b)")
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_URL", "http://localhost:11434"),
                        help="Ollama base URL")
    parser.add_argument("--no-llm", action="store_true", help="Use deterministic inspection fallback only")
    args = parser.parse_args()

    client = None if args.no_llm else OllamaClient(model=args.model, base_url=args.ollama_url)
    messages = []
    print("\nLinux Hardware Assistant")
    print("Ask about your CPU, RAM, GPU, motherboard or storage. Type /help for commands.")
    print(f"Model: {'inspection fallback only' if client is None else args.model}\n")

    while True:
        try:
            question = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if not question:
            continue
        command = question.lower()
        if command in {"/quit", "/exit"}:
            print("Goodbye.")
            break
        if command == "/help":
            print(HELP)
            continue
        if command == "/reset":
            messages.clear()
            print("Conversation context cleared.")
            continue
        if command == "/hardware":
            print(json.dumps(get_system_summary(), indent=2, ensure_ascii=False))
            continue

        if client is None:
            print("\nAssistant> " + fallback_answer(question) + "\n")
            continue

        messages.append({"role": "user", "content": question})
        try:
            answer = client.chat(messages)
            messages.append({"role": "assistant", "content": answer})
            # Keep the prompt bounded for long interactive sessions.
            if len(messages) > 16:
                messages = messages[-16:]
            print("\nAssistant> " + answer + "\n")
        except OllamaError as exc:
            print(f"\nAssistant> {exc}")
            print("Using the safe inspection fallback for this question.")
            print(fallback_answer(question) + "\n")


if __name__ == "__main__":
    main()
