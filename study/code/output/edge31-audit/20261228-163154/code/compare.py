from stats import *
from PIL import Image
def plot(b,out,sizes):
 rec=[];dists=[]
 for q,g in b.groupby('q'):
    fig,axs=plt.subplots(4,2,figsize=(11,13),layout='constrained')
    for i,(prefix,side,title) in enumerate([('e','m','Edge before'),('e','p','Edge after'),('r','m','Request before'),('r','p','Request after'),('inv','m','Reverse'),('rnd','m','Shuffle')]):
        for j,var in enumerate('PS'):
            col=prefix+'_'+var+side
            values=[g.loc[g.L==l,col].values for l in sizes]
            sign=1 if j==0 else -1
            exp=-sign*slope(sizes,[math.fsum(x)/len(x) for x in values])
            rec.append(dict(q=q,event=title,var=var,exponent=exp))
            z=[x*(l*l)**(sign*exp) for l,x in zip(sizes,values)]
            for u,v in itertools.combinations(range(4),2):
                x,y=z[u],z[v];ks,w=dist(x,y,np.ones((1,len(x))),np.ones((1,len(y))))
                dists.append(dict(q=q,event=title,var=var,L=sizes[u],K=sizes[v],KS=ks[0],relativeW=w[0]/((x.mean()+y.mean())/2)))
            if i>=4:continue
            ax=axs[i,j];edges=np.linspace(min(map(min,z)),max(map(max,z)),31)
            for x,l,color,ls in zip(z,sizes,['#212121','#8e2c89','#e95012','#1379a0'],['-',(0,(3,1)),(0,(1,1)),(0,(4,1,1,1))]):
                y=np.histogram(x,edges)[0]/len(x)/np.diff(edges)
                ax.stairs(y,edges,label=f'L={l}',color=color,ls=ls,lw=1.2)
            ax.set_title(f'{title}   |   {var}   '+('β' if not j else 'γ')+f'/ν̄ = {exp:.4f}')
            ax.set_xlabel('scaled '+var);ax.set_ylabel('density')
    fig.suptitle(f'q = {q:g}     |     '+ '      '.join('L='+str(l) for l in sizes),fontsize=16)
    axs[0,1].legend(loc='lower center',bbox_to_anchor=(.5,1.12),ncol=4,frameon=False)
    fig.savefig(out/f'comparison_{q:g}.png',dpi=200);plt.close(fig)
 dump(out/'comparison_exponents.csv',rec);dump(out/'comparison_distances.csv',dists)
def pack(out):
 target=O/('audit_'+out.name+'.zip')
 files=[p for p in O.rglob('*') if p.is_file() and p.relative_to(O).parts[0] in ['code','small','events',out.name] and '__pycache__' not in p.parts]
 files.extend(p for p in O.glob('*') if p.suffix in ['.csv','.md','.png','.txt','.log'] and p.name not in ['replay.csv','error.log','replay.log'])
 files+=[O/'hashes.json',*list((O/'image_check/PNG').glob('*.png'))]
 for p in files:
    if p.suffix=='.png':
        with Image.open(p) as im:im.verify()
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
    for p in files:z.write(p,p.relative_to(O))
 with zipfile.ZipFile(target) as z:assert z.testzip() is None
 print(target,len(files),sha(target))
