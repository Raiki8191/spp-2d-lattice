package spp;
import java.util.*;
import java.io.*;
public class Distance38 extends Measure36 {
 final int[] a,b,off,adj,localEnd,dist,queue;
 final long seed;
 Distance38(int l,double q,long s){
  super(l,q,s);seed=s;
  a=new int[m];b=new int[m];off=new int[n+1];localEnd=new int[n];adj=new int[2*m];dist=new int[n];queue=new int[n];
  for(int e=0;e<m;e++){a[e]=edges[e][0];b[e]=edges[e][1];}
 }
 void build(int k){
  Arrays.fill(off,0);
  for(int i=k;i<m;i++){int e=order[i];off[a[e]+1]++;off[b[e]+1]++;}
  for(int i=0;i<n;i++){off[i+1]+=off[i];localEnd[i]=off[i];}
  for(int i=k;i<m;i++){int e=order[i];if(!shortcut[e]){adj[localEnd[a[e]]++]=b[e];adj[localEnd[b[e]]++]=a[e];}}
  int[] cursor=localEnd.clone();
  for(int i=k;i<m;i++){int e=order[i];if(shortcut[e]){adj[cursor[a[e]]++]=b[e];adj[cursor[b[e]]++]=a[e];}}
 }
 int[] members(UF u){
  int r=u.gcc(),j=0;int[] x=new int[u.G];
  for(int v=0;v<n;v++)if(u.root(v)==r)x[j++]=v;
  check(j==u.G);return x;
 }
 int[] sample(int[] x,long s){
  var rng=new SplittableRandom(s);
  for(int i=0;i<Math.min(x.length,64);i++){int h=rng.nextInt(i,x.length),v=x[h];x[h]=x[i];x[i]=v;}
  return Arrays.copyOf(x,Math.min(x.length,64));
 }
 int walk(int v,boolean local){
  Arrays.fill(dist,-1);int t=1;queue[0]=v;dist[v]=0;
  for(int h=0;h<t;h++){
   int z=queue[h],end=local?localEnd[z]:off[z+1],r=dist[z]+1;
   for(int i=off[z];i<end;i++){int y=adj[i];if(dist[y]<0){dist[y]=r;queue[t++]=y;}}
  }
  return t;
 }
 void measure(int k,boolean v0,long s,boolean cached){
  var u=state(k,false);int root=u.gcc();check(u.G==G[k]);
  int shortAll=0,shortG=0,far=0,farG=0,eg=0;
  for(int i=k;i<m;i++){
   int e=order[i];boolean in=u.root(a[e])==root;
   if(in)eg++;
   if(shortcut[e]){shortAll++;if(in)shortG++;}
   if(distance(e)>1){far++;if(in)farG++;}
  }
  build(k);
  long sum=0;int max=0;StringBuilder sh=new StringBuilder();
  if(!cached){
   long[] shell=new long[u.G];
   for(int v:sample(members(u),s)){
    int count=walk(v,false);check(count==u.G);
    for(int i=0;i<count;i++){int d=dist[queue[i]];shell[d]++;max=Math.max(max,d);sum+=d;}
   }
   for(int i=0;i<=max;i++)sh.append(i==0?"":" ").append(shell[i]);
  }
  long with=0,without=0;int nv=0;
  if(v0){
   var v=state(k,true);int[] x=members(v);nv=x.length;
   if(nv>1){
    if(shortAll==0&&!cached)with=without=sum;
    else if(shortAll==0&&cached)with=without=-1;
    else for(int src:sample(x,~s)){
     check(walk(src,true)==nv);for(int w:x)without+=dist[w];
     walk(src,false);for(int w:x){check(dist[w]>=0);with+=dist[w];}
    }
    check(with<=without);
   }
  }
  System.out.println(k+","+u.G+","+eg+","+shortAll+","+shortG+","+far+","+farG+","+s+","+sum+","+nv+","+with+","+without+","+sh);
 }
 void trial(int j,double p0,boolean reuse)throws Exception{
  long st=System.nanoTime(),s=seed+10*j+1;accepted=maxPath=0;simulate(s,false);observe();
  long ns=System.nanoTime()-st;
  TreeMap<Integer,Boolean> keys=new TreeMap<>();
  keys.put(0,true);keys.put(best-1,true);
  StringJoiner crossings=new StringJoiner(" ");
  for(int target:new int[]{99,95,90,85,80,75,70,65,60,55,50}){
   int k=0;while(k<=m&&100L*G[k]>=target*(long)n)k++;
   crossings.add(""+k);
   if(k>0)for(int at=k-1;at<=k;at++)keys.merge(at,target%10==0,(x,y)->x||y);
  }
  for(int p:new int[]{0,5,10,20,30,40,50,100,150,200,250,300,350,400,450,500,550,600,650,700})keys.put((int)Math.round(p*m/1000.),true);
  for(int r:new int[]{25,50,75,90,95,100,105,110})keys.merge((int)Math.round(p0*m*r/100),r==50||r==90||r==100,(x,y)->x||y);
  System.out.println("BEGIN,"+best+","+G[best-1]+","+G[best]+","+S[best-1]+","+S[best]+","+ties+","+ns+","+crossings);
  for(var kv:keys.entrySet()){
   int k=kv.getKey();long sd=k==0?seed+99:k==best-1?s+3:new SplittableRandom(seed+10*j+8).nextLong()^k;
   measure(k,kv.getValue(),sd,reuse&&(k==0||k==best-1));
  }
  System.out.println("END,"+(System.nanoTime()-st)+","+Runtime.getRuntime().totalMemory());
 }
 public static void main(String[] args)throws Exception{
  var in=new BufferedReader(new InputStreamReader(System.in));Distance38 w=null;long last=-1;
  for(String line;(line=in.readLine())!=null;){
   var z=line.split(" ");long s=Long.parseLong(z[2]);
   if(s!=last){w=null;w=new Distance38(Integer.parseInt(z[0]),Double.parseDouble(z[1]),s);last=s;}
   w.trial(Integer.parseInt(z[3]),Double.parseDouble(z[4]),z[5].equals("1"));
  }
 }
}

