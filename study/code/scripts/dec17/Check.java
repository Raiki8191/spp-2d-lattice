package spp;
import java.nio.file.*;
import java.util.*;
import java.io.*;
import static spp.Trial.check;

class Check {
    static int states,ties,near;
    // Independent forward traversal, selecting the first maximum by vertex order.
    static long[] direct(SimpleGraph g){
        int n=g.vertexCount(),G=0;
        long sum=0;
        boolean[] seen=new boolean[n];
        for(int v=0;v<n;v++)if(!seen[v]){
            ArrayDeque<Integer> q=new ArrayDeque<>();
            q.add(v);seen[v]=true;int count=0;
            while(!q.isEmpty()){
                int a=q.remove();count++;
                for(int j=0;j<g.degree(a);j++){
                    int w=g.neighbor(a,j);
                    if(!seen[w]&&g.isEdgeActive(g.edgeId(a,j))){q.add(w);seen[w]=true;}
                }
            }
            G=Math.max(G,count);sum+=(long)count*count;
        }
        return new long[]{G,sum};
    }
    static void one(Path dir,int l,double q,long seed)throws Exception{
        Trial t=new Trial(l,Files.createDirectory(dir));
        t.generate(q,seed);
        var graph=new SimpleGraph(t.n,t.edges);
        var plain=MethodOne.generate(l,0,new SplittableRandom(10)).graph();
        var again=MethodOne.generate(l,q,new SplittableRandom(seed).split()).graph();
        for(int e=0;e<t.m;e++){
            check(again.edgeSource(e)==t.edges[e][0]&&again.edgeTarget(e)==t.edges[e][1]);
            if(q==1||q==0)check(t.shortcut[e]==(q==1));
            if(!t.shortcut[e])check(t.distance(e)==1&&plain.edgeSource(e)==t.edges[e][0]&&plain.edgeTarget(e)==t.edges[e][1]);
            else if(t.distance(e)==1)near++;
            if(q==0)check(graph.degree(e/2)==4);
        }
        t.simulate(seed+1,true);
        Trial twin=new Trial(l,dir);twin.load(dir.resolve("graph.bin"));
        twin.simulate(seed+1,false);
        check(Arrays.equals(t.order,twin.order)&&Arrays.equals(t.ends,twin.ends));
        t.observe(seed+1,64,true);
        int best=0,loss=-1,k=0,last=t.n,nt=0;
        double peak=-1;
        var reference=new ShortestPathFinder(graph);
        int grid=0;
        try(var input=new DataInputStream(Files.newInputStream(dir.resolve("paths.bin")));
            var pc=new DataInputStream(Files.newInputStream(dir.resolve("P.bin")));
            var sc=new DataInputStream(Files.newInputStream(dir.resolve("curve.bin")))){
            for(int i=0;i<=t.accepted;i++){
                if(i>0){
                    int v=input.readInt(),goal=input.readInt(),len=input.readInt();
                    check(reference.find(v,goal,t.n,new Random(i)).orElseThrow().edgeIds().length==len);
                    for(int j=0;j<len;j++){
                        int e=input.readInt();check(e==t.order[k++]&&graph.removeEdge(e));
                        int[] p=t.edges[e];check(p[0]==v||p[1]==v);v^=p[0]^p[1];
                    }
                    check(v==goal&&k==t.ends[i]);
                }
                long[] a=direct(graph);
                var uf=t.state(k,false);states++;
                check(uf.G==a[0]&&uf.sum==a[1]);
                while(grid<=4096&&(i==t.accepted||grid*(long)t.m<t.ends[i+1]*4096L)){
                    check(pc.readDouble()==a[0]/(double)t.n);
                    check(sc.readDouble()==(a[0]==t.n?0:(a[1]-a[0]*a[0])/(double)(t.n-a[0])));
                    grid++;
                }
                peak=Math.max(peak,uf.S());
                if(i>0){
                    if(last-uf.G>loss){loss=last-uf.G;best=i;nt=1;}
                    else if(last-uf.G==loss)nt++;
                }
                last=uf.G;
            }
        }
        check(grid==4097);
        if(nt>1)ties++;
        check(k==t.m&&best==(int)t.row.get("accepted_index")&&peak==(double)t.row.get("S_max"));
        int before=t.ends[best-1];
        var copy=new SimpleGraph(t.n,t.edges);
        for(int i=0;i<t.m;i++)if(i<before||t.shortcut[t.order[i]])check(copy.removeEdge(t.order[i]));
        check(direct(copy)[0]==(int)t.row.get("G_without"));
        for(String tag:t.hist.keySet())check(Arrays.stream(t.hist.get(tag)).sum()==
            (int)t.row.get("short_"+(tag.endsWith("_gcc")?"gcc_":"")+tag.replace("_gcc","")));
    }
    static void outside(Path base){
        // The shortcut 0-5-4 bypasses part of the path 0-1-2-3-4.
        Trial t=new Trial(3,base);
        int[][] e={{0,1},{1,2},{2,3},{3,4},{0,5},{5,4},{6,7},{7,8}};
        int a=t.m-e.length;
        for(int i=0;i<e.length;i++){
            t.edges[i]=e[i];t.order[a+i]=i;t.shortcut[i]=i==4||i==5||i==7;
        }
        var pre=t.state(a,false);
        t.row.put("short_gcc_before",2);t.row.put("local_gcc_before",4);
        t.matched(new SimpleGraph(9,e),pre,a,123,64);
        check((int)t.row.get("V0_size")==5&&(int)t.row.get("paired_sources")==5);
        check((double)t.row.get("ell_without")==2.0);
        check((double)t.row.get("ell_with")==1.8);
        check(Math.abs((double)t.row.get("R_length")-.1)<1e-12);
        check((int)t.row.get("G_short_gcc_removed")==5);
        // Two cuts in the 6-cycle give a largest piece of size 3 to 5.
        check((int)t.row.get("control_G")>=3&&(int)t.row.get("control_G")<=5);
        // Both interventions split H below an untouched external component.
        int[][] other={{0,1},{2,3},{1,2},{3,4},{5,6},{6,7},{7,8}};
        t=new Trial(3,base);a=t.m-other.length;
        for(int i=0;i<other.length;i++){
            t.edges[i]=other[i];t.order[a+i]=i;t.shortcut[i]=i==2||i==3;
        }
        t.row.put("short_gcc_before",2);t.row.put("local_gcc_before",2);
        t.matched(new SimpleGraph(9,other),t.state(a,false),a,456,64);
        check((int)t.row.get("V0_size")==2);
        check((int)t.row.get("G_short_gcc_removed")==4&&(int)t.row.get("control_G")==4);
    }
    public static void main(String[] args)throws Exception{
        Path base=Files.createTempDirectory(Path.of(args[0]),"checks-");
        outside(base);
        int i=0;
        for(int l:new int[]{3,4,6,9})for(double q:new double[]{0,.01,.2,1})for(int r=0;r<4;r++)
            one(base.resolve("t"+i++),l,q,18343+i);
        var g=new SimpleGraph(8,new int[][]{{0,1},{0,2},{0,3},{1,4},{2,4},{3,5},{4,6},{5,6}});
        var f=new ExactFinder(g);var rng=new Random(1729);
        check(f.find(0,7,8,rng).isEmpty()&&g.removedEdgeCount()==0);
        int[] counts=new int[3];
        for(int j=0;j<60000;j++)counts[f.find(0,6,8,rng).orElseThrow().edgeIds()[0]]++;
        for(int x:counts)check(Math.abs(x-20000)<600);
        var large=new SimpleGraph(10000,FragmentationAnalysis.edges(new SquareLattice(100)));
        var bf=new ExactFinder(large);
        check(bf.find(0,5050,10000,rng).orElseThrow().edgeIds().length==100);
        java.math.BigInteger bin=java.math.BigInteger.ONE;
        for(int j=1;j<=50;j++)bin=bin.multiply(java.math.BigInteger.valueOf(50+j)).divide(java.math.BigInteger.valueOf(j));
        check(bf.count(5050).equals(bin.shiftLeft(2)));
        System.out.println("PASS trials="+i+" states="+states+" ties="+ties+" adjacent replacements="+near+" paths="+Arrays.toString(counts)+" big="+bf.count(5050));
    }
}
