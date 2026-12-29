from common import *
light()
C=O/'classes';C.mkdir(exist_ok=True)
src=(D/'Volume.java').read_text(encoding='utf8')
assert src.count('new int[]{64,128,limit}')==1
src=src.replace('Volume','Measure36').replace('new int[]{64,128,limit}','new int[]{64}')
assert src.count('String run=id')==1
src=src.replace('void run(String[] args)', '''static String signature(long[] keys)throws Exception{
        var md=java.security.MessageDigest.getInstance("SHA-256");
        var buf=java.nio.ByteBuffer.allocate(8192);
        for(long x:keys){if(!buf.hasRemaining()){md.update(buf.array());buf.clear();}buf.putLong(x);}
        md.update(buf.array(),0,buf.position());
        return HexFormat.of().formatHex(md.digest());
    }
    String fingerprint()throws Exception{
        long[] keys=new long[m];
        for(int i=0;i<m;i++)keys[i]=MethodOne.key(edges[i][0],edges[i][1]);
        Arrays.sort(keys);return signature(keys);
    }
    void run(String[] args)''')
src=src.replace('String run=id','''if(i==0)row.put("graph_hash",fingerprint());
                int earliest=0,maxDrop=-1,num=0;
                for(int y=1;y<=m;y++){
                    int delta=G[y-1]-G[y];check(delta>=0);
                    if(delta>maxDrop){maxDrop=delta;earliest=y;num=1;}
                    else if(delta==maxDrop)num++;
                }
                check(earliest==best&&maxDrop==drop&&num==ties&&a<best&&best<=b);
                row.put("order_hash",signature(Arrays.stream(order).asLongStream().toArray()));
                String run=id''')
(O/'Measure36.java').write_text(src,encoding='utf8')
test=Path('scripts/edge27/Check27.java').read_text(encoding='utf8').replace('Check27','Test36').replace('Volume','Measure36')
(O/'Test36.java').write_text(test,encoding='utf8')
sp.run(['javac','-J-Xmx192m','-J-XX:ActiveProcessorCount=1','-encoding','UTF-8','-cp',cp,'-d',C,O/'Measure36.java',O/'Test36.java',O/'Compare36.java'],check=True)
x=sp.check_output(java+['spp.Test36'],text=True)
print(x)
y=sp.check_output(java+['spp.Compare36'],text=True);print(y)
(O/'forward.txt').write_text(x+y)
