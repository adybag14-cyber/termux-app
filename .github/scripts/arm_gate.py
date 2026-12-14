"""Probe Linux ARM32 execution and require both native ARMv7 artifacts."""
import errno
import os
import platform
from pathlib import Path
import subprocess
import sys
import tempfile


def require_arm_elf(data):
    # EI_CLASS=ELFCLASS32, EI_DATA=LSB, e_machine=EM_ARM.
    if len(data) < 20 or data[:6] != b"\x7fELF\x01\x01" or data[18:20] != b"\x28\x00":
        raise ValueError("Expected a 32-bit ARM little-endian executable")


def build_probe(folder):
    # A static, dependency-free program. No Docker policy changes or registration
    # of emulators, and no downloads even if the Go toolchain defaults to auto.
    folder = Path(folder)
    source = folder / "check.go"
    source.write_text("package main\nfunc main() {}\n", encoding="ascii")
    binary = folder / "check"
    env = dict(os.environ, GOOS="linux", GOARCH="arm", GOARM="7", CGO_ENABLED="0",
               GOTOOLCHAIN="local", GOENV="off", GO111MODULE="off", GOPROXY="off",
               GOWORK="off", GOCACHE=str(folder / "cache"))
    subprocess.run(["go", "build", "-trimpath", "-o", str(binary), str(source)],
                   env=env, check=True, timeout=120)
    with binary.open("rb") as stream:
        require_arm_elf(stream.read(20))
    return binary


def can_execute(binary):
    try:
        subprocess.run([str(binary)], check=True, timeout=10)
    except OSError as exc:
        if exc.errno != errno.ENOEXEC:
            raise
        return False
    return True


def probe():
    if sys.platform != "linux" or platform.machine() not in {"arm64", "aarch64"}:
        raise RuntimeError("ARMv7 images require a Linux ARM64 host with ARM32 support")
    for handler in Path("/proc/sys/fs/binfmt_misc").glob("qemu-arm*"):
        if handler.read_text().startswith("enabled"):
            raise RuntimeError("Expected native execution, not an ARM emulation handler")
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
        compatible = can_execute(build_probe(folder))
    if not compatible:
        print("::warning::Linux rejected the ARMv7 probe with ENOEXEC. No artifact built on this host.")
    else:
        print("Executed a static ARMv7 ELF on this Linux ARM64 runner.")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        print("compatible=" + str(compatible).lower(), file=stream)


def verify(manager, primary, replacement):
    # A second host is legal only after a *successful* compatibility check
    # which reported ENOEXEC. Build, smoke and upload failures must stay red.
    if primary == ("success", "false", ""):
        result, supported, artifact = replacement
    else:
        if replacement != ("skipped", "", ""):
            raise RuntimeError(f"{manager}: unexpected extra ARMv7 attempt")
        result, supported, artifact = primary
    if (result, supported) != ("success", "true") or not artifact.isdecimal() or int(artifact) < 1:
        raise RuntimeError(f"{manager}: missing successful native ARMv7 build, smoke test or upload")
    print(f"{manager}: verified native ARMv7 artifact {artifact}")
    return artifact


def gate():
    def receipt(name):
        return tuple(os.environ[f"{name}_{field}"] for field in ("RESULT", "SUPPORTED", "ARTIFACT"))

    ids = {
        verify(manager, receipt(manager), receipt(manager + "_RETRY"))
        for manager in ("APT", "PACMAN")
    }
    if len(ids) != 2:
        raise RuntimeError("Expected distinct APT and Pacman artifacts")


if __name__ == "__main__":
    if sys.argv[1:] == ["probe"]:
        probe()
    elif sys.argv[1:] == ["verify"]:
        gate()
    elif sys.argv[1:] == ["elf"]:
        require_arm_elf(sys.stdin.buffer.read())
    else:
        raise SystemExit("usage: arm_gate.py probe|verify|elf")
