package spp;

import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.concurrent.*;

public final class TorusProduction {
    static final Path ROOT = Path.of("app/out/pbc/torus-edge-cn-22000-v1");
    static final String HEADER = "L,N,M,C,q,boundary,run,seed,pair_seed,path_seed,j,edge_id,loss,before,squares_before,final_largest,r_minus,P_minus,S_minus,delta_P_max,removed,proposals,accepted,rejected,snapshots,bfs_visited,reverse_checks,snapshot_seconds,bfs_path_seconds,reverse_seconds,history_io_seconds,elapsed_seconds,stop";
    static final int[] SIZES = {32,64,128,256,512,1024};
    static int target(int l) {
        if (Arrays.stream(SIZES).noneMatch(size -> size == l)) throw new IllegalArgumentException("size");
        return l <= 256 ? 5000 : 1000;
    }
    static long seed(int l,int run) { return SeedUtils.runSeed(2026120400000000L + (long)l*10000,run); }
    static void require(boolean ok,String message) throws IOException { if (!ok) throw new IOException(message); }
    static double seconds(long ns) { return ns * 1e-9; }
    static String sha(Path file) throws Exception {
        var md=MessageDigest.getInstance("SHA-256");
        try(var in=new DigestInputStream(Files.newInputStream(file),md)){ in.transferTo(OutputStream.nullOutputStream()); }
        return HexFormat.of().formatHex(md.digest());
    }

    record Archive(SquareLattice graph,int[] order,int k,int accepted) {}
    static Archive read(Path file,int l,List<FragmentationAnalysis.Removal> reference) throws Exception {
        int n=l*l;
        var graph=new SquareLattice(l,BoundaryCondition.PERIODIC);
        int[] order=new int[2*n], seen=new int[n];
        int k=0,h=0;
        try(var stream=new BufferedInputStream(Files.newInputStream(file)); var in=new DataInputStream(stream)){
            while(true){
                stream.mark(1);
                if(stream.read()==-1)break;
                stream.reset();
                int source=in.readInt(), dest=in.readInt(), len=in.readInt();
                require(source>=0 && source<n && dest>=0 && dest<n && source!=dest && len>0 && len<n && len<=order.length-k,"invalid path header");
                int current=source, start=k;
                seen[current]=++h;
                for(int i=0;i<len;i++){
                    int edge=in.readInt();
                    require(edge>=0 && edge<2*n && graph.removeEdge(edge),"invalid or repeated edge");
                    int next=-1;
                    for(int a=0;a<graph.degree(current);a++) if(graph.edgeId(current,a)==edge)next=graph.neighbor(current,a);
                    require(next>=0 && seen[next]!=h,"broken or repeated path vertex");
                    current=next; seen[current]=h; order[k++]=edge;
                }
                require(current==dest,"path endpoint");
                if(reference!=null)reference.add(new FragmentationAnalysis.Removal(h,source,dest,Arrays.copyOfRange(order,start,k)));
            }
        }
        return new Archive(graph,order,k,h);
    }

    static String identity(int l,int run){
        int n=l*l;long seed=seed(l,run);
        return l+","+n+","+(2*n)+","+n+",0,PBC,"+run+","+seed+","+SeedUtils.pairSeed(seed)+","+SeedUtils.pathSeed(seed);
    }
    static String eventFields(TorusReplay.Event e,int n){
        return e.j()+","+e.edgeId()+","+e.loss()+","+e.before()+","+e.squares()+","+e.last()+","+((e.j()-1)/(2.*n))+","+(e.before()/(double)n)+","+e.susceptibility(n)+","+(e.loss()/(double)n);
    }
    static void verify(Path dir,int l,int run)throws Exception{
        Path paths=dir.resolve("paths.bin"),result=dir.resolve("result.csv");
        require(Files.readString(dir.resolve("complete.sha256")).equals(sha(paths)+" "+sha(result)),"archive hash mismatch "+dir);
        var a=read(paths,l,null);
        var e=new TorusReplay(l).analyze(a.graph,a.order,a.k);
        var lines=Files.readAllLines(result);
        require(lines.size()==2 && lines.get(0).equals(HEADER),"invalid CSV "+dir);
        String prefix=identity(l,run)+","+eventFields(e,l*l)+","+a.k+",";
        String[] row=lines.get(1).split(",");
        require(e.certified() && lines.get(1).startsWith(prefix) && row.length==HEADER.split(",").length &&
                row[32].equals("CERTIFIED") && Long.parseLong(row[22])==a.accepted &&
                Long.parseLong(row[21])-a.accepted==Long.parseLong(row[23]),"verification failed "+dir);
    }

    // The size-level batch lock covers discovery, verification and publication.
    static Map<Integer,List<Path>> partials(Path parent)throws IOException{
        var byRun=new HashMap<Integer,List<Path>>();
        var name=java.util.regex.Pattern.compile("partial-([0-9]{1,4})-.+");
        try(var entries=Files.newDirectoryStream(parent,"partial-*")){
            for(Path entry:entries){
                var match=name.matcher(entry.getFileName().toString());
                if(match.matches()){
                    byRun.computeIfAbsent(Integer.parseInt(match.group(1)),key->new ArrayList<>()).add(entry);
                }
            }
        }
        for(var candidates:byRun.values())candidates.sort(Comparator.naturalOrder());
        return byRun;
    }

    static void publish(Path tmp,Path dest)throws IOException,InterruptedException{
        // Both names are siblings. Do not request REPLACE_EXISTING (ATOMIC_MOVE
        // also leaves replacement of an existing target provider-specific).
        for(int attempt=0;;attempt++){
            try{
                Files.move(tmp,dest);
                return;
            }catch(FileSystemException denied){
                // Windows can also report a sharing violation as a plain
                // FileSystemException with a localized reason string.
                if(attempt==7 || !(denied instanceof AccessDeniedException ||
                        denied.getClass()==FileSystemException.class))throw denied;
                long delay=Math.min(100L<<attempt,2000L);
                System.err.printf("Move denied for %s, retry %d/7 in %d ms%n",tmp,attempt+1,delay);
                Thread.sleep(delay);
            }
        }
    }

    static void one(Path parent,int l,int run,List<Path> candidates)throws Exception{
        Path dest=parent.resolve("run-%04d".formatted(run));
        if(!Files.notExists(dest,LinkOption.NOFOLLOW_LINKS)){verify(dest,l,run);return;}
        for(Path candidate:candidates){
            if(Files.notExists(candidate.resolve("complete.sha256")))continue;
            verify(candidate,l,run);
            publish(candidate,dest);
            return;
        }
        Path tmp=Files.createTempDirectory(parent,"partial-"+run+"-");
        long start=System.nanoTime(),seed=seed(l,run);
        int n=l*l,m=2*n;
        var graph=new SquareLattice(l,BoundaryCondition.PERIODIC);
        var proposals=new SplittableRandom(SeedUtils.pairSeed(seed));
        var pathsRandom=new Random(SeedUtils.pathSeed(seed));
        var finder=new ShortestPathFinder(graph);
        var replay=new TorusReplay(l);
        int[] order=new int[m];
        int k=0,accepted=0,snapshots=0,checks=0,nextSnapshot=0,nextCheck=m/2;
        long attempts=0,visited=0,snapshotNs=0,searchNs=0,reverseNs=0,ioNs=0;
        PairSnapshot pairs=null;
        TorusReplay.Event event;
        long clock=System.nanoTime();
        try(var out=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(tmp.resolve("paths.bin"))))){
            ioNs+=System.nanoTime()-clock;
            while(true){
                if(k>=nextSnapshot){
                    clock=System.nanoTime(); pairs=new PairSnapshot(graph); snapshotNs+=System.nanoTime()-clock;
                    snapshots++; nextSnapshot=k+1024;
                }
                long pair=pairs.draw(proposals);
                int source=(int)(pair>>>32),target=(int)pair;
                clock=System.nanoTime();
                var path=finder.find(source,target,n,pathsRandom);
                searchNs+=System.nanoTime()-clock;
                attempts++; visited+=finder.lastSearchVisitedVertices();
                if(path.isEmpty())continue;
                accepted++;
                int[] edges=path.get().edgeIds();
                for(int edge:edges){require(graph.removeEdge(edge),"inactive selected edge");order[k++]=edge;}
                clock=System.nanoTime();
                out.writeInt(source);out.writeInt(target);out.writeInt(edges.length);
                for(int edge:edges)out.writeInt(edge);
                ioNs+=System.nanoTime()-clock;
                if(k<nextCheck)continue;
                clock=System.nanoTime();event=replay.analyze(graph,order,k);reverseNs+=System.nanoTime()-clock;checks++;
                if(event.certified())break;
                nextCheck=Math.min(m,k+4096);
            }
            clock=System.nanoTime();
        }
        ioNs+=System.nanoTime()-clock;
        String row=identity(l,run)+","+eventFields(event,n)+","+k+","+attempts+","+accepted+","+(attempts-accepted)+","+snapshots+","+visited+","+checks+","+seconds(snapshotNs)+","+seconds(searchNs)+","+seconds(reverseNs)+","+seconds(ioNs)+","+seconds(System.nanoTime()-start)+",CERTIFIED";
        Path result=tmp.resolve("result.csv");
        Files.writeString(result,HEADER+"\n"+row+"\n");
        Files.writeString(tmp.resolve("complete.sha256"),sha(tmp.resolve("paths.bin"))+" "+sha(result));
        verify(tmp,l,run);
        publish(tmp,dest);
    }
    public static void main(String[] args)throws Exception{
        if(args.length==1 && args[0].equals("plan")){
            int total=0;
            for(int l:SIZES){int count=target(l);total+=count;System.out.printf("L=%d N=C=%d runs=0..%d count=%d output=%s%n",l,l*l,count-1,count,ROOT.resolve("L="+l).toAbsolutePath());}
            System.out.println("PBC q=0 total="+total);return;
        }
        int l=Integer.parseInt(args[0]), count=Integer.parseInt(args[1]),workers=Integer.parseInt(args[2]);
        if(count==0)count=target(l);
        if(count<1||count>target(l)||workers<1)throw new IllegalArgumentException("invalid count/workers");
        Path parent=ROOT.resolve("L="+l);Files.createDirectories(parent);
        try(var channel=java.nio.channels.FileChannel.open(parent.resolve("batch.lock"),StandardOpenOption.CREATE,StandardOpenOption.WRITE);
            var lock=channel.tryLock()){
            require(lock!=null,"size already running");
            runBatch(parent,l,count,workers);
        }
    }

    static void runBatch(Path parent,int l,int count,int workers)throws Exception{
        var candidates=partials(parent);
        int verified=0;
        try(var pool=Executors.newFixedThreadPool(workers)){
            var jobs=new ExecutorCompletionService<Integer>(pool);
            for(int id=0;id<count;id++){
                int run=id;
                jobs.submit(()->{
                    try{one(parent,l,run,candidates.getOrDefault(run,List.of()));}
                    catch(Exception e){throw new IOException("L="+l+" run="+run,e);}
                    return run;
                });
            }
            for(int i=0;i<count;i++){
                try{
                    int run=jobs.take().get();
                    System.out.printf("L=%d run=%d verified %d/%d%n",l,run,++verified,count);
                }catch(ExecutionException failed){
                    if(failed.getCause() instanceof Error fatal)throw fatal;
                    failed.getCause().printStackTrace(System.err);
                }
            }
        }
        require(verified==count,"L="+l+" verified="+verified+"/"+count+" failed="+(count-verified));
    }
}

