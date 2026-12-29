package spp;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import static spp.Trial.check;
public class Test36 {
 static int[] distances(boolean[][] g,int v){
    int n=g.length;int[] d=new int[n];Arrays.fill(d,-1);d[v]=0;
    var queue=new ArrayDeque<Integer>();queue.add(v);
    while(!queue.isEmpty()){
        int u=queue.remove();for(int w=0;w<n;w++)if(g[u][w]&&d[w]<0){d[w]=d[u]+1;queue.add(w);}
    }
    return d;
 }
 static BitSet gcc(boolean[][] g){
    var seen=new BitSet();var best=new BitSet();
    for(int v=0;v<g.length;v++)if(!seen.get(v)){
        var b=new BitSet();int[] d=distances(g,v);
        for(int i=0;i<d.length;i++)if(d[i]>=0)b.set(i);
        seen.or(b);if(b.cardinality()>best.cardinality())best=b;
    }
    return best;
 }
 static void audit()throws Exception{
    int middle=0,tie=0,swap=0,disc=0,diff=0;
    for(int h=0;h<300;h++){
        var x=new Measure36(5,h%2,8000+h);
        x.simulate(20000+h,false);x.observe();
        boolean[][] g=new boolean[x.n][x.n];
        for(int[] e:x.edges){check(!g[e[0]][e[1]]&&e[0]!=e[1]);g[e[0]][e[1]]=g[e[1]][e[0]]=true;}
        var prev=gcc(g);if(prev.cardinality()<x.n)disc++;
        int drop=0,best=0;
        for(int k=0;k<=x.m;k++){
            var b=gcc(g);check(b.cardinality()==x.G[k]);
            if(!b.intersects(prev))swap++;
            int d=prev.cardinality()-b.cardinality();
            if(d>drop){drop=d;best=k+0;}
            prev=b;
            if(k==0||k==x.best-1){
                var u=x.state(k,false);
                int[] sh=new int[x.n];int max=0;
                for(int i=0;i<x.n;i++){
                    check((u.root(i)==u.gcc())==b.get(i));
                    if(b.get(i))for(int r:distances(g,i))if(r>=0){sh[r]++;max=Math.max(max,r);}
                }
                var buf=new ByteArrayOutputStream();var out=new StringBuilder();
                try(var z=new ZipOutputStream(buf)){x.mass(k,4321,256,"id",out,true,z);}
                var in=new ZipInputStream(new ByteArrayInputStream(buf.toByteArray()));in.getNextEntry();
                var data=new DataInputStream(in);
                for(int[] e:x.edges){
                    check(data.readInt()==e[0]&&data.readInt()==e[1]);data.readBoolean();check(data.readBoolean()==g[e[0]][e[1]]);
                }
                int sum=0;String s="";
                for(int i=0;i<=max;i++){sum+=sh[i];s+=sh[i]+":"+sum+" ";}
                for(String line:out.toString().split("\n"))check(line.endsWith(s));
            }
            if(k<x.m){int[] e=x.edges[x.order[k]];check(g[e[0]][e[1]]);g[e[0]][e[1]]=g[e[1]][e[0]]=false;}
        }
        check(best==x.best&&drop==x.drop);
        if(x.ties>1)tie++;
        if(x.requestDrop!=drop)diff++;
        if(best>x.ends[x.jumpRequest-1]+1){
            if(middle++==0)System.out.println("example h,j,start,k,end,requestMax,edgeMax "+h+" "+x.jumpRequest+" "+x.ends[x.jumpRequest-1]+" "+best+" "+x.ends[x.jumpRequest]+" "+x.requestDrop+" "+drop);
        }
    }
    System.out.println("middle ties change disconnected unequal "+middle+" "+tie+" "+swap+" "+disc+" "+diff);
    check(middle*tie>0&&swap>0&&disc>0&&diff>0);
    var finder=new ExactFinder(new SimpleGraph(7,new int[][]{{0,1},{0,2},{0,3},{1,4},{2,4},{3,5},{4,6},{5,6}}));
    int[] cnt=new int[3];var rng=new Random(27);
    for(int i=0;i<60000;i++){
        var p=finder.find(0,6,7,rng).get().edgeIds();
        check(p.length==3&&p[1]==p[0]+3&&p[2]==(p[0]==2?7:6));cnt[p[0]]++;
    }
    System.out.println(Arrays.toString(cnt));for(int c:cnt)check(Math.abs(c-20000)<600);
 }
 public static void main(String[] a)throws Exception{
    if(a.length==0){audit();return;}
    int l=Integer.parseInt(a[0]);double q=Double.parseDouble(a[1]);long seed=Long.parseLong(a[2]);
    var v=new Measure36(l,q,seed);
    v.simulate(seed+1,false);v.observe();
    if(a.length==4){
        var e=new Edge(l,q,seed);e.simulate(seed+1,false);e.observe();
        check(Arrays.equals(e.order,v.order)&&Arrays.equals(e.ends,v.ends)&&e.best==v.best&&e.drop==v.drop);
        var buf=new ByteArrayOutputStream();
        try(var z=new ZipOutputStream(buf)){v.mass(v.best-1,seed+4,256,"id",new StringBuilder(),true,z);}
        var z=new ZipInputStream(new ByteArrayInputStream(buf.toByteArray()));z.getNextEntry();
        try(var f=new ZipFile(a[3])){check(Arrays.equals(f.getInputStream(f.getEntry("before.bin")).readAllBytes(),z.readAllBytes()));}
        System.out.println("replay OK "+seed+" "+v.best);return;
    }
    for(int k:new int[]{0,v.best-1})for(int i=0;i<3;i++){
        int cap=i==0?256:512;
        long s=i==0?seed+(k==0?99:4):Long.parseLong(a[4])+i+10*(k==0?1:0);
        var b=new StringBuilder();long start=System.nanoTime();
        v.mass(k,s,cap,"id",b,false,null);
        System.out.println(i+","+s+","+(System.nanoTime()-start)+","+b.toString().trim().replace("\n","|"));
    }
 }
}
