package spp;
import java.nio.file.*;
import java.util.*;

// Small regression fixture against the full-history q>0 pilot.
public class ComparePilot {
 public static void main(String[] args)throws Exception{
    Path out=Path.of(args[0]);int l=8;long seed=DetailPilot.graphSeed(l,5,0);
    var initial=MethodOne.generate(l,.05,new SplittableRandom(seed).split());
    Path old=Files.createDirectory(out.resolve("old")),current=Files.createDirectory(out.resolve("current"));
    DetailPilot.trial(l,5,0,0,initial.selected(),DetailPilot.endpoints(initial.graph()),old);
    StudentTrial.main(new String[]{"8",".05","64",""+seed,""+(seed+1),""+(seed+2),current.toString()});
    if(Files.mismatch(old.resolve("paths.bin"),current.resolve("paths.bin"))!=-1)throw new AssertionError();
    List<String> a=Files.readAllLines(old.resolve("events.csv")),b=Files.readAllLines(current.resolve("events.csv"));
    for(String field:List.of("unit","delta","P_minus","P_plus","S_minus","S_plus","r_minus","r_plus","initial_G","initial_components")){
        int i=Arrays.asList(a.get(0).split(",")).indexOf(field),j=Arrays.asList(b.get(0).split(",")).indexOf(field);
        for(int r=1;r<=2;r++)if(!a.get(r).split(",")[i].equals(b.get(r).split(",")[j]))throw new AssertionError(field);
    }
 }
}
