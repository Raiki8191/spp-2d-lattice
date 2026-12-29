"""Small Windows integration suite. Outputs are isolated in the temporary directory."""
import tempfile,subprocess,json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import launch

def test():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);classes=root/"classes";classes.mkdir()
        subprocess.run(["javac","-encoding","UTF-8","-d",classes,*launch.SOURCES,launch.ROOT/"output/method1-q-detail-pilot-v1/DetailPilot.java",launch.HERE/"ComparePilot.java"],check=True)
        subprocess.run(["java","-cp",classes,"spp.ComparePilot",root],check=True)
        args=SimpleNamespace(output=root,workers=1,dry_run=False)
        cfg=dict(name="tiny",L=8,q=.05,C=2,graphs=2,trials=3,seed=15)
        real_sleep=launch.time.sleep
        def interrupt(n):
            if list((root/"tiny").glob("g*/complete.json")):raise KeyboardInterrupt
            real_sleep(n)
        try:
            with patch.object(launch.time,"sleep",interrupt):launch.run(cfg,args,classes)
        except KeyboardInterrupt:pass
        saved={p:p.stat().st_mtime_ns for p in (root/"tiny").glob("g*/complete.json")}
        assert 0<len(saved)<6
        args.workers=2;launch.run(cfg,args,classes)
        assert all(p.stat().st_mtime_ns==v for p,v in saved.items())
        args.output=root/"reference";args.output.mkdir();args.workers=1;launch.run(cfg,args,classes)
        for f in (root/"tiny").glob("g*/*"):
            if f.name in launch.FILES:assert f.read_bytes()==(args.output/"tiny"/f.parent.name/f.name).read_bytes()
        try:launch.inspect(root/"tiny",dict(cfg,C=1))
        except ValueError:pass
        else:raise AssertionError("mismatched conditions accepted")
        cmd=["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",launch.HERE/"run.ps1","-Plan",launch.HERE/"sample.csv","-Output",root/"batch","-Workers","2"]
        subprocess.run(cmd+["-DryRun"],check=True);assert not (root/"batch").exists()
        subprocess.run(cmd,check=True);assert len(list((root/"batch").glob("*/*/complete.json")))==12
        print("PASS: pilot equivalence, interruption/resume, replay, parallelism, protection, CSV and dry run")
if __name__=="__main__":test()
