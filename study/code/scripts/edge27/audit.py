from build import *
def test():
 log=sp.check_output([*java,'spp.Check27'],text=True)
 js=legacy()
 for i in ['E32q00000_000','E32q00500_000','E64q10000_000','X512q00500_000']:
    j=js[i];_,l,q,s,*_=j
    log+=sp.check_output([*java,'spp.Check27',str(l),str(q),str(s),path(i)],text=True)
    p=D/'test'/(i+uuid.uuid4().hex+'.zip')
    execute((i,l,q,s,1),p)
    a,b=read(p,(i,l,q,s,1));x,y=read(path(i),j)
    assert all(a[0][k]==v for k,v in x[0].items())
    for r in b:
        if r['cap']=='64':assert any(w['run']==r['run'] and w['sources']=='64' and w['shell_cumulative']==r['shell_cumulative'] for w in y)
 print(log);(D/'tests.txt').write_text(log)
if __name__=='__main__':test()
