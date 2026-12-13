# Testing and Validation

## Automated tests

Run from the repository root:

```bash
python -m unittest discover -s tests -v
```

The unit tests validate selected parsing/inspection behavior and missing-command handling. They are not a substitute for testing on a physical Linux laptop.

## Manual smoke test on Ubuntu

Install optional system utilities:

```bash
sudo apt update
sudo apt install -y util-linux pciutils dmidecode
```

Run without the LLM first:

```bash
python main.py --no-llm
```

Try `/hardware`, then ask about RAM, CPU, GPU and storage. Confirm unavailable fields are shown as unavailable rather than fabricated.

Then install/start Ollama and a compatible local model, and run:

```bash
python main.py --model llama3.1:8b
```

Ask a hardware question and inspect the answer. Follow up with a related question to check that conversational context is retained. Use `/reset` to clear it.

## Test matrix

| Environment | Expected result |
|---|---|
| Physical Ubuntu with `util-linux` and `pciutils` | CPU, storage and PCI display-device inspection should work where exposed |
| Ubuntu without `pciutils` | GPU result should report that `lspci` is unavailable |
| No Ollama service | CLI should fall back to deterministic inspection |
| Windows PowerShell | Project starts, but Linux-specific hardware sources are unavailable; this is not a supported host |
| WSL2 Ubuntu | Many Linux commands work, but firmware/GPU/device visibility can be partial |
| Restricted DMI permissions | Memory slot / motherboard details may be missing; assistant should not guess |

## Evidence to capture before submission

Capture terminal screenshots from a real Linux/WSL run if available. Clearly label WSL2 output as WSL2, not physical-laptop validation. Do not fabricate screenshots or claim tests that were not run.
