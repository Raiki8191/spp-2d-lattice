package spp;
import java.io.*;
import java.util.*;
import java.nio.file.*;
public class Audit {
 static void ok(boolean b){if(!b)throw new AssertionError();}
 static int[] G;static long[] Z;
 static double s(int n,int k){long m=G[k];return m==n?0:(Z[k]-m*m)/(double)(n-m);}
 static int root(int[] p,int i){while(i!=p[i])i=p[i];return i;}
 // Independent forest with positive sizes, no use of Trial.UF.
 static void scan(Trial t,int[] ord){
    int n=t.n,m=t.m;
    if(G==null||G.length!=m+1){G=new int[m+1];Z=new long[m+1];}
    int[] p=new int[n],d=new int[n];for(int i=0;i<n;i++){p[i]=i;d[i]=1;}
    G[m]=1;Z[m]=n;
    for(int k=m-1;k>=0;k--){
      int[] e=t.edges[ord[k]];int a=root(p,e[0]),b=root(p,e[1]);
      Z[k]=Z[k+1];G[k]=G[k+1];
      if(a==b)continue;
      if(d[a]>d[b]){int x=a;a=b;b=x;}
      Z[k]-=(long)d[a]*d[a]+(long)d[b]*d[b];p[a]=b;d[b]+=d[a];Z[k]+=(long)d[b]*d[b];G[k]=Math.max(G[k],d[b]);
    }
 }
 static int best(int m){int k=1;for(int j=2;j<=m;j++)if(G[j-1]-G[j]>G[k-1]-G[k])k=j;return k;}
 static int direct(Trial t,int k){
    int n=t.n;int[] head=new int[n],adj=new int[2*t.m],next=new int[2*t.m],queue=new int[n];Arrays.fill(head,-1);
    int a=0;for(int i=k;i<t.m;i++){int[] e=t.edges[t.order[i]];for(int j=0;j<2;j++){adj[a]=e[1-j];next[a]=head[e[j]];head[e[j]]=a++;}}
    boolean[] seen=new boolean[n];int largest=0,ntie=0;long sum=0;
    for(int i=0;i<n;i++)if(!seen[i]){
      int end=1;queue[0]=i;seen[i]=true;
      for(int j=0;j<end;j++)for(int h=head[queue[j]];h>=0;h=next[h]){
        int v=adj[h];if(!seen[v]){queue[end++]=v;seen[v]=true;}
      }
      if(end>largest){largest=end;ntie=0;}if(end==largest)ntie++;
      sum+=(long)end*end;
    }
    ok(largest==G[k]&&sum==Z[k]);return ntie;
 }
 static String graph(Trial t){
    int n=t.n,l=t.L;int[] deg=new int[n];long[] ids=new long[t.m];int local=0,bonds=0,renew=0;
    for(int i=0;i<t.m;i++){
      int a=t.edges[i][0],b=t.edges[i][1];ok(a!=b);deg[a]++;deg[b]++;
      ids[i]=((long)Math.min(a,b)<<32)|Math.max(a,b);
      int r=i%n,u=i<n?r/l*l+(r%l+1)%l:(r+l)%n;
      boolean original=a==r&&b==u||b==r&&a==u;
      if(!t.shortcut[i])ok(original);else{renew++;if(original)bonds++;}
      int dx=Math.abs(a%l-b%l),dy=Math.abs(a/l-b/l);
      if(Math.min(dx,l-dx)+Math.min(dy,l-dy)==1)local++;
    }
    Arrays.sort(ids);for(int i=1;i<ids.length;i++)ok(ids[i]>ids[i-1]);
    int[] freq=new int[31];long var=0;for(int a:deg){freq[Math.min(a,30)]++;var+=(long)(a-4)*(a-4);}
    String f="";for(int j:freq)f+=","+j;
    return ","+renew+","+local+","+bonds+","+var/(double)n+f;
 }
 static String obs(int n,int a,int b){return ","+a+","+b+","+G[a]/(double)n+","+G[b]/(double)n+","+s(n,a)+","+s(n,b)+","+(G[a]-G[b])/(double)n;}
 static String replay(Trial t,String id,long seed,Path out,boolean extra)throws Exception{
    int n=t.n,m=t.m;t.accepted=t.maxPath=0;t.simulate(seed,false);
    boolean[] used=new boolean[m];for(int e:t.order){ok(!used[e]);used[e]=true;}
    int[] end=t.ends;ok(end[t.accepted]==m);
    for(int j=1;j<=t.accepted;j++){
      int a=end[j-1],b=end[j];ok(b>a);int prev=-1;
      for(int h=a+1;h<b;h++){
        int[] u=t.edges[t.order[h-1]],v=t.edges[t.order[h]];int shared=u[0]==v[0]||u[0]==v[1]?u[0]:u[1];ok((shared==v[0]||shared==v[1])&&shared!=prev);prev=shared;
      }
    }
    scan(t,t.order);int k=best(m),r=1,jump=0,jk=0,count=0;
    for(int j=1;j<=t.accepted;j++){
      int gap=G[end[j-1]]-G[end[j]];if(gap>jump){jump=gap;r=j;}
      if(end[j-1]<k&&k<=end[j])jk=j;
    }
    int a=end[r-1],b=end[r],drop=G[k-1]-G[k];
    ok(jump>=drop&&2*drop<=G[k-1]);
    for(int i=1;i<=m;i++)if(G[i-1]-G[i]==drop)count++;
    String row=id+","+n+","+t.accepted+","+jk+","+(k-end[jk-1])+","+(end[jk]-end[jk-1])+","+count+","+r+obs(n,k-1,k)+obs(n,a,b)+","+G[0];
    if(extra){
       for(int h:new int[]{0,k-1,k,a,b})direct(t,h);
       if(t.L==128){
         try(PrintWriter w=new PrintWriter(out.resolve(id+".csv").toFile())){
          w.println("success,deleted,within,edgeID,u,v,G,P,S,drop,edgeMax,requestMax");
          for(int j=1;j<=t.accepted;j++)if(j==jk||j==r)
           for(int i=end[j-1];i<=end[j];i++){
            boolean first=i==end[j-1];int e=first?-1:t.order[i-1];
            w.println(j+","+i+","+(i-end[j-1])+","+e+","+(first?-1:t.edges[e][0])+","+(first?-1:t.edges[e][1])+","+G[i]+","+G[i]/(double)n+","+s(n,i)+","+(first?0:(G[i-1]-G[i])/(double)n)+","+(!first&&i==k)+","+(j==r));
           }
         }
       }
    }
    row+=","+(extra?5:0);
    for(int mode=0;mode<2;mode++){
      int[] ord=t.order.clone();var rng=new SplittableRandom(seed+4);
      for(int j=1;j<=t.accepted;j++){
        int x=end[j-1],y=end[j]-1;
        for(int i=y;i>x;i--){int h=mode==0?x+y-i:rng.nextInt(x,i+1);if(mode==0&&h>=i)break;
          int v=ord[h];ord[h]=ord[i];ord[i]=v;}
      }
      scan(t,ord);int u=best(m);row+=obs(n,u-1,u);
    }
    return row;
 }
 public static void main(String[] args)throws Exception{
    Path out=Path.of(args[0]);var input=new BufferedReader(new InputStreamReader(System.in));
    for(String line;(line=input.readLine())!=null;){
      String[] records=line.split(";");String[] h=records[0].split(" ");int l=Integer.parseInt(h[1]);double q=Double.parseDouble(h[2]);long seed=Long.parseLong(h[3]);
      Trial t=h[0].startsWith("W")?new Volume(l,q,seed):new Edge(l,q,seed);
      String info=graph(t);
      for(String token:records){
        String[] f=token.split(" ");String id=f[0];
        String res=replay(t,id,Long.parseLong(f[4]),out,f[5].equals("1"));
        System.out.println(res+info+","+Runtime.getRuntime().totalMemory());System.out.flush();
      }
    }
 }
}
