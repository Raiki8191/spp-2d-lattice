"""Mean distance vs observed mean GCC size. No path reconstruction or random draws."""
import numpy as np
import pandas as pd


SIZES = (64, 128, 256, 512, 1024)
WINDOWS = {"A": slice(0, 5), "B": slice(1, 5), "H": slice(0, 4)}
KIND = (("log", "ell"), ("power", "log_ell"), ("power", "ell"))


def _power_ls(x, y, initial):
    """Profile out a from sum((y-a*exp(b*x))**2). All rows, including draws.

    At the two extreme adjacent slopes of log(y), y/exp(b*x) is monotone.
    Its covariance with x under weights exp(2*b*x) brackets the score's zero.
    Newton steps are restricted to this data-dependent bracket.
    """
    slopes = np.diff(np.log(y), axis=1) / np.diff(x, axis=1)
    lo, hi = slopes.min(axis=1), slopes.max(axis=1)
    b = initial.copy()
    t = x - x[:, -1:]
    for _ in range(50):
        f = np.exp(t*b[:, None])
        v, w = y*f, f*f
        vy, ww = v.sum(1), w.sum(1)
        xv, xw = (v*t).sum(1)/vy, (w*t).sum(1)/ww
        score = xv-xw
        done = (np.abs(score)<1e-13) | (hi-lo<1e-13)
        if done.all():
            break
        deriv = (v*t*t).sum(1)/vy - xv*xv - 2*((w*t*t).sum(1)/ww-xw*xw)
        lo, hi = np.where(score>0, b, lo), np.where(score<=0, b, hi)
        candidate = b-score/np.where(deriv<0, deriv, 1.)
        b = np.where(done, b, np.where((deriv<0)&(candidate>lo)&(candidate<hi), candidate, (lo+hi)/2))
    else:
        raise ArithmeticError("Power least squares did not converge")
    fitted = f*(vy/ww)[:, None]
    alt = np.exp(t*initial[:, None])
    baseline = alt*((y*alt).sum(1)/(alt*alt).sum(1))[:, None]
    if np.any(((fitted-y)**2).sum(1) > ((baseline-y)**2).sum(1)+1e-10*(y*y).sum(1)):
        raise ArithmeticError("Power fit failed the comparison against the log-OLS slope")
    return np.log(vy/ww)-b*x[:, -1], b


def _fit(x, y, window, kind, loss):
    xx, yy = x[:, window], y[:, window]
    z = yy if kind=="log" else np.log(yy)
    dx = xx-xx.mean(1, keepdims=True)
    b = (dx*z).sum(1)/(dx*dx).sum(1)
    if kind=="power" and loss=="ell":
        intercept, b = _power_ls(xx, yy, b)
    else:
        intercept = z.mean(1)-b*xx.mean(1)
    pred = intercept[:, None]+b[:, None]*x
    a = intercept
    if kind=="power":
        a, pred = np.exp(intercept), np.exp(pred)
    rmse = np.sqrt(((yy-pred[:, window])**2).mean(1))
    return a, b, intercept, pred, rmse


def _stats(row, key, values):
    valid = values[1:][np.isfinite(values[1:])]
    lo, hi = np.percentile(valid,[2.5,97.5]) if len(valid) else (np.nan,np.nan)
    row.update({key:values[0], key+"Lo":lo, key+"Hi":hi})


def models(F, means, samples, existing, guard):
    """A and B retain edge38's native point estimates after matching them.

    H fits only through 512. Its predictions are conditional on the measured
    G at L=1024 and never use the measured ell there to estimate coefficients.
    """
    native = None
    if existing is not None:
        df = pd.read_csv(existing, float_precision="round_trip")
        native = {(float(q),site,kind,int(lmin)):g.sort_values("L")
                  for (q,site,kind,lmin),g in df.groupby(["q","site","model","Lmin"])}
    results, sizes, checks, changes = [], [], [], []
    for ix, ((q, site), g) in enumerate(means.groupby(["q","site"],sort=True)):
        if ix%4==0:
            guard()
        g = g.set_index("L",verify_integrity=True).reindex(SIZES)
        point = g[["G","ell"]].to_numpy(dtype=float,copy=True)
        point[~(g.n.to_numpy()>0)] = np.nan
        reps = next((len(samples[q,site,l]) for l in SIZES if (q,site,l) in samples),2001)
        matrix = np.stack([samples.get((q,site,l),np.full((reps,2),np.nan)) for l in SIZES],axis=1)
        valid = (np.isfinite(point)&(point>0)).all(1)
        np.testing.assert_allclose(matrix[0,valid],point[valid],rtol=1e-10,atol=1e-10)
        matrix[0] = point
        matrix[:,~valid] = np.nan
        full = {}
        for span, window in WINDOWS.items():
            train = SIZES[window]
            good = np.all(np.isfinite(matrix[:,window])&(matrix[:,window]>0),axis=(1,2))
            holdout = span=="H"
            for kind,loss in KIND:
                row = dict(q=q,site=site,span=span,model=kind,loss=loss,
                           Lmin=train[0],Lmax=train[-1],nSizes=len(train),draws=int(good[1:].sum()))
                results.append(row)
                if not good[0]:
                    row.update(status="missing", source="missing")
                    continue
                y = matrix[good,:,1]
                x = np.log(matrix[good,:,0])
                if np.any(np.diff(x[:,window],axis=1)<=0):
                    raise ValueError(("Non-increasing measured G",q,site,span))
                a,b,intercept,pred,rmse = _fit(x,y,window,kind,loss)
                row.update(status="ok",source="edge39")
                if native is not None and valid.all() and not holdout and (kind=="log" or loss=="log_ell"):
                    old = native[(q,site,kind,train[0])]
                    if tuple(old.L)!=train or not (old.Lmax==1024).all():
                        raise ValueError(("Incomplete edge38 model rows",q,site,span,kind))
                    cols = ["intercept","slope","prediction","residual","rmse"]
                    calculated = np.column_stack([np.full(len(train),intercept[0]),np.full(len(train),b[0]),
                                                  pred[0,window],y[0,window]-pred[0,window],np.full(len(train),rmse[0])])
                    ref = old[cols].to_numpy()
                    np.testing.assert_allclose(calculated,ref,atol=1e-9,rtol=1e-10,err_msg=str(row))
                    checks.append(dict(q=q,site=site,span=span,model=kind,n=len(train),
                                       maxAbsoluteDifference=np.abs(calculated-ref).max()))
                    intercept[0],b[0],rmse[0] = ref[0,[0,1,4]]
                    a[0] = np.exp(intercept[0]) if kind=="power" else intercept[0]
                    pred[0,window] = ref[:,2]
                    row["source"] = "edge38"
                for name, values in [("a",a),("b",b),("rmse",rmse),("pred1024",pred[:,-1]),
                                     ("rel1024",pred[:,-1]/y[:,-1]-1)]:
                    _stats(row,name,values)
                row["observed1024"] = y[0,-1]
                row["heldOut1024"] = holdout
                row["valid1024Draws"] = int(np.isfinite(y[1:,-1]).sum())
                if span=="A":
                    full[kind,loss]=(good,b,rmse)
                if span=="B" and (kind,loss) in full:
                    ga,ba,ra = full[kind,loss]
                    delta = dict(q=q,site=site,model=kind,loss=loss)
                    _stats(delta,"deltaB",b[ga[good]]-ba)
                    _stats(delta,"deltaRmse",rmse[ga[good]]-ra)
                    changes.append(delta)
                for j,l in enumerate(SIZES):
                    if l not in train and not (holdout and l==1024):
                        continue
                    detail = dict(q=q,site=site,span=span,model=kind,loss=loss,L=l,
                                  role="fit" if l in train else "holdout",G=point[j,0],ell=y[0,j])
                    _stats(detail,"prediction",pred[:,j])
                    _stats(detail,"residual",y[:,j]-pred[:,j])
                    _stats(detail,"relativeResidual",1-pred[:,j]/y[:,j])
                    sizes.append(detail)
    summary=pd.DataFrame(results)
    for name, frame in [("models",summary),("predictions",pd.DataFrame(sizes)),
                        ("model_changes",pd.DataFrame(changes)),("edge38_check",pd.DataFrame(checks))]:
        frame.to_csv(F[8]/(name+".csv"),index=False,encoding="utf-8-sig")
    return summary
