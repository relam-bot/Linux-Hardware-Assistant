# Linux Hardware Q&A Assistant

A command-line assistant that answers questions about the hardware of a Linux machine. It uses a local Ollama model for natural-language tool selection and explanation, while Python controls and executes a small set of read-only inspection functions.

> **Platform:** Linux is the target environment. Native Windows is not supported for hardware inspection. WSL2 Ubuntu can be used for development, but it may expose virtualized or incomplete GPU, storage and firmware information.

## Features

- Natural-language questions about CPU, memory, GPU, motherboard and storage.
- Ollama function/tool calling to select the required inspection function.
- Fixed allow-list of Python tools; no arbitrary shell execution.
- Read-only Linux commands and `/proc` / `/sys` inspection.
- Normalized JSON-compatible results.
- Bounded conversation history for follow-up questions.
- Deterministic fallback when Ollama is unavailable.
- Honest handling of missing commands, permissions and unknown hardware details.

## Architecture

```mermaid
flowchart TD
    U[User question] --> CLI[CLI and conversation history]
    CLI --> MODEL[Local Ollama model]
    MODEL -->|Structured tool request| VALIDATE[Python tool allow-list]
    VALIDATE --> CPU[CPU inspector]
    VALIDATE --> MEM[Memory inspector]
    VALIDATE --> DISK[Storage inspector]
    VALIDATE --> GPU[GPU inspector]
    VALIDATE --> BOARD[Motherboard inspector]
    CPU --> DATA[Normalized structured results]
    MEM --> DATA
    DISK --> DATA
    GPU --> DATA
    BOARD --> DATA
    DATA --> MODEL
    MODEL --> ANSWER[Plain-language answer]
    ANSWER --> U
```

See [design decisions](docs/DESIGN_NOTES.md), [request flow](docs/request-flow.mmd), and [interview preparation](docs/INTERVIEW_PREP.md).

## How the tool-calling boundary works

1. The model receives the user's question and declared tool schemas.
2. The model can request a named inspection function.
3. Python checks the name against `TOOL_FUNCTIONS`.
4. Only a known function runs; its command arguments are fixed in source code.
5. The inspector returns structured data or an explicit error.
6. Ollama uses that result to produce the final answer.

The model cannot provide a shell command. The code uses `subprocess.run` with argument arrays, `shell=False`, and a timeout. It never automatically invokes `sudo`.

## Requirements

- Linux laptop or desktop (Ubuntu/Debian instructions below).
- Python 3.10 or newer.
- `util-linux` for `lscpu` and `lsblk`.
- `pciutils` for `lspci`.
- Optional `dmidecode` for firmware memory information; permissions may limit access.
- Optional [Ollama](https://ollama.com/) and a tool-capable local chat model for natural-language answers.

No third-party Python packages are required; the application uses the Python standard library.

## Install on Ubuntu / Debian

```bash
sudo apt update
sudo apt install -y python3 python3-venv util-linux pciutils dmidecode
```

Clone or extract this repository, then from its root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python main.py --no-llm
```

The fallback mode lets you test inspection without Ollama. Try `/hardware`, then ask about RAM, CPU, GPU or storage.

## Enable local LLM tool calling

Install Ollama using its official instructions. Pull a model that supports tool calling:

```bash
ollama pull llama3.1:8b
```

Ensure the Ollama service is running, then start:

```bash
python main.py --model llama3.1:8b
```

The default Ollama endpoint is `http://localhost:11434`. To change it:

```bash
python main.py --ollama-url http://localhost:11434
```

If Ollama is unavailable, the CLI reports the problem and uses the deterministic inspection fallback for that question.

## CLI commands

| Command | Purpose |
|---|---|
| `/help` | Show available commands |
| `/hardware` | Print a structured snapshot from all inspectors |
| `/reset` | Clear conversation history |
| `/quit` | Exit |

Example questions:

- How much RAM is installed?
- What processor do I have?
- Is my SSD NVMe?
- Which graphics adapter is detected?
- What motherboard information is available?
- And what about the GPU?

## Windows users: use WSL2 for development

The project cannot inspect Windows hardware using Linux `/proc`, `/sys`, `lscpu`, `lsblk` and `lspci` interfaces. If you only have Windows, install Ubuntu under WSL2 and run the project there. WSL2 is not full hardware passthrough: CPU and memory information may be available, while DMI/motherboard, GPU and physical storage details may be incomplete. Do not present WSL2 output as proof of physical Linux hardware support.

## Tests

```bash
python -m unittest discover -s tests -v
```

See [testing notes](docs/TESTING.md) for manual validation and environment-specific expectations.

## Project structure

```text
linux-hardware-assistant/
├── hardware_assistant/
│   ├── __init__.py
│   ├── cli.py
│   ├── inspector.py
│   └── llm.py
├── tests/
│   └── test_inspector.py
├── docs/
│   ├── architecture.mmd
│   ├── request-flow.mmd
│   ├── DESIGN_NOTES.md
│   ├── TESTING.md
│   └── INTERVIEW_PREP.md
├── .gitignore
├── LICENSE
├── requirements.txt
├── main.py
└── README.md
```

## Limitations

- Designed for Linux; native Windows inspection is not implemented.
- WSL2 and containers may not expose physical hardware or firmware details.
- `dmidecode` may require elevated permissions; the application does not elevate itself.
- Maximum supported RAM, free slots and upgrade compatibility are not inferred from installed memory alone.
- `lspci` descriptions may be less detailed than vendor-specific utilities.
- The fallback is keyword-based and prints collected data; conversational explanations require Ollama.

## Further development

Potential improvements include additional distribution-specific parsers, a richer field provenance/status schema, broader hardware test fixtures, and an optional narrowly scoped DMI helper requiring explicit user consent.

## License

MIT. See [LICENSE](LICENSE).
