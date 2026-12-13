# Design Notes and Technical Decisions

## Goal
Build a local CLI assistant that answers hardware questions using evidence collected from the host OS. The model interprets the question and explains results; Python owns access to the machine.

## Request lifecycle
1. The CLI receives a natural-language question.
2. Ollama receives the question, bounded conversation history, and JSON tool definitions.
3. The model may request a named inspection function.
4. Python checks the requested name against `TOOL_FUNCTIONS`. Unknown names are rejected.
5. The selected function runs fixed read-only commands or reads known `/proc` and `/sys` files.
6. The inspector parses output into JSON-compatible dictionaries.
7. The result is returned to Ollama as a tool message; the model writes a plain-language answer.

## Why these choices?

| Decision | Reason | Trade-off |
|---|---|---|
| CLI interface | Small, easy to run and demonstrate; assignment permits CLI | No graphical interface |
| Ollama | Local inference without sending prompts to a hosted model | Requires Ollama, a downloaded model and sufficient RAM/VRAM |
| Function/tool calling | Lets the model choose which facts it needs | Model tool-call quality varies by model |
| Python allow-list | Application, not the model, controls what can execute | New inspection capability requires an explicit code change |
| `subprocess.run` with argument lists and `shell=False` | Avoids shell interpretation and command injection through shell syntax | Still requires careful review of every fixed command |
| Timeouts | Prevent a system utility from hanging the CLI indefinitely | Slow systems may return a timeout |
| `/proc` and `/sys` | Standard Linux kernel interfaces; useful without parsing human-formatted output | Some fields vary by kernel, hardware and permissions |
| JSON normalization | Predictable fields simplify testing and LLM grounding | A parser must handle missing or changed fields |
| No automatic `sudo` | Avoids privilege escalation and surprise password prompts | Some firmware/DMI information remains unavailable |
| Deterministic fallback | Basic inspection still works if Ollama is offline | Fallback prints structured data rather than a conversational answer |

## Security boundary

- The model never receives a generic `run_command(command)` tool.
- Tool names must exist in the fixed `TOOL_FUNCTIONS` dictionary.
- Command argument arrays are authored in source code; model arguments are not used to construct shell commands.
- `shell=False`, command timeouts and read-only probes reduce risk.
- System files are opened in read mode only.
- `dmidecode` is optional and is never automatically run through `sudo`.
- Do not add write operations, package installation, firmware changes or arbitrary user-provided paths to the tool set.

## Accuracy policy

The system distinguishes between observed facts and unavailable facts. For example, seeing 16 GB installed does not reveal the motherboard's maximum RAM capacity or the number of empty slots. DMI values can be missing or incorrect. The assistant is instructed not to fill these gaps with guesses.

## Privacy

The default Ollama endpoint is loopback (`localhost`). With a local model, prompts and inspected data remain on the machine, subject to the user's local Ollama setup. The application does not intentionally upload hardware data to a hosted API. If the endpoint is changed to a remote server, the user should treat the selected hardware fields and conversation as data being transmitted to that server.

## Known limitations

- Designed for Linux; native Windows execution will not expose Linux `/proc`, `/sys`, `lscpu`, `lsblk` or `lspci` data.
- WSL2 is useful for development but may expose virtualized or incomplete firmware, GPU and storage information.
- `dmidecode` often needs elevated permissions and may be blocked in containers/WSL.
- The fallback uses keyword routing, not LLM reasoning.
- This prototype does not determine upgrade compatibility or manufacturer maximum specifications.
