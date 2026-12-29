package spp;
import java.util.*;
public class SurvivalCheck {
    public static void main(String[] args){
        var rng=new SplittableRandom(20261129);
        double[][] sum=new double[3][2],sq=new double[3][2];int count=0;
        for(int run=0;run<1000;run++){
            var g=MethodOne.generate(16,.01,rng.split()).graph();
            boolean[] shortEdge=new boolean[512];int total=0;
            for(int e=0;e<512;e++)if(shortEdge[e]=!RewiredTorus.nearest(16,g.edgeSource(e),g.edgeTarget(e)))total++;
            if(total==0)continue;
            count++;int[] lost={0};
            var sim=new SPPSimulator(g,1,new Random(rng.nextLong()),new Random(rng.nextLong()),(t,u,v,p)->{if(shortEdge[p.edgeIds()[0]])lost[0]++;});
            var loc=new MethodOne.Local(g,1);
            for(int z=0;z<3;z++){
                int k=(z+1)*128;
                while(g.removedEdgeCount()<k){int i=rng.nextInt(loc.count);sim.processRequest(loc.source(i),loc.targets[i]);}
                double[] v={1-(k-lost[0])/(double)(512-total),1-lost[0]/(double)total};
                for(int i=0;i<2;i++){sum[z][i]+=v[i];sq[z][i]+=v[i]*v[i];}
            }
        }
        for(int z=0;z<3;z++)for(int i=0;i<2;i++){
            double m=sum[z][i]/count,se=Math.sqrt((sq[z][i]-count*m*m)/(count*(count-1)));
            System.out.println(count+","+((z+1)*.25)+","+i+","+m+","+se);
            if(Math.abs(m-(1-(z+1)*.25))>4*se)throw new AssertionError();
        }
    }
}
