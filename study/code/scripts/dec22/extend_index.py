from design import BASE
import pandas as pd
bad=set(pd.read_csv(BASE/'unavailable.csv').id)
for stage in ['repeats','extra']:
 lines=[r for r in (BASE/(stage+'.tsv')).read_text().splitlines() if int(r.split()[0]) not in bad]
 lines.sort(key=lambda r:int(r.split()[2]))
 with (BASE/('all_'+stage+'.tsv')).open('x') as f:f.write('\n'.join(lines)+'\n')
 print(stage,len(lines))
