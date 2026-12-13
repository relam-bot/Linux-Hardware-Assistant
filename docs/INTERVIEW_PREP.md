# Interview Explanation and Defence

## 60-second project explanation

I built a Linux Hardware Q&A Assistant that accepts natural-language questions about a machine and gathers the relevant hardware facts through inspection tools. A local Ollama model receives a set of tool definitions and can request CPU, memory, storage, GPU, motherboard or full-system inspection. Python validates the requested tool against a fixed allow-list and executes fixed read-only probes. The results are normalized into structured dictionaries and sent back to the model so it can explain them in plain language. If Ollama is unavailable, a deterministic fallback still runs basic inspection. The main design priority was preventing the model from inventing hardware facts or executing arbitrary shell commands.

## Questions you should be ready for

### Why use tool calling instead of asking the model to answer from its knowledge?
Hardware details are specific to the current machine and can change. The model's training data cannot know the user's live hardware configuration. Tool calling retrieves current local evidence before the model explains it.

### Does the LLM execute Linux commands?
No. It requests one of the declared functions. Python maps the function name through a fixed dictionary and invokes the implementation. There is no generic shell-execution tool.

### How do you prevent command injection?
The commands and their arguments are fixed in Python. The user's text and model output are never concatenated into a shell command. `subprocess.run` uses an argument list with `shell=False`, plus a timeout.

### Why use Ollama?
It provides a local model endpoint, avoiding a dependency on a hosted inference API for the default setup. The trade-off is that the user must install Ollama, download a model and have enough local compute.

### Why normalize command output?
Raw output formats differ and are awkward to test. Normalized dictionaries provide stable keys, explicit missing values and a clear interface between inspection and answer generation.

### What happens if a command is missing?
The inspector returns a structured error or unavailable field. It does not install packages automatically or invent the missing value.

### Why not automatically use sudo for `dmidecode`?
Automatic privilege escalation is surprising and unsafe. The prototype avoids requesting credentials. If privileged inspection were required in production, I would design a separate narrowly scoped helper with explicit user consent.

### Can the assistant tell the user how much RAM they can add?
Only if the available data establishes the board limit and slot layout. Installed RAM alone is insufficient. This prototype intentionally avoids claiming a maximum capacity or free slot count without evidence.

### Does WSL2 prove that the program works on a physical Linux laptop?
No. WSL2 is useful for exercising Linux commands and the application flow, but it virtualizes hardware and may hide or alter firmware, GPU and storage details. Physical Linux validation is still needed for full hardware coverage.

### What would you improve next?
Add more parser fixtures from multiple distributions, improve device identification using stable sysfs paths, add a clearer per-field provenance/status model, test multiple Ollama models, and build an optional privilege-separated DMI helper with explicit consent.

## Honest implementation note

The project is a prototype. Unit tests validate selected behavior; they do not establish compatibility with every Linux distribution or laptop. Be clear about which environment you personally tested and which features are limited by permissions or virtualization.
