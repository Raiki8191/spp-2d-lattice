from compute import *
p=read(out/'pairs.csv');w=read(out/'width.csv');u=read(out/'used.csv');h=read(out/'hist.csv')
keys=['q','side','var'];v=['KS','Wrel','W']
s=p.groupby(keys+['mode'])[v].mean().reset_index()
s.to_csv(out/'means.csv',index=False)
def get(mode,minimum,focus=None):
 a=p[(p['mode']==mode)&(p.L1>=minimum)]
 if focus:a=a[a.L2==focus]
 return a.groupby(keys)[v].mean().add_prefix(mode+str(minimum)+('_test' if focus else '')+'_')
a=pd.concat([get(x,l) for x,l in [('raw',128),('A',32),('B',128),('C',256),('D',32),('A',128),('A',256),('B',256),('D',128),('H',128),('ER',128),('B',512),('D',512)]]+[get('D',32,1024)],axis=1).reset_index()
a.to_csv(out/'comparison.csv',index=False)
m=[]
for k,f in h[h['mode']=='B'].groupby(keys+['bins']):
 t=f.pivot(index='L',columns='left',values='count').values
 t=t/t.sum(1)[:,None]
 tv=np.mean([abs(x-y).sum()/2 for x,y in itertools.combinations(t,2)])
 m.append([*k,tv])
pd.DataFrame(m,columns=keys+['bins','mean_TV']).to_csv(out/'bin_sensitivity.csv',index=False)
b=a.merge(w,on=keys)
b.to_json(out/'deck.json',orient='records')
print(a.groupby('q')[['raw128_KS','A32_KS','B128_KS','C256_KS','D32_test_KS','B512_KS','B128_Wrel','H128_KS','ER128_KS']].mean().round(4).to_string())
print(a.groupby(['side','var'])[['raw128_KS','B128_KS','B128_Wrel','B512_KS']].mean().round(4))
print(b[(b.difference_lo>0)|(b.difference_hi<0)][keys+['difference','difference_lo','difference_hi']])
print(a[['q','side','var','B512_KS','D512_KS']].sort_values('B512_KS').tail(6))
print(a[['raw128_KS','A32_KS','A128_KS','B128_KS','C256_KS','B256_KS','raw128_Wrel','B128_Wrel']].mean())
print((a.B128_KS<a.raw128_KS).sum(),(a.B128_Wrel<a.raw128_Wrel).sum())
