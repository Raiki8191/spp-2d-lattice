from verify_all import *
def main():
 assert json.loads((R/'validation.json').read_text())['errors']==0
 t=pd.read_csv(F/'trials.csv',low_memory=False,float_precision='round_trip').query('cap==64 and primary')
 rng=np.random.default_rng(271228)
 stats=[];fits=[]
 for q,g in t.groupby('q'):
    units={}
    for l,h in g.groupby('L'):
        cols=['Pm','Pp','Sm','Sp','J','tc']
        x=h[cols] if not q else h.groupby('graph')[cols].mean()
        z=x.values
        v=[z.mean(0,keepdims=True)]
        for _ in range(40):v.append(rng.multinomial(len(z),np.full(len(z),1/len(z)),250)@z/len(z))
        units[l]=np.vstack(v)
        r=dict(q=q,L=l,n=len(h),structures=h.graph.nunique())
        for k,y in zip(cols,units[l].T):
            r[k]=y[0];r[k+'_lo'],r[k+'_hi']=np.quantile(y[1:],[.025,.975])
        stats.append(r)
    for ls in [[32,64,128,256],[32,64,128,256,512],[32,64,128,256,512,1024],[64,128,256,512,1024],[128,256,512,1024],[256,512,1024],[512,1024]]:
        x=np.log(np.square(ls));x-=x.mean()
        y=np.stack([units[l] for l in ls],axis=1)
        z=np.einsum('ijk,j->ik',np.log(y),x)/(x@x)*[-1,-1,1,1,-1,1]
        for k,v in zip(['beta_m','beta_p','gamma_m','gamma_p','alpha','theta_tc','hyper_m','hyper_p','alpha_minus_beta'],[*z.T,2*z[:,0]+z[:,2],2*z[:,1]+z[:,3],z[:,4]-z[:,0]]):
            a,b=np.quantile(v[1:],[.025,.975])
            assert a<=v[0]<=b,(q,ls,k,v[0],a,b)
            fits.append([q,ls[0],ls[-1],len(ls),k,v[0],a,b])
 s=pd.DataFrame(stats);s.to_csv(R/'jump.csv',index=False)
 f=pd.DataFrame(fits,columns='q Lmin Lmax sizes metric estimate low high'.split());f.to_csv(R/'exponents.csv',index=False)
 print(s.query('L>=256 and q in [0.05,0.0525,0.08]')[['q','L','J','J_lo','J_hi']])
 print(f.query('Lmin==256 and Lmax==1024 and q in [0.05,0.0525,0.08] and metric in ["beta_m","gamma_m","alpha"]'))
 p=pd.read_csv(F/'points.csv').query('cap==64 and L>=512 and ell>=8').copy()
 p['reach_flag']=np.select([p.reach>=.9,p.reach>=.25],['**','*'],default='')
 p.to_csv(R/'DW.csv',index=False)
 lines=['# 64始点での距離別有効次元','各セルは D_W。* は平均到達率（平均体積 / 平均成分サイズ）25%以上、** は90%以上。記述用の警告であり転移判定には使わない。0.000 は丸めを含む。正確な値と点別95%区間は DW.csv。']
 for (l,state),v in p.groupby(['L','state']):
    lines+=['',f'## L={l}　'+('A 張り替え完了後' if state=='A' else 'B 辺単位の最大低下直前'),'','|q|標本数|8|16|32|64|128|','|---:|---:|---:|---:|---:|---:|---:|']
    for q,h in v.groupby('q'):
        assert len(h)==5
        lines.append(f'|{q:g}|{int(h.n.iloc[0])}|'+''.join(f'{r.DW:.3f}{r.reach_flag}|' for r in h.sort_values('ell').itertuples()))
 (R/'DW.md').write_text('\n'.join(lines),encoding='utf8')
 u=t.groupby(['L','q','origin']).size().unstack(fill_value=0).reset_index()
 u['planned_new']=u.apply(lambda r:200 if r.L==1024 else (1000-r.edgeplus if r.L==512 else 0),axis=1)
 u['shortfall']=u.planned_new-u.edge27
 assert len(u)==114 and not u.shortfall.any()
 u.to_csv(R/'progress.csv',index=False)
if __name__=='__main__':main()
