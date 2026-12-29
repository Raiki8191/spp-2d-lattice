import java.io.*;
import java.util.*;
// Equal sample sizes. K = max(max(Fa-Fb), max(Fb-Fa)); as b shifts
// right the first maximum cannot decrease and the second cannot increase.
public class Search {
 final int n,sign; final double[][] x; int start,best,where,step;
 final int[][] cache=new int[32001][];
 final ArrayList<Integer> used=new ArrayList<>();
 Search(int n,int s){this.n=n;sign=s;x=new double[5][n];}
 int[] at(int t){
   int key=t+10000;if(cache[key]!=null)return cache[key];
   int[] res=new int[20];int h=0;
   for(int i=0;i<4;i++)for(int j=i+1;j<=4;j++){
      double z=Math.pow(4.,(j-i)*sign*t/10000.);
      double[] a=x[i],b=x[j];int l=0,r=0,p=0,m=0;
      while(l<n&&r<n){
        double u=a[l],v=b[r]*z;
        if(u<=v)l++;if(v<=u)r++;
        p=Math.max(p,l-r);m=Math.max(m,r-l);
      }
      res[h++]=p;res[h++]=m;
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
    start=new int[]{14,8,0}[k]; // skip pairs beginning at indices < 2, 1, 0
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
   int count=in.readInt(),n=in.readInt(),s=in.readInt();var a=new Search(n,s);
   for(int u=0;u<count;u++){
     for(double[] row:a.x)for(int i=0;i<n;i++)row[i]=in.readDouble();
     for(int k=0;k<3;k++)out.writeInt(a.fit(k));
     for(int id:a.used)a.cache[id]=null;a.used.clear();
   }
   out.flush();
 }
}
