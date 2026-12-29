package spp;
import java.io.*;
import java.util.*;
public class Worker37 extends Measure36 {
 Worker37(int l,double q,long s){super(l,q,s);}
 void independent(){
  boolean[][] g=new boolean[n][n];
  for(var e:edges){check(e[0]!=e[1]&&!g[e[0]][e[1]]);g[e[0]][e[1]]=g[e[1]][e[0]]=true;}
  int max=0,at=0,prev=n;
  for(int k=0;k<=m;k++){
   int big=0;long sum=0;boolean[] seen=new boolean[n];
   for(int v=0;v<n;v++)if(!seen[v]){
    int c=0;int[] ds=Test36.distances(g,v);
    for(int w=0;w<n;w++)if(ds[w]>=0){c++;seen[w]=true;}
    big=Math.max(big,c);sum+=(long)c*c;
   }
   check(big==G[k]&&S[k]==(big==n?0:(sum-(long)big*big)/(double)(n-big)));
   if(k>0&&prev-big>max){at=k;max=prev-big;}prev=big;
   if(k<m){var e=edges[order[k]];check(g[e[0]][e[1]]);g[e[0]][e[1]]=g[e[1]][e[0]]=false;}
  }
  check(best==at&&drop==max);
 }
 public static void main(String[] args)throws Exception{
  var in=new BufferedReader(new InputStreamReader(System.in));
  for(String line;(line=in.readLine())!=null;){
   String[] a=line.split(" ");long seed=Long.parseLong(a[2]);
   var w=new Worker37(Integer.parseInt(a[0]),Double.parseDouble(a[1]),seed);
   System.out.println(w.fingerprint());
   for(int j=Integer.parseInt(a[3]);j<10;j++){
    w.accepted=w.maxPath=0;w.simulate(seed+10*j+1,false);w.observe();
    if(w.L<=8)w.independent();
    int k=w.best,h=w.jumpRequest,b=w.ends[h-1];
    System.out.println(k+" "+w.ties+" "+w.drop/(double)w.n+" "+w.requestDrop/(double)w.n+" "+w.G[k-1]/(double)w.n+" "+w.G[k]/(double)w.n+" "+w.S[k-1]+" "+w.S[k]+" "+(k-b)+" "+(w.ends[h]-b)+" "+w.order[k-1]);
   }
  }
 }
}
