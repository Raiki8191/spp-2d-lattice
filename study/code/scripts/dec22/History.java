package spp;
import java.util.*;
import java.io.*;
import java.nio.file.*;
import java.util.zip.*;
import java.util.concurrent.*;
import static spp.Trial.check;

/** Read-only replay. No pair/path generation. */
public class History {
 final int n,m,l;
 int[] u,v,order,end,parent;
 long sum;
 int largest;
 History(int L){l=L;n=L*L;m=2*n;u=new int[m];v=new int[m];order=new int[m];end=new int[m+1];parent=new int[n];}
 void reset(){Arrays.fill(parent,-1);sum=n;largest=1;}
 int find(int i){while(parent[i]>=0){if(parent[parent[i]]>=0)parent[i]=parent[parent[i]];i=parent[i];}return i;}
 void join(int e){
  int a=find(u[e]),b=find(v[e]);if(a==b)return;
  if(parent[a]>parent[b]){int t=a;a=b;b=t;}
  sum+=2L*parent[a]*parent[b];parent[a]+=parent[b];parent[b]=a;largest=Math.max(largest,-parent[a]);
 }
 double S(){return largest==n?0:(sum-1L*largest*largest)/(double)(n-largest);}
 static DataInputStream open(ZipFile z,Path d,String name)throws IOException{
  return new DataInputStream(new BufferedInputStream(z==null?Files.newInputStream(d.resolve(name)):z.getInputStream(z.getEntry(name)),131072));
 }
 static void eq(double x,String s){check(Math.abs(x-Double.parseDouble(s))<1e-7);}
 String run(String[] c)throws Exception{
  long begin=System.nanoTime(),gs=Long.parseLong(c[3]),seed=Long.parseLong(c[4]);
  double q=Double.parseDouble(c[1]);Path d=Path.of(c[5]);int k=0,h=0;
  boolean[] seen=new boolean[m],shorts=new boolean[m];
  try(ZipFile z=c[5].endsWith(".zip")?new ZipFile(d.toFile()):null){
   if(q==0&&z==null){
    var t=FragmentationAnalysis.edges(new SquareLattice(l,BoundaryCondition.PERIODIC));
    for(int e=0;e<m;e++){u[e]=t[e][0];v[e]=t[e][1];}
   }else try(var f=open(z,d,"edges.bin")){
    for(int e=0;e<m;e++){u[e]=f.readInt();v[e]=f.readInt();}
    check(f.read()==-1);
   }
   var rng=new SplittableRandom(gs).split();int num=0;
   for(int e=0;e<m;e++){
    if(shorts[e]=rng.nextDouble()<q){num++;continue;}
    int x=Math.abs(u[e]%l-v[e]%l),y=Math.abs(u[e]/l-v[e]/l);
    check(Math.min(x,l-x)+Math.min(y,l-y)==1);
   }
   if(q>0){
    String meta=c[6].startsWith("spp")?"graph.csv":z==null&&Files.exists(d.resolve("result.csv"))?"result.csv":null;
    if(meta!=null)try(var f=open(z,d,meta)){
     String[] a=new String(f.readAllBytes()).split("\\R")[1].split(",");
     check(Long.parseLong(a[meta.startsWith("g")?3:5])==gs&&Integer.parseInt(a[meta.startsWith("g")?4:6])==num);
    }
   }
   try(var f=open(z,d,c[6])){
    while(f.available()>0){
     int a=f.readInt(),b=f.readInt(),len=f.readInt();check(a!=b&&len>0&&len<n);
     for(int j=0;j<len;j++){int e=f.readInt();check(!seen[e]&&(u[e]==a||v[e]==a));seen[e]=true;order[k++]=e;a^=u[e]^v[e];}
     check(a==b);end[++h]=k;
    }
   }
  }
  reset();int r=k;
  for(int e=0;e<m;e++)if(!seen[e]){order[r++]=e;join(e);}
  int last=largest,best=0,loss=-1,g=0;double s=0,t=0;
  for(int i=h;i>0;i--){int post=largest;double ps=S();
   for(int j=end[i]-1;j>=end[i-1];j--)join(order[j]);
   if(largest-post>=loss){best=i;loss=largest-post;g=largest;s=S();t=ps;}
  }
  int a=end[best-1],b=end[best];
  if(loss<last-1){
   check(q==0);
   int run=Integer.parseInt(d.getFileName().toString().substring(4));
   String[] ext=Files.readString(Path.of("output/torus-cn-transition-v1/extended-L"+l+"-run"+run+".csv")).strip().split(",");
   check(Long.parseLong(ext[4])==gs&&ext[5].equals("request")&&ext[17].equals("true"));
   check(Integer.parseInt(ext[6])>=Integer.parseInt(ext[16])-1);
   for(int j=0;j<6;j++)eq(Double.parseDouble(ext[8+j]),c[7+j]);
   if(Integer.parseInt(ext[15])>h)return c[0]+","+q+","+l+","+gs+","+seed+","+k+",NA,NA,"+last+",NA,NA,NA,NA,NA";
   check(Integer.parseInt(ext[15])==best&&Integer.parseInt(ext[6])==loss);
  }
  eq(g/(double)n,c[7]);eq((g-loss)/(double)n,c[8]);eq(s,c[9]);eq(t,c[10]);eq(a/(double)m,c[11]);eq(b/(double)m,c[12]);
  reset();int[] ptr=new int[n+1],adj=new int[2*(m-a)];
  for(int j=a;j<m;j++){int e=order[j];join(e);ptr[u[e]]++;ptr[v[e]]++;}
  check(largest==g);int root=0;while(-parent[find(root)]!=g)root++;root=find(root);
  boolean[] in=new boolean[n];int[] vs=new int[g];int z=0;
  for(int i=0;i<n;i++){if(in[i]=find(i)==root)vs[z++]=i;if(i>0)ptr[i]+=ptr[i-1];}
  check(z==g);ptr[n]=adj.length;int num=0,left=0;reset();
  for(int j=a;j<m;j++){int e=order[j];adj[--ptr[u[e]]]=v[e];adj[--ptr[v[e]]]=u[e];
   if(!in[u[e]])join(e);else if(shorts[e])num++;else{left++;join(e);}
  }
  int size=1;for(int i:vs)size=Math.max(size,-parent[find(i)]);
  double D=(g-largest)/(double)n;String control="NA";
  if(left>=num){
   reset();var rng=new SplittableRandom(~seed);
   for(int j=a;j<m;j++){int e=order[j];if(in[u[e]]&&!shorts[e]&&rng.nextInt(left--)<num){num--;continue;}join(e);}
   check(num==0);control=Double.toString((g-largest)/(double)n);
  }
  var rng=new SplittableRandom(seed^0x6c8e9cf570932bd5L);
  int[] queue=new int[g],dist=new int[n],mark=new int[n];long total=0;int count=Math.min(64,g);
  for(int i=0;i<count;i++){
   int j=i+rng.nextInt(g-i),src=vs[j];vs[j]=vs[i];queue[0]=src;dist[src]=0;mark[src]=i+1;
   int tail=1;
   for(int p=0;p<tail;p++){int x=queue[p];for(int e=ptr[x];e<ptr[x+1];e++){
    int w=adj[e];if(mark[w]!=i+1){mark[w]=i+1;queue[tail++]=w;dist[w]=dist[x]+1;total+=dist[w];}
   }}check(tail==g);
  }
  return c[0]+","+q+","+l+","+gs+","+seed+","+k+","+best+","+loss+","+last+","+total/(double)(count*(g-1))+","+size/(double)g+","+D+","+control+","+(System.nanoTime()-begin)*1e-9;
 }
 public static void main(String[] args)throws Exception{
  var jobs=Files.readAllLines(Path.of(args[0]));int w=Integer.parseInt(args[2]);
  try(var out=new PrintWriter(Files.newBufferedWriter(Path.of(args[1]),StandardOpenOption.CREATE_NEW));var pool=Executors.newFixedThreadPool(w)){
   out.println("id,q,L,gs,seed,k,index,loss,last,ell_before_64,F0,D_short_gcc,D_lattice,seconds");
   for(int i=0;i<jobs.size();i+=w*3){
    var tasks=new ArrayList<Future<String>>();
    for(String line:jobs.subList(i,Math.min(i+3*w,jobs.size()))){
     String[] a=line.split("\\t");tasks.add(pool.submit(()->{try{return new History(Integer.parseInt(a[2])).run(a);}catch(Throwable e){throw new IOException(line,e);}}));
    }
    for(var t:tasks)out.println(t.get());out.flush();check(!out.checkError());
   }
  }
 }
}

