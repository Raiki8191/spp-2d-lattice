package spp;
import java.io.*;
import java.nio.file.*;
import java.util.zip.ZipFile;
import static spp.Trial.check;

/** Read only complete archived square-lattice traces. No SPP generation. */
public class ReplayZero {
    static DataInputStream stream(ZipFile z,String name)throws IOException{
        return new DataInputStream(new BufferedInputStream(z.getInputStream(z.getEntry(name))));
    }
    public static void main(String[] args)throws IOException{
        Trial t=new Trial(512,Path.of(args[1]));
        boolean[] seen=new boolean[t.m];
        int k=0;
        try(var z=new ZipFile(args[0]);var in=stream(z,"edges.bin");var paths=stream(z,"spp-0/paths.bin")){
            for(int e=0;e<t.m;e++){
                t.edges[e][0]=in.readInt();t.edges[e][1]=in.readInt();
                check(t.distance(e)==1);
            }
            check(in.read()==-1);
            while(k<t.m){
                int u=paths.readInt(),v=paths.readInt(),length=paths.readInt();
                check(u!=v&&length>0&&length<t.n&&length<=t.m-k);
                for(int j=0;j<length;j++){
                    int e=paths.readInt();check(!seen[e]);seen[e]=true;
                    int[] ends=t.edges[e];check(ends[0]==u||ends[1]==u);
                    u^=ends[0]^ends[1];t.order[k++]=e;
                }
                check(u==v);t.ends[++t.accepted]=k;t.maxPath=Math.max(t.maxPath,length);
            }
            check(paths.read()==-1);
        }
        t.row.put("accepted",t.accepted);t.row.put("max_path_length",t.maxPath);
        t.observe(Long.parseLong(args[2]),64,false);
        check((int)t.row.get("G_initial")==t.n);
        t.save();
    }
}
