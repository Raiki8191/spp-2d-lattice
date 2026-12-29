package spp;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import static spp.Trial.check;
public class Compare36 {
 public static void main(String[] args)throws Exception{
  if(args.length>0){
   try(var reader=new BufferedReader(new InputStreamReader(System.in))){
    for(String line;(line=reader.readLine())!=null;){
     var f=line.split(" ");var v=new Measure36(1024,Double.parseDouble(f[1]),Long.parseLong(f[2]));
     System.out.println(f[0]+" "+v.fingerprint()+" "+v.row.get("nonlocal"));
    }
   }
   return;
  }
  int interior=0,tests=0;
  for(double q:new double[]{.05,.06,.07})for(long s=9600;s<9608;s++){
   var v=new Measure36(16,q,s);var a=new Volume(16,q,s);
   v.simulate(s+1,false);a.simulate(s+1,false);v.observe();a.observe();
   check(Arrays.equals(a.order,v.order)&&Arrays.equals(a.ends,v.ends)&&a.best==v.best&&a.drop==v.drop);
   if(a.best>a.ends[a.jumpRequest-1]+1)interior++;
   for(int k:new int[]{0,v.best-1}){
    StringBuilder u=new StringBuilder(),b=new StringBuilder();
    a.mass(k,s+4,256,"id",u,false,null);v.mass(k,s+4,64,"id",b,false,null);
    check(b.toString().lines().count()==1&&u.toString().startsWith(b.toString()));
   }
   tests++;
  }
  check(interior>0);System.out.println("same deletion order, k, 64-source A/B histograms "+tests+" interior "+interior);
 }
}
