package spp;
import java.util.*;
class Check38{
 public static void main(String[] args)throws Exception{
  int mid=0,tie=0,checked=0;
  for(int h=0;h<60;h++){
   var w=new Distance38(5,new double[]{0,.02,.06,.1,1}[h%5],90100+h);
   w.simulate(30100+h,false);w.observe();
   int prev=0,drop=-1,best=-1;
   boolean[][] g=new boolean[w.n][w.n],loc=new boolean[w.n][w.n];
   for(int e=0;e<w.m;e++){
    int a=w.a[e],b=w.b[e];Trial.check(a!=b&&!g[a][b]);g[a][b]=g[b][a]=true;loc[a][b]=loc[b][a]=!w.shortcut[e];
   }
   for(int k=0;k<=w.m;k++){
    w.build(k);
    for(boolean local:new boolean[]{false,true}){
     var graph=local?loc:g;var ref=Test36.gcc(graph);int[] x=w.members(w.state(k,local));
     Trial.check(x.length==ref.cardinality());
     for(int v:x)Trial.check(ref.get(v));
     for(int v=0;v<w.n;v++){w.walk(v,local);Trial.check(Arrays.equals(Test36.distances(graph,v),w.dist));checked++;}
     if(!local){
      Trial.check(x.length==w.G[k]);
      if(k>0&&prev-x.length>drop){best=k;drop=prev-x.length;}
      prev=x.length;
     }
    }
    if(k<w.m){int e=w.order[k],a=w.a[e],b=w.b[e];Trial.check(g[a][b]);g[a][b]=g[b][a]=loc[a][b]=loc[b][a]=false;}
   }
   Trial.check(best==w.best&&drop==w.drop);
   if(w.ties>1)tie++;
   if(best>w.ends[w.jumpRequest-1]+1)mid++;
  }
  System.out.println("distances="+checked+" inside="+mid+" ties="+tie);
 }
}
