"""Sandbox command construction for trusted offline workers."""

import sys

from pathlib import Path


class SandboxError(RuntimeError):

    pass


def build_worker_command(
    worker: Path,
    mode: str = "process"
) -> list[str]:

    worker = Path(worker).resolve()

    if mode == "process":

        return [
            sys.executable,
            "-I",
            "-S",
            str(worker)
        ]

    if mode != "bubblewrap":

        raise SandboxError("Unknown isolation mode")

    bwrap = Path("/usr/bin/bwrap")

    if not bwrap.is_file():

        raise SandboxError("Bubblewrap is unavailable")

    executable = Path(
        getattr(sys, "_base_executable", sys.executable)
    ).resolve()

    if not executable.is_relative_to(Path("/usr")):

        raise SandboxError(
            "Unsupported Python executable location"
        )

    command = [
        str(bwrap),

        "--unshare-all",
        "--unshare-user",
        "--unshare-net",

        "--die-with-parent",
        "--new-session",

        "--cap-drop", "ALL",

        "--clearenv",
        "--setenv", "LANG", "C.UTF-8",

        "--ro-bind", "/usr", "/usr",

        "--proc", "/proc",
        "--dev", "/dev",

        "--tmpfs", "/tmp",

        "--ro-bind", str(worker), "/worker.py",

        "--chdir", "/tmp",
    ]

    for library_path in ("/lib", "/lib64"):

        if Path(library_path).exists():

            command.extend([
                "--ro-bind",
                library_path,
                library_path
            ])

    command.extend([
        "--",
        str(executable),
        "-I",
        "-S",
        "/worker.py"
    ])

    return command
