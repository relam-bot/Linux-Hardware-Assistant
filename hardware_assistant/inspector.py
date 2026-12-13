"""Safe, read-only Linux hardware inspection.

Only fixed, allow-listed commands are executed. No shell=True, user-provided
command strings, writes, package installation, or arbitrary command execution.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from typing import Any


COMMAND_TIMEOUT_SECONDS = 8


def _run_allowed(command: list[str]) -> tuple[int, str, str]:
    """Run one fixed command if its executable exists."""
    if not command:
        return 127, "", "Empty command"
    executable = shutil.which(command[0])
    if executable is None:
        return 127, "", f"Required command '{command[0]}' is not installed"
    try:
        completed = subprocess.run(
            [executable, *command[1:]],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
            shell=False,
        )
        return completed.returncode, completed.stdout, completed.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", f"{command[0]} timed out"
    except OSError as exc:
        return 1, "", str(exc)


def _read_text(path: str) -> str | None:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read().strip()
    except (OSError, PermissionError):
        return None


def get_cpu_info() -> dict[str, Any]:
    """Return CPU details from lscpu and /proc/cpuinfo."""
    rc, stdout, err = _run_allowed(["lscpu", "--json"])
    if rc == 0:
        try:
            rows = json.loads(stdout).get("lscpu", [])
            values = {row.get("field", "").rstrip(":"): row.get("data", "") for row in rows}
            return {
                "model": values.get("Model name"),
                "architecture": values.get("Architecture"),
                "logical_cpus": _to_int(values.get("CPU(s)")),
                "cores_per_socket": _to_int(values.get("Core(s) per socket")),
                "sockets": _to_int(values.get("Socket(s)")),
                "threads_per_core": _to_int(values.get("Thread(s) per core")),
                "max_mhz": _to_float(values.get("CPU max MHz")),
                "min_mhz": _to_float(values.get("CPU min MHz")),
                "source": "lscpu",
            }
        except (ValueError, TypeError, AttributeError):
            pass

    cpuinfo = _read_text("/proc/cpuinfo") or ""
    model = next((line.split(":", 1)[1].strip() for line in cpuinfo.splitlines()
                  if line.lower().startswith(("model name", "hardware")) and ":" in line), None)
    processors = sum(1 for line in cpuinfo.splitlines() if line.startswith("processor"))
    return {
        "model": model,
        "architecture": platform.machine(),
        "logical_cpus": processors or None,
        "source": "/proc/cpuinfo fallback",
        "warning": err or "Some CPU fields are unavailable",
    }


def _to_int(value: Any) -> int | None:
    try:
        return int(str(value).replace(",", "").split()[0])
    except (ValueError, TypeError, IndexError):
        return None


def _to_float(value: Any) -> float | None:
    try:
        return float(str(value).replace(",", "").split()[0])
    except (ValueError, TypeError, IndexError):
        return None


def get_memory_info() -> dict[str, Any]:
    """Return installed/available memory; DMI slot data is optional."""
    meminfo = _read_text("/proc/meminfo") or ""
    fields: dict[str, int] = {}
    for line in meminfo.splitlines():
        if ":" not in line:
            continue
        key, raw = line.split(":", 1)
        parts = raw.strip().split()
        if parts and parts[0].isdigit():
            fields[key] = int(parts[0]) * 1024  # /proc/meminfo values are kB

    total = fields.get("MemTotal")
    available = fields.get("MemAvailable")
    result: dict[str, Any] = {
        "total_bytes": total,
        "available_bytes": available,
        "used_bytes_estimate": (total - available) if total is not None and available is not None else None,
        "swap_total_bytes": fields.get("SwapTotal"),
        "swap_free_bytes": fields.get("SwapFree"),
        "source": "/proc/meminfo",
    }

    # dmidecode is optional and often requires elevated privileges.
    rc, stdout, err = _run_allowed(["dmidecode", "--type", "memory"])
    if rc == 0:
        devices = []
        current = {}
        for line in stdout.splitlines():
            stripped = line.strip()
            if stripped == "Memory Device":
                if current:
                    devices.append(current)
                current = {}
            elif ":" in stripped and current is not None:
                key, value = stripped.split(":", 1)
                if key in {"Size", "Locator", "Bank Locator", "Type", "Speed", "Configured Memory Speed"}:
                    current[key] = value.strip()
        if current:
            devices.append(current)
        result["memory_devices"] = devices
        result["dmi_source"] = "dmidecode"
    else:
        result["memory_devices"] = None
        result["dmi_note"] = (
            "Slot and module details are unavailable. dmidecode may be missing "
            "or require root privileges; installed RAM above is still read from /proc/meminfo."
        )
    return result


def _walk_block_devices(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    flattened = []
    for node in nodes:
        name = node.get("name")
        path = f"/dev/{name}" if name else None
        tran = node.get("tran")
        is_nvme = bool(name and name.startswith("nvme")) or str(tran).lower() == "nvme"
        flattened.append({
            "name": name,
            "path": path,
            "type": node.get("type"),
            "size": node.get("size"),
            "model": node.get("model"),
            "transport": tran,
            "is_nvme": is_nvme,
            "filesystem": node.get("fstype"),
            "mountpoints": node.get("mountpoints") or ([node["mountpoint"]] if node.get("mountpoint") else []),
            "children": _walk_block_devices(node.get("children", [])),
        })
    return flattened


def get_storage_info() -> dict[str, Any]:
    """Return block-device details from lsblk JSON output."""
    rc, stdout, err = _run_allowed([
        "lsblk", "--json", "--bytes", "-o",
        "NAME,SIZE,TYPE,ROTA,TRAN,MODEL,FSTYPE,MOUNTPOINTS"
    ])
    if rc != 0:
        return {"devices": [], "error": err or "lsblk could not inspect storage"}
    try:
        payload = json.loads(stdout)
        return {"devices": _walk_block_devices(payload.get("blockdevices", [])), "source": "lsblk"}
    except (ValueError, TypeError):
        return {"devices": [], "error": "Could not parse lsblk JSON output"}


def get_gpu_info() -> dict[str, Any]:
    """Return display adapters from lspci; no driver changes are made."""
    rc, stdout, err = _run_allowed(["lspci", "-mm"])
    if rc != 0:
        return {"gpus": [], "error": err or "lspci could not inspect PCI devices"}
    gpus = []
    for line in stdout.splitlines():
        lower = line.lower()
        if any(token in lower for token in ("vga compatible controller", "3d controller", "display controller")):
            # lspci -mm uses quoted fields; preserve the original line as evidence.
            gpus.append({"description": line.strip()})
    return {"gpus": gpus, "source": "lspci"}


def get_motherboard_info() -> dict[str, Any]:
    """Return board vendor/model when exposed by DMI."""
    vendor = _read_text("/sys/devices/virtual/dmi/id/board_vendor")
    name = _read_text("/sys/devices/virtual/dmi/id/board_name")
    version = _read_text("/sys/devices/virtual/dmi/id/board_version")
    product = _read_text("/sys/devices/virtual/dmi/id/product_name")
    return {
        "manufacturer": vendor,
        "model": name,
        "board_version": version,
        "system_product": product,
        "source": "/sys/devices/virtual/dmi/id",
        "note": None if vendor or name else "DMI board information is not exposed on this system",
    }


def get_system_summary() -> dict[str, Any]:
    """Collect a compact snapshot from the individual read-only inspectors."""
    return {
        "hostname": platform.node(),
        "operating_system": platform.platform(),
        "kernel": platform.release(),
        "cpu": get_cpu_info(),
        "memory": get_memory_info(),
        "storage": get_storage_info(),
        "gpu": get_gpu_info(),
        "motherboard": get_motherboard_info(),
    }


TOOL_FUNCTIONS = {
    "get_cpu_info": get_cpu_info,
    "get_memory_info": get_memory_info,
    "get_storage_info": get_storage_info,
    "get_gpu_info": get_gpu_info,
    "get_motherboard_info": get_motherboard_info,
    "get_system_summary": get_system_summary,
}

TOOL_DEFINITIONS = [
    {"type": "function", "function": {"name": "get_cpu_info", "description": "Inspect CPU model, architecture, core and thread counts, and frequency when available.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "get_memory_info", "description": "Inspect installed and available RAM, swap, and optional DIMM/slot details. Maximum motherboard RAM capacity is not guaranteed to be available.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "get_storage_info", "description": "Inspect disks and partitions, sizes, models, transport, filesystems, mountpoints, and whether a device appears to be NVMe.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "get_gpu_info", "description": "Inspect display adapters using PCI device information.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "get_motherboard_info", "description": "Inspect motherboard vendor and model from Linux DMI sysfs data.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "get_system_summary", "description": "Collect a broad read-only summary of CPU, memory, storage, GPU, motherboard, OS and kernel.", "parameters": {"type": "object", "properties": {}, "required": []}}},
]
