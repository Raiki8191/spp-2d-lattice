package spp;
import java.util.*;
import static spp.Trial.check;

public class Validate {
    static int states,interior,ties;
    static void forward(Edge x){
        var g=new SimpleGraph(x.n,x.edges);
        int previous=0,drop=-1,kmax=0,count=0,req=0,prevEnd=0,j=0;
        for(int k=0;k<=x.m;k++){
            if(k>0)check(g.removeEdge(x.order[k-1]));
            long[] v=Check.direct(g);
            int size=(int)v[0];
            check(size==x.G[k]&&v[1]-x.n==x.pairsAt[k]);
            check((size==x.n?0:(v[1]-size*size)/(double)(x.n-size))==x.S[k]);
            if(k>0){
                int loss=previous-size;
                if(loss>drop){drop=loss;kmax=k;count=1;}else if(loss==drop)count++;
            }
            if(k==x.ends[j]){
                req=Math.max(req,prevEnd-size);prevEnd=size;j++;
            }
            previous=size;states++;
        }
        check(kmax==x.best&&count==x.ties&&drop==x.drop&&req==x.requestDrop);
        if(kmax-1>x.ends[x.jumpRequest-1])interior++;
        if(count>1)ties++;
        var u=x.state(kmax-1,false);check(u.G==x.G[kmax-1]&&u.S()==x.S[kmax-1]);
    }
    static void times(boolean one)throws Exception{
        var r=new SplittableRandom(897);
        int samples=4000;
        double[][] sums=new double[4][3];
        int[] first=new int[18];
        for(int i=0;i<samples;i++){
            var x=new Edge(3,0,i);
            if(!one)x.simulate(50000+i,false);
            else {
                var g=new SimpleGraph(9,x.edges);var f=new ExactFinder(g);
                while(x.accepted<18){
                    int a=r.nextInt(9),b=r.nextInt(9);if(a==b)continue;
                    var path=f.find(a,b,1,r);if(path.isEmpty())continue;
                    int[] e=path.get().edgeIds();check(e.length==1&&g.removeEdge(e[0]));
                    x.order[x.accepted]=e[0];x.ends[++x.accepted]=x.accepted;
                }
                first[x.order[0]]++;
            }
            x.observe();x.clock(i+90000,one);
            if(one)check(x.requestDrop==x.drop&&x.accepted==18);
            var g=new SimpleGraph(9,x.edges);
            long direct=0,tc=0;
            for(int j=1;j<=x.accepted;j++){
                int a,b;int[] d=new int[9],queue=new int[9];
                do{
                    a=r.nextInt(9);do{b=r.nextInt(9);}while(b==a);
                    direct++;x.bfs(g,a,false,d,queue);
                }while(d[b]<1||(one&&d[b]>1));
                if(j==x.jumpRequest)tc=direct;
                for(int k=x.ends[j-1];k<x.ends[j];k++)check(g.removeEdge(x.order[k]));
            }
            long[] values={x.t[x.accepted],direct,x.t[x.jumpRequest],tc};
            for(int h=0;h<4;h++){
                double v=values[h];sums[h][0]+=v;sums[h][1]+=v*v;sums[h][2]+=v<= (h<2?120:30)?1:0;
            }
        }
        for(int i=0;i<4;i+=2){
            double se=0;
            for(int h=i;h<i+2;h++){
                double mean=sums[h][0]/samples;
                se+=(sums[h][1]/samples-mean*mean)/samples;
                System.out.printf("C=%s %s %s mean=%.5f cdf=%.5f%n",one?"1":"N",i==0?"end":"tc",h==i?"geom":"direct",mean,sums[h][2]/samples);
            }
            check(Math.abs(sums[i][0]-sums[i+1][0])/samples<5*Math.sqrt(se));
            check(Math.abs(sums[i][2]-sums[i+1][2])/samples<.05);
        }
        if(one){System.out.println(Arrays.toString(first));for(int h:first)check(Math.abs(h-samples/18.)<70);}
    }
    public static void main(String[] args)throws Exception{
        for(int l:new int[]{3,4,7,10})for(double q:new double[]{0,.05,.1,1})for(int i=0;i<10;i++){
            Edge x=new Edge(l,q,i);x.simulate(100+i,false);x.observe();forward(x);
        }
        check(interior>0&&ties>0);
        System.out.println("states="+states+" inside="+interior+" ties="+ties);
        times(false);times(true);
    }
}
