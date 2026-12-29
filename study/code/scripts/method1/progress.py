"""Read-only progress and lane-specific ETA based on completed trials."""
from pathlib import Path
import csv, time, statistics
root=Path('app/out/method1-production-20261126')
heavy=root/'L=512/q=1/C=262144'
def main():
    done=list(root.glob('L=*/q=*/C=*/run-*/verified'))
    h=list(heavy.glob('run-*/verified'))
    print('completed',len(done),'heavy',len(h))
    if h:
        seconds=[float(next(csv.DictReader((f.parent/'result.csv').open()))['seconds']) for f in h]
        print('heavy mean seconds',statistics.mean(seconds),'heavy remaining hours at four workers', (100-len(h))*statistics.mean(seconds)/14400)
    print('partial directories',len(list(root.glob('L=*/q=*/C=*/partial-*'))))
if __name__=='__main__':main()
