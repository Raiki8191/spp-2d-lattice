package spp;
import java.util.*;
import java.io.*;
import java.nio.file.*;
public class Watts {
 static void check(boolean x){if(!x)throw new AssertionError();}
 int n,L; int[] head,to;
 void csr(int n,int[] a,int[] b,int m){
    this.n=n;head=new int[n+1];to=new int[2*m];
    for(int i=0;i<m;i++){head[a[i]]++;head[b[i]]++;}
    for(int i=1;i<=n;i++)head[i]+=head[i-1];
    for(int i=0;i<m;i++){to[--head[a[i]]]=b[i];to[--head[b[i]]]=a[i];}
 }
 int bfs(int v,int[] queue,int[] dist){
    Arrays.fill(dist,-1);dist[v]=0;int tail=1;queue[0]=v;
    for(int i=0;i<tail;i++){
        int u=queue[i];
        for(int j=head[u];j<head[u+1];j++){
            int w=to[j];if(dist[w]<0){dist[w]=dist[u]+1;queue[tail++]=w;}
        }
    }
    return tail;
 }
 int[] gcc(){
    int[] q=new int[n],best=null;boolean[] seen=new boolean[n];
    for(int v=0;v<n;v++)if(!seen[v]){
        q[0]=v;seen[v]=true;int t=1;
        for(int i=0;i<t;i++)for(int j=head[q[i]];j<head[q[i]+1];j++){
            int w=to[j];if(!seen[w]){seen[w]=true;q[t++]=w;}
        }
        if(best==null||best.length<t)best=Arrays.copyOf(q,t);
    }
    Arrays.sort(best);return best;
 }
 double nearest(boolean[] mark){
    int[] d=new int[n],q=new int[n];Arrays.fill(d,-1);int t=0;long sum=0;
    for(int v=0;v<n;v++)if(mark[v]){d[v]=0;q[t++]=v;}
    if(t==0)return Double.NaN;
    for(int i=0;i<t;i++){
        int v=q[i],x=v%L,y=v/L;
        for(int w:new int[]{y*L+(x+1)%L,y*L+(x+L-1)%L,(v+L)%n,(v+n-L)%n})
            if(d[w]<0){d[w]=d[v]+1;sum+=d[w];q[t++]=w;}
    }
    check(t==n);return (double)sum/n;
 }
 void run(String[] arg)throws Exception{
    long start=System.nanoTime();boolean ring=arg[0].equals("NW");
    L=Integer.parseInt(arg[1]);int code=Integer.parseInt(arg[2]);double p=code/1e9;
    long seed=Long.parseLong(arg[3]);int k=Integer.parseInt(arg[4]);
    n=ring?L:L*L;int m=ring?L:2*n,h=0,nonlocal=0;
    var rand=new SplittableRandom(seed).split();
    int[] a=new int[2*m],b=new int[2*m];boolean[] mark=new boolean[n];
    if(ring){
        for(int v=0;v<n;v++){a[v]=v;b[v]=(v+1)%n;if(rand.nextDouble()<p)h++;}
        for(int e=m;e<m+h;e++){a[e]=rand.nextInt(n);b[e]=rand.nextInt(n);}
        m+=h;
    }else{
        var init=MethodOne.generate(L,p,new SplittableRandom(seed).split());
        for(int e=0;e<m;e++){
            int u=a[e]=init.graph().edgeSource(e),v=b[e]=init.graph().edgeTarget(e);
            if(rand.nextDouble()<p){h++;mark[u]=mark[v]=true;}
            int dx=Math.abs(u%L-v%L),dy=Math.abs(u/L-v/L);
            if(Math.min(dx,L-dx)+Math.min(dy,L-dy)>1)nonlocal++;
        }
        check(h==init.selected()&&nonlocal<=h);
    }
    csr(n,a,b,m);int endpoints=0;for(boolean x:mark)if(x)endpoints++;
    double near=ring?Double.NaN:nearest(mark);
    int[] verts=gcc();int M=verts.length;k=Math.min(k,M);
    long mid=System.nanoTime();int[] q=new int[n],d=new int[n];long[] shell=new long[n];int max=0;
    var rng=new SplittableRandom(seed+1);
    for(int i=0;i<k;i++){
        int j=rng.nextInt(i,M),s=verts[j];verts[j]=verts[i];verts[i]=s;
        check(bfs(s,q,d)==M);
        for(int u=0;u<M;u++){int r=d[q[u]];shell[r]++;max=Math.max(max,r);}
    }
    long total=0;StringBuilder z=new StringBuilder();
    for(int i=0;i<=max;i++){z.append(shell[i]+" ");total+=shell[i]*i;}
    check(shell[0]==k);
    if(code==0&&!ring){check(M==n&&total*2==(long)k*n*L);for(int i=1;i<L/2;i++)check(shell[i]==4L*i*k);}
    long end=System.nanoTime();
    Files.writeString(Path.of(arg[5]),String.join(",",Arrays.copyOf(arg,4))+","+n+","+m+","+M+","+k+","+h+","+nonlocal+","+endpoints+","+near+","+(mid-start)/1e9+","+(end-mid)/1e9+","+z+"\n",StandardOpenOption.CREATE_NEW);
 }
 public static void main(String[] args)throws Exception{
    if(args.length>0){
        var w=new Watts();w.csr(6,new int[]{0,1,2,4},new int[]{1,2,3,5},4);
        check(Arrays.equals(w.gcc(),new int[]{0,1,2,3}));
        int[] d=new int[6];for(int s=0;s<4;s++){check(w.bfs(s,new int[6],d)==4);for(int j=0;j<4;j++)check(d[j]==Math.abs(j-s));}
        System.out.println("PASS");return;
    }
    var in=new BufferedReader(new InputStreamReader(System.in));
    for(String line;(line=in.readLine())!=null;){new Watts().run(line.split(" "));System.out.println("ok");}
 }
}
