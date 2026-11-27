# -*- coding: utf-8 -*-
"""Portable launcher configuration paths and safe last-command export."""
import json
import os
import shlex
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Dict, List


def launcher_directory() -> str:
    override = os.environ.get("MCTB_CONFIG_DIR")
    if override:
        return os.path.abspath(os.path.expanduser(override))
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return str(Path(__file__).resolve().parent.parent)


def config_directory() -> str:
    return os.path.join(launcher_directory(), ".MCTB")


def ensure_config_directory() -> str:
    directory = config_directory()
    os.makedirs(directory, exist_ok=True)
    return directory


def save_json(path: str, data: dict):
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    temporary = path + f".{uuid.uuid4().hex}.tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def redact_launch_command(
    command: List[str], token_placeholder: str = "<ACCESS_TOKEN_REDACTED>"
) -> List[str]:
    result = list(command)
    for index, value in enumerate(result[:-1]):
        if value in ("--accessToken", "--access-token") and result[index + 1] != "0":
            result[index + 1] = token_placeholder
    return result


def save_last_launch(command: List[str], cwd: str, directory: str = None):
    directory = directory or ensure_config_directory()
    os.makedirs(directory, exist_ok=True)
    redacted = redact_launch_command(command, "%MCTB_ACCESS_TOKEN%")
    save_json(
        os.path.join(directory, "last_launch.json"),
        {"command": redact_launch_command(command, "<ACCESS_TOKEN_REDACTED>"),
         "working_directory": cwd},
    )
    if os.name == "nt":
        lines = [
            "@echo off",
            "setlocal",
            f"cd /d {subprocess.list2cmdline([cwd])}",
            subprocess.list2cmdline(redacted),
            "",
        ]
        filename = "last_launch.bat"
    else:
        shell_command = redact_launch_command(command, "${MCTB_ACCESS_TOKEN}")
        lines = [
            "#!/bin/sh",
            "cd " + shlex.quote(cwd),
            "exec " + " ".join(shlex.quote(arg) for arg in shell_command),
            "",
        ]
        filename = "last_launch.sh"
    with open(os.path.join(directory, filename), "w", encoding="utf-8", newline="\n") as file:
        file.write("\n".join(lines))
