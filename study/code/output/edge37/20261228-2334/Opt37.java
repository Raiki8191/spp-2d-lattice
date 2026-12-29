import java.io.*;
import java.util.*;
// Sample sizes 5:5:5:2. K = max(max(Fa-Fb), max(Fb-Fa)); as b shifts
// right the first maximum cannot decrease and the second cannot increase.
public class Opt37 {
 final int n,sign; final double[][] x; int start,best,where,step;
 final int[][] cache=new int[32001][];
 final ArrayList<Integer> used=new ArrayList<>();
 Opt37(int n,int last,int s){this.n=n;sign=s;x=new double[4][n];x[3]=new double[last];}
 int[] at(int t){
   int key=t+10000;if(cache[key]!=null)return cache[key];
   int[] res=new int[20];int h=0;
   for(int i=0;i<3;i++)for(int j=i+1;j<=3;j++){
      double z=Math.pow(4.,(j-i)*sign*t/10000.);
      double[] a=x[i],b=x[j];int l=0,r=0,p=0,m=0;
      while(l<a.length&&r<b.length){
        double u=a[l],v=b[r]*z;
        if(u<=v){do{l++;}while(l<a.length&&a[l]==u);}if(v<=u){do{r++;}while(r<b.length&&b[r]*z==v);}
        int d=l*b.length-r*a.length;p=Math.max(p,d);m=Math.max(m,-d);
      }
      int div=(n==b.length?n/2:n/5);res[h++]=p/div;res[h++]=m/div;
   }
   used.add(key);return cache[key]=res;
 }
 void update(int t){
    int[] a=at(t);int d=0;
    for(int h=start;h<20;h+=2)d+=Math.max(a[h],a[h+1]);
    if(d<best||(d==best&&t<where)){best=d;where=t;}
 }
 void visit(int l,int r){
    if(r-l<=step)return;
    int[] a=at(l),b=at(r);int low=0;
    for(int h=start;h<20;h+=2)low+=Math.max(Math.min(a[h],b[h]),Math.min(a[h+1],b[h+1]));
    if(low>best||(low==best&&l>=where))return;
    int mid=l+((r-l)/step/2)*step;update(mid);visit(l,mid);visit(mid,r);
 }
 int search(int lo,int hi,int stride){
    step=stride;best=Integer.MAX_VALUE;update(lo);update(hi);visit(lo,hi);return where;
 }
 int fit(int k){
    start=new int[]{6,0}[k]; // skip pairs beginning at indices < 2, 1, 0
    int lo=sign==1?-1000:3000,hi=sign==1?4000:12000;
    while(true){
      int center=search(lo,hi,10);
      if(center==lo){lo-=1000;continue;}
      if(center==hi){hi+=1000;continue;}
      int ans=search(center-100,center+100,1);
      if(ans<=lo){lo-=1000;continue;}if(ans>=hi){hi+=1000;continue;}
      return ans;
    }
 }
 public static void main(String[] args)throws Exception {
   var in=new DataInputStream(new BufferedInputStream(System.in,65536));
   var out=new DataOutputStream(new BufferedOutputStream(System.out));
   int count=in.readInt(),n=in.readInt(),last=in.readInt(),s=in.readInt();if(5*last!=2*n||n%10!=0)throw new IOException();var a=new Opt37(n,last,s);
   for(int u=0;u<count;u++){
     for(double[] row:a.x)for(int i=0;i<row.length;i++)row[i]=in.readDouble();
     for(int k=0;k<2;k++)out.writeInt(a.fit(k));
     for(int id:a.used)a.cache[id]=null;a.used.clear();
   }
   out.flush();
 }
}
