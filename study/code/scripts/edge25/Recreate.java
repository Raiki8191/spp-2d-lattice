package spp;
import java.util.*;
import java.io.*;
import java.security.*;
class Recreate {
 public static void main(String[] args)throws Exception{
    var in=new BufferedReader(new InputStreamReader(System.in));
    for(String line;(line=in.readLine())!=null;){
        String[] a=line.split(" ");
        int l=Integer.parseInt(a[0]);double q=Double.parseDouble(a[1]);long seed=Long.parseLong(a[2]);
        var g=MethodOne.generate(l,q,new SplittableRandom(seed).split()).graph();
        var rng=new SplittableRandom(seed).split();
        var md=MessageDigest.getInstance("SHA-256");
        var bytes=new ByteArrayOutputStream();
        try(var out=new DataOutputStream(new DigestOutputStream(bytes,md))){
            for(int e=0;e<2*l*l;e++){
                out.writeInt(g.edgeSource(e));out.writeInt(g.edgeTarget(e));out.writeBoolean(rng.nextDouble()<q);
            }
        }
        String hash=HexFormat.of().formatHex(md.digest());
        if(!hash.equals(a[3]))throw new AssertionError(seed);
        if(a.length==5)java.nio.file.Files.write(java.nio.file.Path.of(a[4]),bytes.toByteArray(),java.nio.file.StandardOpenOption.CREATE_NEW);
        System.out.println(hash);
    }
 }
}
