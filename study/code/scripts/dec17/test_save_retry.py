"""Windows-only fault injection on a fresh, tiny campaign. No production paths."""
import ctypes
import json
import shutil
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import uuid
import launch as l

def records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=l.BASE/("retry-test-"+uuid.uuid4().hex)
        cls.root.mkdir()
        cls.rows=l.prepare(cls.root,True)
        print(cls.root,flush=True)

    def setUp(self):
        self.base=self.root/self._testMethodName
        shutil.copytree(self.root/"classes",self.base/"classes")
        self.x=self.rows[0]
        self.dest=l.result(self.base,self.x)
        self.log=self.base/"save-events.jsonl"
        self.progress=self.base/"progress.log"

    def test_real_windows_share_lock(self):
        original=Path.rename
        held=[]
        def move(src,dest):
            if dest==self.dest and not held:
                held.append(src.open("rb"))
            return original(src,dest)
        sleep=l.time.sleep
        def release(seconds):
            held[0].close()
            sleep(seconds)
        try:
            with patch.object(Path,"rename",move),patch.object(l.time,"sleep",release),patch.object(l,"invoke",wraps=l.invoke) as java:
                l.campaign(self.base,[self.x],1)
                self.assertEqual(java.call_count,2)
        finally:
            for f in held:f.close()
        events=records(self.log)
        self.assertEqual([e["status"] for e in events],["retry","recovered"])
        self.assertIn(events[0]["winerror"],(5,32,33))
        self.assertEqual(events[-1]["waited_seconds"],1)
        self.assertEqual(records(self.progress)[-1]["completed"],1)

    def test_graph_and_post_move_recovery(self):
        original=Path.rename
        failures=[5,32,33]
        def move(src,dest):
            if dest.name=="initial" and failures:
                raise ctypes.WinError(failures.pop(0))
            result=original(src,dest)
            if dest==self.dest:raise ctypes.WinError(5)
            return result
        with patch.object(Path,"rename",move),patch.object(l.time,"sleep") as delay,patch.object(l,"invoke",wraps=l.invoke) as java:
            l.campaign(self.base,[self.x],1)
            self.assertEqual(java.call_count,2)
            self.assertEqual([c.args[0] for c in delay.call_args_list],[1,2,4,1])
        self.assertEqual(len([e for e in records(self.log) if e["status"]=="recovered"]),2)
        self.assertEqual(records(self.progress)[-1]["completed"],1)

    def test_limit_drain_resume(self):
        original=Path.rename
        calls=[]
        def move(src,dest):
            if dest==self.dest:
                calls.append(src)
                raise ctypes.WinError(5)
            return original(src,dest)
        rows=self.rows[:3]
        with patch.object(Path,"rename",move),patch.object(l.time,"sleep") as delay,patch.object(l,"invoke",wraps=l.invoke) as java:
            with self.assertRaises(OSError):l.campaign(self.base,rows,1)
            self.assertEqual(java.call_count,2)
            self.assertEqual([c.args[0] for c in delay.call_args_list],[1,2,4,8,15,30,60])
        self.assertEqual(len(calls),8)
        self.assertEqual(len(set(calls)),1)
        self.assertTrue(calls[0].exists())
        self.assertTrue((calls[0].parent/"ready.json").exists())
        self.assertFalse(self.dest.exists())
        last=records(self.log)[-1]
        self.assertEqual((last["status"],last["retries"],last["waited_seconds"]),("failed",7,120))
        self.assertEqual((last["graph_id"],last["run_id"]),(0,0))
        self.assertEqual(records(self.progress)[-1]["state"],"failed")
        self.assertEqual(records(self.progress)[-1]["completed"],0)
        with patch.object(l,"invoke",wraps=l.invoke) as java:
            l.campaign(self.base,rows,2)
            self.assertNotIn(0,[c.args[2]["run_id"] for c in java.call_args_list])
        self.assertEqual(records(self.progress)[-1]["completed"],3)
        digest=l.sha(self.dest)
        with patch.object(l,"invoke",side_effect=AssertionError("duplicate SPP")):
            l.campaign(self.base,rows,2)
            l.execute(self.base,self.x,{0:threading.Lock()})
        self.assertEqual(l.sha(self.dest),digest)
        self.assertEqual(len(list(self.base.glob("runs/*/*.zip"))),3)

    def test_existing_target_race(self):
        original=Path.rename
        def move(src,dest):
            if dest==self.dest:
                shutil.copyfile(src,dest)
                raise FileExistsError()
            return original(src,dest)
        with patch.object(Path,"rename",move):
            l.campaign(self.base,[self.x],1)
        self.assertEqual(records(self.progress)[-1]["completed"],1)
        self.assertEqual(l.scan(self.base,[self.x]),[])
        before=l.sha(self.dest)
        candidate=self.base/"other"
        candidate.write_bytes(b"conflict")
        def validate_existing(p):
            l.require(l.sha(p)==l.sha(candidate),"conflict")
        with patch.object(l.time,"sleep") as delay,self.assertRaises(ValueError):
            l.publish(self.base,self.x,candidate,self.dest,validate_existing)
        delay.assert_not_called()
        self.assertEqual(l.sha(self.dest),before)
        self.assertTrue(candidate.exists())

    def test_wrong_seed_hash_corruption_and_disk_full(self):
        l.campaign(self.base,[self.x],1)
        before=l.sha(self.dest)
        with patch.object(l.time,"sleep") as delay:
            for wrong in (dict(self.x,spp_seed=1),dict(self.x,graph_seed=1)):
                with self.assertRaises(ValueError):l.scan(self.base,[wrong])
            with self.assertRaises(OSError):
                l.save_io(self.base,self.x,"disk full",lambda:(_ for _ in ()).throw(ctypes.WinError(112)))
            with self.assertRaises(AssertionError):
                l.save_io(self.base,self.x,"calculation",lambda:(_ for _ in ()).throw(AssertionError()))
            self.assertEqual(l.sha(self.dest),before)
            self.dest.rename(self.dest.with_suffix(".original"))
            self.dest.write_bytes(b"bad zip fixture")
            with self.assertRaises(l.zipfile.BadZipFile):l.scan(self.base,[self.x])
            delay.assert_not_called()
        self.assertEqual(self.dest.read_bytes(),b"bad zip fixture")

    def test_parallel_drain(self):
        original=Path.rename
        def move(src,dest):
            if dest==self.dest:raise ctypes.WinError(32)
            return original(src,dest)
        with patch.object(Path,"rename",move),patch.object(l.time,"sleep"),self.assertRaises(OSError):
            l.campaign(self.base,self.rows[:2],2)
        last=records(self.progress)[-1]
        self.assertEqual((last["state"],last["completed"],last["active"]),("failed",1,[]))
        self.assertEqual(l.scan(self.base,self.rows[:2]),[self.x])

    def test_graph_limit_and_resume(self):
        original=Path.rename
        def move(src,dest):
            if dest.name=="initial":raise ctypes.WinError(5)
            return original(src,dest)
        with patch.object(Path,"rename",move),patch.object(l.time,"sleep"),self.assertRaises(OSError):
            l.campaign(self.base,[self.x],1)
        pending=self.dest.parent/"pending-initial"
        before=l.sha(pending/"graph.bin")
        self.assertTrue((pending/"manifest.json").exists())
        with patch.object(l,"invoke",wraps=l.invoke) as java:
            l.campaign(self.base,[self.x],1)
            self.assertEqual(java.call_count,1)
            self.assertEqual(java.call_args.args[3],self.x["spp_seed"])
        self.assertEqual(l.sha(self.dest.parent/"initial/graph.bin"),before)

    def test_staged_hash_mismatch(self):
        original=Path.rename
        def move(src,dest):
            if dest==self.dest:raise ctypes.WinError(32)
            return original(src,dest)
        with patch.object(Path,"rename",move),patch.object(l.time,"sleep"),self.assertRaises(OSError):
            l.campaign(self.base,[self.x],1)
        manifest=self.dest.parent/"pending-0/ready.json"
        data=json.loads(manifest.read_text())
        data["files"]["P.bin"]="0"*64
        manifest.write_text(json.dumps(data))
        with patch.object(l,"invoke") as java,patch.object(l.time,"sleep") as delay,self.assertRaises(ValueError):
            l.campaign(self.base,[self.x],1)
        delay.assert_not_called()
        java.assert_not_called()
        self.assertFalse(self.dest.exists())
        self.assertEqual(records(self.progress)[-1]["completed"],0)

if __name__=="__main__":
    unittest.main(verbosity=2)
