package spp;

import java.io.*;
import java.nio.file.*;
import java.util.*;

// Independent reverse replay. Negative root entries store component sizes.
public class VerifySizes {
    final int side=SizeCampaign.L,n=side*side, m=2*n;
    int[] parent=new int[n];
    int largest=1;
    long squares=n;

    int root(int a){
        while(parent[a]>=0){
            if(parent[parent[a]]>=0) parent[a]=parent[parent[a]];
            a=parent[a];
        }
        return a;
    }
    int end(int e){
        int u=e%n;
        return e<n ? u/side*side+(u%side+1)%side : (u+side)%n;
    }
    void add(int e){
        int a=root(e%n), b=root(end(e));
        if(a==b)return;
        if(parent[a]>parent[b]){int tmp=a;a=b;b=tmp;}
        squares+=2L*parent[a]*parent[b];
        parent[a]+=parent[b];parent[b]=a;largest=Math.max(largest,-parent[a]);
    }
    static void check(boolean ok){if(!ok)throw new IllegalStateException("archive verification failed");}
    void verify(Path dir,int c,int run,Set<String> seeds) throws IOException{
        Arrays.fill(parent,-1);
        String[] r=Files.readAllLines(dir.resolve("result.csv")).get(1).split(",");
        check(r[0].equals("PBC")&&r[1].equals("0")&&Integer.parseInt(r[2])==side
            &&Integer.parseInt(r[3])==n&&Integer.parseInt(r[4])==m&&Integer.parseInt(r[5])==c
            &&Integer.parseInt(r[6])==run&&seeds.add(r[7])&&Double.parseDouble(r[19])>0);
        int[] order=new int[m];boolean[] seen=new boolean[m];int k=0,requests=0;
        try(var in=new DataInputStream(new BufferedInputStream(Files.newInputStream(dir.resolve("paths.bin"))))){
            while(in.available()>0){
                int u=in.readInt(),t=in.readInt(),len=in.readInt();requests++;
                check(len>=1&&len<=c&&u!=t);
                for(int i=0;i<len;i++){
                    int e=in.readInt(),a=e%n,b=end(e);check(!seen[e]&&(u==a||u==b));
                    u=(u==a?b:a);seen[e]=true;order[k++]=e;
                }
                check(u==t);
            }
        }
        check(requests==Integer.parseInt(r[18])&&k==Integer.parseInt(r[15]));
        for(int e=0;e<m;e++)if(!seen[e])add(e);
        int finalSize=largest,best=-1,j=0,pre=0;double susceptibility=Double.NaN;
        for(int t=k;t>0;t--){
            int after=largest;add(order[t-1]);int loss=largest-after;
            if(loss>=best){
                best=loss;j=t;pre=largest;
                susceptibility=(double)(squares-(long)pre*pre)/(n-pre);
            }
        }
        check(largest==n&&finalSize==Integer.parseInt(r[16])&&best>=finalSize/2&&best==Integer.parseInt(r[17]));
        check(j==Integer.parseInt(r[10])&&((double)pre/n)==Double.parseDouble(r[11])
            &&Double.compare(susceptibility,Double.parseDouble(r[12]))==0
            &&((j-1.)/m)==Double.parseDouble(r[13])&&((double)best/n)==Double.parseDouble(r[14]));
    }
    public static void main(String[] args)throws Exception{
        var seeds=new HashSet<String>();
        for(int c:SizeCampaign.BUDGETS)if(SizeCampaign.L!=64 || c==3) for(int i=0;i<100;i++)
            new VerifySizes().verify(SizeCampaign.ROOT.resolve("C="+c).resolve("run-%03d".formatted(i)),c,i,seeds);
        System.out.println("Verified "+seeds.size()+" distinct seeds and independent path replays.");
    }
}

