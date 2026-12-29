"""Analyze verified, balanced request-level archives only."""
import csv, io, zipfile, uuid
import numpy as np
import pandas as pd
from launch import result, require

def describe_distances(h):
    """One row per run. Quantiles use the inverse empirical CDF."""
    values={}
    d=np.arange(h.shape[1],dtype=float)
    for label,bins in zip("initial initial_gcc before before_gcc after after_gcc jump".split(),h):
        total=bins.sum()
        if total:
            mean=bins@d/total
            sd=np.sqrt(bins@((d-mean)**2)/total)
            quantiles=bins.cumsum().searchsorted(np.array([.25,.5,.75])*total)
            stats=[mean,sd,*quantiles]
        else:
            stats=[np.nan]*5
        for key,v in zip(("mean","sd","q25","median","q75"),stats):
            values[f"d_{label}_{key}"]=v
    return values

def summarize(base,rows,*,output_root=None):
    out=(output_root if output_root is not None else base)/("analysis-"+uuid.uuid4().hex)
    out.mkdir()
    rng=np.random.default_rng(12172026)
    records=[];summary=[];curves=[];graphs=[];distances=[];coverage=[]
    for q,l in sorted({(x["q"],x["L"]) for x in rows}):
        subset=[x for x in rows if x["q"]==q and x["L"]==l]
        groups=sorted({x["graph_id"] for x in subset})
        reps=len(subset)//len(groups)
        data=[];gc=[];gh=[]
        for gid in groups:
            jobs=[x for x in subset if x["graph_id"]==gid]
            require(len(jobs)==reps,gid)
            curve=np.zeros((2,4097))
            hist=np.zeros((7,jobs[0]["L"]+1),dtype=np.int64)
            for x in jobs:
                with zipfile.ZipFile(result(base,x)) as z:
                    row,=csv.DictReader(io.StringIO(z.read("stats.csv").decode()))
                    row["ell_before"]=row["ell_before_"+str(min(64,int(row["G_before"])))]
                    bins=np.frombuffer(z.read("hist.bin"),">i4").reshape(hist.shape)
                    data.append(dict(x,**row,**describe_distances(bins)))
                    curve[0]+=np.frombuffer(z.read("P.bin"),">f8")
                    curve[1]+=np.frombuffer(z.read("curve.bin"),">f8")
                    hist+=bins
            gc.append(curve/reps);gh.append(hist)
        df=pd.DataFrame(data).replace("NA",np.nan)
        df=df.apply(lambda col: col if col.name=="q" else pd.to_numeric(col))
        records.append(df)
        counts=rng.multinomial(len(groups),np.full(len(groups),1/len(groups)),size=10000)
        metrics=["P_initial","delta_P_max","P_before","P_after","S_before","S_after","r_before","r_after",
                 "S_max","r_at_S_max","jump_path_length","max_path_length","D_short","D_relative",
                 "rho_short_before","short_before","short_gcc_before","short_survival_before","local_survival_before",
                 "short_jump","P_without","ell_before","V0_size","V0_fraction","D_short_gcc",
                 "D_lattice","ell_with","ell_without","R_length","D_difference"]
        df["D_difference"]=df.D_short_gcc-df.D_lattice
        for col in metrics:
            coverage.append([q,l,col,df[col].count(),len(df)])
            if df[col].isna().any():
                require(col in ("short_survival_before","local_survival_before","D_lattice",
                                "ell_with","ell_without","R_length","D_difference"),col)
                summary.append([q,l,col]+[np.nan]*6)
                continue
            g=df.groupby("graph_id")[col]
            means=g.mean().to_numpy()
            std=g.std().to_numpy()
            for gid,mean,sd in zip(groups,means,std):
                graphs.append([q,l,gid,col,mean,sd])
            boot=counts@means/len(groups)
            summary.append([q,l,col,means.mean(),means.std(ddof=1),np.sqrt(np.mean(std**2)),df[col].std(ddof=0),*np.quantile(boot,[.025,.975])])
        gc=np.array(gc)
        r=np.arange(4097)/4096
        np.savez_compressed(out/f"graph_curves_{q}_{l}.npz",graph_id=groups,r=r,P=gc[:,0],S=gc[:,1])
        tab=pd.DataFrame(dict(q=q,L=l,r=r))
        for idx,key in enumerate(("P","S")):
            values=gc[:,idx]
            tab[key]=values.mean(axis=0)
            # Same graph resamples for all grid points. Bound peak working memory.
            ci=np.empty((2,len(r)))
            for i in range(0,len(r),128):
                block=counts@values[:,i:i+128]/len(groups)
                ci[:,i:i+128]=np.quantile(block,[.025,.975],axis=0)
            tab[key+"_lo"],tab[key+"_hi"]=ci
        curves.append(tab)
        c=tab.S.to_numpy()
        print(q,"sigma(r_before)",df.r_before.std(ddof=0),"mean_peak",df.r_at_S_max.mean(),"peak_mean",c.argmax()/4096)
        h=np.sum(gh,axis=0)
        tab=pd.DataFrame(h.T,columns="initial initial_gcc before before_gcc after after_gcc jump".split())
        tab["q"]=q;tab["L"]=l;tab["distance"]=tab.index
        tab["before_survival_pooled"]=tab.before/tab.initial.replace(0,np.nan)
        tab["after_survival_pooled"]=tab.after/tab.initial.replace(0,np.nan)
        distances.append(tab.iloc[1:])
    def write(df,name):df.to_csv(out/(name+".csv"),index=False,na_rep="NA")
    write(pd.concat(records),"runs")
    write(pd.DataFrame(coverage,columns="q L metric valid total".split()),"coverage")
    write(pd.DataFrame(graphs,columns="q L graph_id metric mean within_sd".split()),"graphs")
    write(pd.DataFrame(summary,columns="q L metric mean between_sd within_rms_sd population_sd ci025 ci975".split()),"summary")
    curve=pd.concat(curves)
    write(curve,"mean_curve")
    write(curve.loc[curve.groupby(["q","L"]).S.transform("max")==curve.S].drop_duplicates(["q","L"]),"peak_of_mean")
    write(pd.concat(distances),"distance_counts")
    print(out)
    return out
