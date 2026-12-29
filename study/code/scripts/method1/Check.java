package spp;
import java.util.*;
public class Check {
    static void require(boolean ok){if(!ok)throw new AssertionError();}
    static void enumerate(SimpleGraph g,int v,int t,int left,String path,Set<String> found){
        if(left==0){if(v==t)found.add(path);return;}
        for(int i=0;i<g.degree(v);i++){
            int e=g.edgeId(v,i);
            if(g.isEdgeActive(e))enumerate(g,g.neighbor(v,i),t,left-1,path+" "+e,found);
        }
    }
    public static void main(String[] args){
        int L=5,n=L*L;var rng=new SplittableRandom(418);
        for(double q:new double[]{0,.01,.4,1}){
            var init=MethodOne.generate(L,q,rng);var g=init.graph();int far=0;
            for(int e=0;e<2*n;e++)if(!RewiredTorus.nearest(L,g.edgeSource(e),g.edgeTarget(e)))far++;
            require(g.initialEdgeCount()==2*n && (q!=0 || far==0&&init.selected()==0) && (q!=1 || init.selected()==2*n && far>0));
            for(int phase=0;phase<2;phase++){
                if(phase==1)for(int e=0;e<2*n;e+=2)g.removeEdge(e);
                var pairs=new MethodOne.Pairs(g);var ref=new ShortestPathFinder(g);
                Set<Long> choices=new HashSet<>();
                for(long rank=0;rank<pairs.cumulative[pairs.groups-1];rank++)require(choices.add(pairs.orderedPair(rank)));
                for(int u=0;u<n;u++)for(int v=0;v<n;v++)if(u!=v)require(choices.contains(((long)u<<32)|v)==ref.find(u,v,n,rng).isPresent());
            }
            g=MethodOne.generate(L,q,rng.split()).graph();
            for(int c=1;c<=3;c++){
                var loc=new MethodOne.Local(g,c);int[][] freq=new int[n][n];
                for(int i=0;i<loc.count;i++)freq[loc.source(i)][loc.targets[i]]++;
                for(int stage=0;stage<2;stage++){
                    if(stage==1)g.removeEdge(c);
                    var finder=new ShortestPathFinder(g);
                    for(int u=0;u<n;u++)for(int v=0;v<n;v++)if(u!=v){
                        Set<String> paths=new HashSet<>();
                        for(int k=1;k<=c && paths.isEmpty();k++)enumerate(g,u,v,k,"",paths);
                        if(stage==0 && c==1)require(freq[u][v]==(paths.isEmpty()?0:1));
                        if(paths.isEmpty()){require(finder.find(u,v,c,rng).isEmpty());continue;}
                        require(freq[u][v]==1);
                        int draws=paths.size()==1?1:1000*paths.size();
                        Map<String,Integer> counts=new HashMap<>();
                        for(int i=0;i<draws;i++){
                            String s="";for(int e:finder.find(u,v,c,rng).orElseThrow().edgeIds())s+=" "+e;
                            require(paths.contains(s));counts.merge(s,1,Integer::sum);
                        }
                        for(String s:paths)require(Math.abs(counts.getOrDefault(s,0)-draws/(double)paths.size())<7*Math.sqrt(draws/(double)paths.size()));
                    }
                }
            }
        }
        System.out.println("All-pair support and path enumeration checks passed.");
    }
}

