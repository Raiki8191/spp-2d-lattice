"""Read-only validation of a locally verified edge38 report. No job launching here."""
from pathlib import Path
import zipfile

RUN38 = "20261229-0226"
SIZES = (64, 128, 256, 512, 1024)
Q100 = (0, 1, 2, 3, 4, 5, 6, 7, 10, 100)
TARGETS = {(L, q): 100 for L in SIZES for q in Q100}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify38(report, base=Path(".")):
    """Read normalized results from the local probe. No progress-only success."""
    state = report.get("edge38")
    if state in ("waiting", "running", "analyzing", "packaging", "verifying"):
        return False
    check(state == "complete", f"edge38 status is not usable: {state!r}")
    proof = report["proof38"]
    check(proof["run"] == RUN38, "edge38 run mismatch")
    for field in ("all_sizes_final", "all_jobs_exited_ok", "production_only",
                  "plan_ids_equal", "analysis_ok", "figures_ok", "artifacts_ok"):
        check(proof.get(field) is True, "edge38 check failed: " + field)
    for field, wanted in (("unique_histories", 5000), ("remaining", 0),
                          ("duplicates", 0), ("errors", 0), ("active_workers", 0)):
        value = proof.get(field)
        check(type(value) is int and value == wanted, f"edge38 {field}: {value!r}")
    found = {}
    for entry in proof["counts"]:
        values = [entry[k] for k in ("L", "q100", "n")]
        check(all(type(i) is int for i in values), "bad count format")
        L, q, n = values
        check((L, q) not in found, "duplicate L and q")
        found[L, q] = n
    check(found == TARGETS, "expected 50 conditions x 100")
    # Archive names must come from the actual final release configuration,
    # expressed relative to the target run, never a staging or test directory.
    root = (Path(base) / "output" / "edge38" / RUN38).resolve(strict=True)
    files = proof["final_zips"]
    check(isinstance(files, list) and files, "missing final archive list")
    seen = set()
    for name in files:
        f = (root / name).resolve(strict=True)
        check(root in f.parents and f.is_file() and f.suffix.lower()==".zip",
              "final archive outside run or not ZIP")
        check(f not in seen and f.name.lower() not in
              {"professor_l512.zip", "l512_analysis.zip"}, "not a distinct all-size ZIP")
        seen.add(f)
        with zipfile.ZipFile(f) as z:
            check(any(not i.is_dir() and i.file_size > 0 for i in z.infolist())
                  and z.testzip() is None, "empty or corrupt final ZIP")
    return True
