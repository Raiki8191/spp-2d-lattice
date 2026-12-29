from make import O,Q,W,U,L,status,rows,key,prepare
import csv,os,sys,time,math,zipfile,datetime
out=O/'theory'
def verify(test):
    curves,counts=prepare(test)
    for folder,is7 in [(Q/('preview' if test else 'aggregated'),False),(W,True)]:
        seen=set()
        for x in rows(folder/('curves64.csv.gz' if is7 else 'curves.csv.gz')):
            if float(x['q']) not in [u/100 for u in U] or (float(x['q'])==.07)!=is7:continue
            k=key(x);u,l,st=k;r=int(x['r']);a=float(x['A'])
            if r==0:v=0
            v+=a
            assert math.isclose(float(x['V']),v,rel_tol=1e-10)
            if r:assert math.isclose(r*a/v,float(x['DW']),rel_tol=1e-9,abs_tol=1e-12),(k,r)
            if u==0 and st=='A':
                exact=1 if r in (0,l) else 2*l-2 if r==l//2 else max(0,4*min(r,l-r))
                assert a==exact,(k,r,a,exact)
                if r>l:seen.add(l)
        if not is7:assert seen==set(L)
    print('torus and D checks passed',flush=True)
    return curves,counts

def render(test):
    curves,counts=verify(test)
    import matplotlib as mpl
    mpl.use('Agg')
    import matplotlib.pyplot as plt
    from PIL import Image
    import numpy as np
    mpl.rcParams.update({'font.family':'Meiryo','font.size':12,'axes.labelsize':14,'axes.titlesize':15,'xtick.direction':'in','ytick.direction':'in','axes.linewidth':.9,'path.simplify':False})
    root=out/('test' if test else 'staging')
    review=out/('samples' if test else 'review')
    review.mkdir(exist_ok=True,parents=True)
    for mode in ['F3','D']:
        folder=root/mode
        folder.mkdir(exist_ok=True,parents=True)
        for u in ([0,5,100] if test else U):
            fig,axs=plt.subplots(1,2,figsize=(13.8,6.25))
            fig.subplots_adjust(left=.079,right=.983,top=.8,bottom=.27,wspace=.245)
            fig.suptitle(f'q = {u/100:.2f}',fontsize=19,y=.986)
            for ax,st,title in zip(axs,'AB',['張り替え直後・SPP開始前','辺単位の最大ジャンプ直前']):
                ax.set_title(title,pad=12)
                if mode=='F3':ax.set_yscale('log')
                else:ax.set_xscale('log')
                xmax=0
                for l,c in zip(L,['#34476b','#007ac0','#00875d','#db5319','#953db1','#ac8100']):
                    a=np.array(curves[u,l,st]);r=np.arange(1,len(a))
                    y=a[1:] if mode=='F3' else r*a[1:]/a.cumsum()[1:]
                    ax.plot(r,y,color=c,lw=1.4,label=f'L={l}')
                    xmax=max(xmax,r[-1])
                if mode=='F3':
                    ax.set(xlim=(-.018*xmax,1.035*xmax),xlabel='距離 r',ylabel='平均頂点数 A(r)')
                    ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(6,integer=True))
                    lo,hi=ax.get_ylim()
                    ax.set_ylim(lo,max(hi,min(4.45*xmax,hi*1.55)))
                    r=np.arange(1,xmax+1)
                    y=4*r
                    label='正方格子 A(r)=4r'
                else:
                    ax.set(xlim=(1,1.08*xmax),xlabel='距離 r',ylabel='有効次元 D(r)')
                    ax.set_ylim(0,max(2.22,ax.get_ylim()[1]))
                    r=np.geomspace(1,xmax,1200)
                    y=4*r*r/(2*r*r+2*r+1)
                    label='正方格子 D(r)=4r²/(2r²+2r+1)'
                ax.plot(r,y,color='black',ls=(0,(3,1.65)),lw=1.65,label=label+'（無限格子の参考線）',zorder=3)
                if mode=='D':ax.axhline(2,color='#888888',ls=(0,(1,1.65)),lw=1.6,label='漸近値 D=2',zorder=1)
            h,labels=axs[0].get_legend_handles_labels()
            for start,end,height in [(0,6,.072),(6,None,.004)]:
                fig.legend(h[start:end],labels[start:end],loc='lower center',ncol=6,frameon=False,bbox_to_anchor=(.5,height),fontsize=12,handlelength=2.6,columnspacing=1.55)
            name=f'{mode}_q{u/100:.2f}.png'
            fig.savefig(folder/name,dpi=320)
            plt.close(fig)
            with Image.open(folder/name) as im:
                assert min(im.info['dpi'])>=300
                im.thumbnail((1180,550));im.save(review/name)
    if test:return
    with (root/'counts.csv').open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.writer(h);w.writerow(['q','L','初期グラフ数','既存SPP履歴数','edge29追加履歴数','使用SPP履歴数','BFS始点数','出典']);w.writerows(counts)
    (out/'ready').write_text(str(sum(x[5] for x in counts)))

def publish():
    assert status()['stage']=='complete' and (out/'ready').exists()
    root=out/'staging'
    for mode in ['F3','D']:
        names=[f'{mode}_q{u/100:.2f}.png' for u in U]
        with zipfile.ZipFile(root/(mode+'.zip'),'w',zipfile.ZIP_DEFLATED) as z:
            for n in names:z.write(root/mode/n,n)
        with zipfile.ZipFile(root/(mode+'.zip')) as z:
            assert z.namelist()==names and z.testzip() is None
    root.rename(O/'final')
if __name__=='__main__':
    action=sys.argv[1]
    if action=='sample':render(True)
    if action=='publish':publish()
    if action=='wait':
        print('waiting for edge29 and previous staging',os.getpid(),flush=True)
        while status()['stage'] in ('running','analysis') or (status()['stage']=='complete' and not (O/'ready').exists()):
            if time.time()>datetime.datetime.fromisoformat(status()['deadline']).timestamp()+600:break
            time.sleep(10)
        assert status()['stage']=='complete'
        if not (out/'ready').exists() and not (O/'final').exists():render(False)
