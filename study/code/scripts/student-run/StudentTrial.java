package spp;
import java.io.*;
import java.nio.file.*;
import java.util.*;

/** Single independent trial on a reproducibly regenerated method1 topology. */
public class StudentTrial {
 public static void main(String[] args)throws Exception{
    int l=Integer.parseInt(args[0]),n=Math.multiplyExact(l,l),c=Integer.parseInt(args[2]);
    var graph=MethodOne.generate(l,Double.parseDouble(args[1]),new SplittableRandom(Long.parseLong(args[3])).split()).graph();
    var pairsRng=new SplittableRandom(Long.parseLong(args[4]));
    var pathsRng=new Random(Long.parseLong(args[5]));
    Path dir=Path.of(args[6]);
    var history=new ArrayList<FragmentationAnalysis.Removal>();
    var finder=new ShortestPathFinder(graph);
    int next=0,miss=0;MethodOne.Pairs pairs=null;
    try(var out=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(dir.resolve("edges.bin"))))){
        for(int e=0;e<2*n;e++){out.writeInt(graph.edgeSource(e));out.writeInt(graph.edgeTarget(e));}
    }
    try(var out=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(dir.resolve("paths.bin"))))){
        while(graph.remainingEdgeCount()>0){
            if(graph.removedEdgeCount()>=next||miss>=256){
                pairs=new MethodOne.Pairs(graph);next=graph.removedEdgeCount()+Math.max(32,2*n/128);miss=0;
            }
            long pair=pairs.orderedPair(pairsRng.nextLong(pairs.cumulative[pairs.groups-1]));
            int u=(int)(pair>>>32),v=(int)pair;
            var found=finder.find(u,v,c,pathsRng);
            if(found.isEmpty()){miss++;continue;}
            miss=0;int[] edges=found.get().edgeIds();
            history.add(new FragmentationAnalysis.Removal(history.size()+1,u,v,edges));
            out.writeInt(u);out.writeInt(v);out.writeInt(edges.length);
            for(int e:edges){if(!graph.removeEdge(e))throw new AssertionError();out.writeInt(e);}
        }
    }
    var a=FragmentationAnalysis.analyze(graph,history);
    try(var w=Files.newBufferedWriter(dir.resolve("events.csv"))){
        w.write("unit,delta,P_minus,P_plus,S_minus,S_plus,r_minus,r_plus,length,accepted_request,initial_G,initial_components,certified\n");
        for(var e:List.of(a.edgeEvent(),a.demandEvent())){
            int i=e.beforeEdgeIndex(),j=e.afterEdgeIndex();var before=a.state(i);var after=a.state(j);
            w.write((e==a.edgeEvent()?"edge":"request")+","+(before.largestClusterSize()-after.largestClusterSize())/(double)n+","+before.P(n)+","+after.P(n)+","+before.meanClusterSize()+","+after.meanClusterSize()+","+i/(2.*n)+","+j/(2.*n)+","+e.pathLength()+","+e.demandIndex()+","+a.state(0).largestClusterSize()+","+a.state(0).componentCount()+",true\n");
        }
    }
 }
}
