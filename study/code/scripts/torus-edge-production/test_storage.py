"""Run with Python on Windows (JDK 21 on PATH). Only temporary outputs are used."""
import csv
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager


HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent


@contextmanager
def hold_directory(directory):
    """Open a Windows directory without FILE_SHARE_DELETE to block its rename."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    handle = create(str(directory), 0x80000000, 3, None, 3, 0x02000000, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        close(handle)


def snapshot(directory):
    return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in directory.iterdir()}


@unittest.skipUnless(os.name == "nt", "requires Windows sharing modes")
class StorageTest(unittest.TestCase):
    def test_batch_recovery(self):
        with tempfile.TemporaryDirectory() as workspace:
            work = Path(workspace)
            sources = sorted((REPO / "app/src/main/java/spp").glob("*.java")) + sorted(HERE.glob("*.java"))
            subprocess.run(["javac", "--release", "21", "-encoding", "UTF-8", "-d", work, *sources],
                           check=True, timeout=120)
            parent = work / "app/out/pbc/torus-edge-cn-22000-v1/L=32"
            cmd = [sys.executable, HERE / "batch.py", work, "32"]

            def batch(count, expected):
                proc = subprocess.run([*cmd, str(count), "1"], cwd=work, capture_output=True,
                                      text=True, errors="replace", timeout=90)
                self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
                return proc

            batch(1, 0)
            dest = parent / "run-0000"
            original = snapshot(dest)
            partial = parent / "partial-0-complete"
            dest.rename(partial)
            with hold_directory(partial):
                proc = batch(2, 1)
                self.assertEqual(proc.stderr.count("retry "), 7, proc.stderr)
                self.assertIn("verified=1/2 failed=1", proc.stderr)
                self.assertFalse(dest.exists())
                self.assertEqual(original, snapshot(partial))
            logs = [next(csv.DictReader(p.read_text().splitlines())) for p in (parent / "batches").glob("*.csv")]
            self.assertCountEqual([row["exit_code"] for row in logs], ["0", "1"])
            other = snapshot(parent / "run-0001")

            # Release the lock only after observing the first failed move.
            with hold_directory(partial):
                proc = subprocess.Popen(["java", "-cp", work, "spp.TorusProduction", "32", "2", "1"],
                                        cwd=work, stderr=subprocess.PIPE, stdout=subprocess.PIPE,
                                        text=True, errors="replace")
                first = proc.stderr.readline()
            stdout, stderr = proc.communicate(timeout=60)
            self.assertIn("retry 1/7", first)
            self.assertEqual(proc.returncode, 0, stdout + stderr)
            self.assertEqual(original, snapshot(dest))
            self.assertEqual(other, snapshot(parent / "run-0001"))
            self.assertFalse(partial.exists())

            incomplete = parent / "partial-2-unfinished"
            incomplete.mkdir()
            (incomplete / "paths.bin").write_bytes(b"unfinished")
            before = snapshot(incomplete)
            batch(3, 0)
            self.assertEqual(before, snapshot(incomplete))
            self.assertTrue((parent / "run-0002/complete.sha256").is_file())

            # A bad finalized archive or a marked but corrupt partial must fail closed.
            (dest / "paths.bin").write_bytes(b"corrupt")
            corrupt = snapshot(dest)
            batch(2, 1)
            self.assertEqual(corrupt, snapshot(dest))
            dest.rename(partial)
            batch(2, 1)
            self.assertFalse(dest.exists())
            self.assertEqual(corrupt, snapshot(partial))
            self.assertEqual(other, snapshot(parent / "run-0001"))


if __name__ == "__main__":
    unittest.main()
