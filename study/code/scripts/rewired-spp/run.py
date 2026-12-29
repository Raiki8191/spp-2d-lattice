"""Compile in a new directory, record exact sources, monitor the fixed small pilot."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import time
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[2]


class MemoryCounters(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in (
            "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
            "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
            "PagefileUsage", "PeakPagefileUsage")]


def open_monitor(pid):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x0400 | 0x0010, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def memory_peak(handle):
    counters = MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    get_memory = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]
    if not get_memory(handle, ctypes.byref(counters), counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters.PeakWorkingSetSize


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=pathlib.Path, help="new directory within this repository")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT):
        parser.error("output must be inside this repository")
    output.mkdir(parents=True, exist_ok=False)
    sources = sorted((ROOT / "app/src/main/java/spp").glob("*.java"))
    sources += [ROOT / "scripts/rewired-spp/RewiredPilot.java"]
    provenance_files = sources + sorted((ROOT / "scripts/rewired-spp").glob("*.py"))
    record = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "git_status": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        "source_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in provenance_files},
        "java_version": subprocess.check_output(["java", "--version"], text=True),
        "conditions": {"L": [6, 10], "q": [0, .05, .3, 1], "C": [1, 2, "N"], "replicates": 3},
        "graph_pairing": "same graph_seed reused across C for each (L,q,replicate); independent trial seeds",
        "rewiring": "source fixed; vertex ascending; right then down; target ascending candidate list; empty candidates abort",
        "observation": "whole request; max integer largest-component loss; earliest tie; rc_star=r_after",
        "stop": "all edges removed or 2000000 requests; incomplete trial aborts campaign",
        "memory_measure": "Windows GetProcessMemoryInfo PeakWorkingSetSize, queried every 10ms and after exit; Java process only, includes JVM, excludes compiler/Python",
    }
    # Exact source snapshot supplements HEAD because the working tree has pre-existing changes.
    snapshot = output / "source"
    for p in provenance_files:
        dest = snapshot / p.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(p.read_bytes())
    (output / "provenance.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    classes = output / "classes"
    classes.mkdir()
    subprocess.run(["javac", "-encoding", "UTF-8", "--release", "21", "-d", str(classes), *map(str, sources)], cwd=ROOT, check=True)
    command = ["java", "-Xmx256m", "-cp", str(classes), "spp.RewiredPilot", str(output / "data")]
    start = time.perf_counter()
    rss = []
    with (output / "execution.log").open("x", encoding="utf-8") as log:
        process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        handle = open_monitor(process.pid)
        try:
            while process.poll() is None:
                rss.append(memory_peak(handle))
                time.sleep(.01)
            rss.append(memory_peak(handle))
        finally:
            close = ctypes.WinDLL("kernel32").CloseHandle
            close.argtypes = [wintypes.HANDLE]
            close(handle)
    record.update(command=command, elapsed_seconds=time.perf_counter()-start,
                  sampled_peak_rss_bytes=max(rss, default=0), rss_samples=len(rss), exit_code=process.returncode)
    (output / "performance.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    if process.returncode:
        raise RuntimeError(f"pilot failed; inspect {output / 'execution.log'}")
    print(json.dumps({k: record[k] for k in ["elapsed_seconds", "sampled_peak_rss_bytes", "rss_samples", "exit_code"]}))


if __name__ == "__main__":
    main()
