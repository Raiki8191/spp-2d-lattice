from pathlib import Path
import sys,os,zipfile,json,hashlib,subprocess
D=Path('output/edge28-watts/20261227-224359')
S=Path('scripts/edge28')
E=Path('output/edge27-volume/20261227-010649')
F=E/'final-6274f55'
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
if __name__=='__main__':
 sys.path.insert(0,str(E/'review27'))
 import verify_all as v
 with zipfile.ZipFile(E/'edge27-98800-review.zip') as z:
    assert not z.testzip()
    for key in ['curves.csv.gz','growth.csv','counts.csv','bench.csv','methods.md','code/analysis27.py','review27/validation.json']:
        src=Path('scripts/edge27/analysis27.py') if key.startswith('code/') else (E if key.startswith('review') else F)/key
        assert src.read_bytes()==z.read(key)
 v.R=D
 v.check()
 assert json.loads((D/'validation.json').read_text())==json.loads((E/'review27/validation.json').read_text())
 print('verified')

