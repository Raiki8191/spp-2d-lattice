package spp;
import java.io.*;
import java.nio.file.*;
import java.util.*;
public class Small {
 static void test() {
    var g=new SimpleGraph(6,new int[][]{{0,1},{1,2},{3,4}});
    for(int pass=0;pass<2;pass++){
      var ps=new MethodOne.Pairs(g);var set=new HashSet<Long>();
      for(int i=0;i<ps.cumulative[ps.groups-1];i++)Audit.ok(set.add(ps.orderedPair(i)));
      for(int a=0;a<6;a++)for(int b=0;b<6;b++)Audit.ok(set.contains(((long)a<<32)|b)==(a!=b&&((a<3-pass&&b<3-pass)||(a>=3&&b>=3&&a<5&&b<5))));
      System.out.println("pairs "+set);if(pass==0)g.removeEdge(1);
    }
    var rng=new SplittableRandom(312);long t=0;
    for(int i=0;i<100000;i++)t+=Edge.waitFor(4./30,rng);
    System.out.println("geometric "+t/1e5);
    int[][] a={{0,1},{0,2},{0,3},{1,4},{2,4},{3,5},{4,6},{5,6}};
    for(int j=0;j<2;j++){
      var f=new ExactFinder(new SimpleGraph(7,a));var rand=new Random(731+j);int[] hits=new int[4];
      for(int i=0;i<90000;i++){var p=f.find(0,6,7,rand).get().edgeIds();hits[a[p[0]][1]]++;}
      System.out.println("path "+Arrays.toString(hits));Collections.reverse(Arrays.asList(a));
    }
    for(int l:new int[]{128,256,512,1024}){
      var f=new ExactFinder(new SquareLattice(l));var r=new Random(l);
      for(int i=0;i<24;i++){
        int u=r.nextInt(l*l),v=r.nextInt(l*l);if(u==v){i--;continue;}
        int x=Math.abs(u%l-v%l),y=Math.abs(u/l-v/l);
        Audit.ok(f.find(u,v,l*l,r).get().edgeIds().length==Math.min(x,l-x)+Math.min(y,l-y));
      }
      f.find(0,50*l+50,l*l,r);System.out.println(l+" "+f.count(50*l+50));
    }
 }
 public static void main(String[] args)throws Exception {
   Path out=Path.of(args[0]);Files.createDirectories(out);test();
   var w=new PrintWriter(out.resolve("sample.csv").toFile());
   w.println("L,q,type,id,seed,Pm,Pp,Sm,Sp,J,k,request,accepted");
   long seed=314000000;
   for(int l:new int[]{4,8,16,32})for(int qi:new int[]{0,1,5,6,7,10,100})for(int type=0;type<=(qi==100?2:0);type++)
    for(int id=0;id<(qi==100||l<=8?100:6);id++){
      seed+=10;Edge u=new Edge(l,qi/100.,seed);
      if(type!=0){
        var r=new Random(seed+5);var used=new HashSet<Integer>();int n=u.n;
        for(int[] e:u.edges){
          int x=r.nextInt(n),y=r.nextInt(n);
          while(x==y||!used.add(Math.min(x,y)*n+Math.max(x,y))){
            if(type==1){x=r.nextInt(n);y=r.nextInt(n);}else y=(y+1)%n;
          }
          e[0]=x;e[1]=y;
        }
      }
      u.simulate(seed+1,false);u.observe();int k=u.best;
      w.println(l+","+qi/100.+","+type+","+id+","+seed+","+u.G[k-1]/(double)u.n+","+u.G[k]/(double)u.n+","+u.S[k-1]+","+u.S[k]+","+u.drop/(double)u.n+","+k+","+u.requestDrop/(double)u.n+","+u.accepted);
      if(id==0&&type==0){
        Path p=Files.createDirectory(out.resolve(""+seed));Trial b=new Trial(l,p);
        for(int i=0;i<u.m;i++)b.edges[i]=u.edges[i].clone();
        b.simulate(seed+1,true);Audit.ok(Arrays.equals(b.order,u.order)&&Arrays.equals(b.ends,u.ends));
        var v=new Volume(l,qi/100.,seed);v.simulate(seed+1,false);v.observe();
        Audit.ok(Arrays.deepEquals(v.edges,u.edges)&&Arrays.equals(v.order,u.order)&&Arrays.equals(v.ends,u.ends)&&Arrays.equals(v.G,u.G)&&Arrays.equals(v.S,u.S)&&v.best==k);
        try(var z=new PrintWriter(p.resolve("states.csv").toFile())){
          z.println("i,a,b,selected,G,S");
          for(int i=0;i<=u.m;i++)z.println(i+","+(i<u.m?u.edges[i][0]+","+u.edges[i][1]+","+u.shortcut[i]:"-1,-1,false")+","+u.G[i]+","+u.S[i]);
        }
      }
    }
   w.close();
 }
}
