package spp;

import java.io.*;
import java.nio.file.*;
import java.util.*;

public final class CheckTorusReplay {
    static TorusReplay.Event compare(int l,TorusProduction.Archive a,List<FragmentationAnalysis.Removal> history) throws Exception {
        var old=FragmentationAnalysis.analyze(a.graph(),history);
        int j=old.edgeEvent().afterEdgeIndex();
        var before=old.state(j-1);
        int loss=before.largestClusterSize()-old.state(j).largestClusterSize();
        int last=old.state(a.k()).largestClusterSize();
        long squares=0;
        // Each vertex contributes its component size; each size-s component contributes s*s.
        for(int size:FragmentationAnalysis.snapshot(a.graph(),old,j-1).componentSizes())squares+=size;
        var e=new TorusReplay(l).analyze(a.graph(),a.order(),a.k());
        int n=l*l;
        if(j!=e.j()||e.edgeId()!=a.order()[j-1]||loss!=e.loss()||last!=e.last()||squares!=e.squares()||
           before.largestClusterSize()!=e.before()||e.certified()!=(loss>=last/2)||
           Double.compare(before.meanClusterSize(),e.susceptibility(n))!=0||before.P(n)!=e.before()/(double)n)
            throw new AssertionError("old/new mismatch "+e);
        System.out.println("L="+l+" removed="+a.k()+" "+e+" certified="+e.certified()+" S="+e.susceptibility(n));
        return e;
    }
    static void example() throws Exception{
        int l=3,n=9;
        var graph=new SquareLattice(l,BoundaryCondition.PERIODIC);
        var replay=new TorusReplay(l);
        int[][] topology=FragmentationAnalysis.edges(graph);
        for(int id=0;id<2*n;id++){
            int u=id%n,v=replay.end(id);
            if(topology[id][0]!=Math.min(u,v)||topology[id][1]!=Math.max(u,v))throw new AssertionError("torus edge "+id);
        }
        // Remove interfaces 0--1, 2--0, then 1--2. Largest drops 9->6->3.
        int[] order={9,10,11,15,16,17,12,13,14};
        var history=new ArrayList<FragmentationAnalysis.Removal>();
        for(int edge:order){
            graph.removeEdge(edge);
            history.add(new FragmentationAnalysis.Removal(history.size()+1,edge%n,replay.end(edge),new int[]{edge}));
        }
        var e=compare(l,new TorusProduction.Archive(graph,order,order.length,history.size()),history);
        if(e.j()!=6||e.loss()!=3||!Double.isNaN(e.susceptibility(n))||e.last()!=3)throw new AssertionError(e);
    }
    public static void main(String[] args)throws Exception{
        example();
        for(int l:new int[]{256,512}){
            Path base=l==256?Path.of("app/out/pbc/edge-event-L256-20261126"):Path.of("app/out/pbc/edge-event-extension-20261126/L=512");
            Path dir=base.resolve("C="+(l*l)).resolve("run-000");
            var history=new ArrayList<FragmentationAnalysis.Removal>();
            var archive=TorusProduction.read(dir.resolve("paths.bin"),l,history);
            var e=compare(l,archive,history);
            var lines=Files.readAllLines(dir.resolve("result.csv"));
            var keys=Arrays.asList(lines.get(0).split(","));var values=lines.get(1).split(",");
            int n=l*l;double[] expected={e.j(),e.loss(),e.last(),archive.k(),(e.j()-1)/(2.*n),e.before()/(double)n,e.susceptibility(n),e.loss()/(double)n};
            String[] metrics={"j","loss","final_largest","removed","r_minus","P_minus","S_minus","delta_P_max"};
            for(int i=0;i<metrics.length;i++)if(Double.compare(Double.parseDouble(values[keys.indexOf(metrics[i])]),expected[i])!=0)throw new AssertionError(metrics[i]);
            if(l==512 && (archive.k()!=266509||e.loss()!=68768||e.last()!=92441))throw new AssertionError("512 regression");
        }
    }
}

