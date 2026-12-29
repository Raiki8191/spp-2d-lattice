package spp;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Locale;

/** Fixed, deliberately small pilot; refuses to reuse an output directory. */
public final class RewiredPilot {
    private static PrintWriter writer(Path path) throws IOException {
        return new PrintWriter(Files.newBufferedWriter(path, StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW));
    }
    private static void row(PrintWriter writer, Object... fields) {
        for (int i = 0; i < fields.length; i++) {
            if (i > 0) writer.print(',');
            Object value = fields[i];
            if (!(value instanceof Double d && Double.isNaN(d))) writer.print(value);
        }
        writer.println();
        if (writer.checkError()) throw new IllegalStateException("CSV write failed");
    }
    public static void main(String[] args) throws Exception {
        Locale.setDefault(Locale.ROOT);
        if (args.length != 1) throw new IllegalArgumentException("supply NEW output directory");
        Path output = Path.of(args[0]);
        Files.createDirectory(output);
        try (PrintWriter summary = writer(output.resolve("runs.csv"))) {
            summary.println("id,L,N,q,C,replicate,graph_seed,trial_seed,pair_seed,path_seed,M0,A0,B0,realized_q,rewiring_decisions,initial_components,initial_largest,requests,accepted,rejected,stop_reason,elapsed_ns,event_state,r_before,r_after,r_mid,P_before,P_after,deltaP,S_before,S_after,A_before,B_before");
            int id = 0;
            for (int L : new int[] {6,10}) for (int qi = 0; qi < 4; qi++) {
                double q = new double[] {0,.05,.3,1}[qi];
                for (int c : new int[] {1,2,L*L}) for (int rep = 0; rep < 3; rep++) {
                    long graphSeed = SeedUtils.mix64(202611180000L + L * 100 + qi * 10 + rep);
                    long trialSeed = SeedUtils.runSeed(202611180001L, id);
                    var generated = RewiredTorus.generate(L,q,graphSeed);
                    var graph = generated.graph();
                    boolean[] types = generated.typeB();
                    int[][] original = generated.originalEdges();
                    Path runDir = output.resolve(String.format("run-%03d", id));
                    Files.createDirectory(runDir);
                    try (PrintWriter topology = writer(runDir.resolve("topology.csv"))) {
                        topology.println("edge_id,original_source,original_target,source,target,type");
                        for (int e = 0; e < graph.initialEdgeCount(); e++) row(topology,e,original[e][0],original[e][1],graph.edgeSource(e),graph.edgeTarget(e),types[e] ? "B" : "A");
                    }
                    var result = TypedSPPTrial.run(graph,types,c,SeedUtils.pairSeed(trialSeed),SeedUtils.pathSeed(trialSeed),2_000_000);
                    int m = graph.initialEdgeCount();
                    try (PrintWriter states = writer(runDir.resolve("states.csv"))) {
                        states.println("state,step,removed,r,remaining_A,remaining_B,removed_A,removed_B,survival_A,survival_B,components,largest,P,S");
                        for (int i = 0; i < result.states().size(); i++) {
                            var s = result.states().get(i);
                            row(states,i,s.step(),s.removed(),s.r(m),s.remainingA(),s.remainingB(),result.initialA()-s.remainingA(),result.initialB()-s.remainingB(),s.survivalA(result.initialA()),s.survivalB(result.initialB()),s.componentCount(),s.largest(),(double)s.largest()/result.N(),s.S());
                        }
                    }
                    try (PrintWriter trace = writer(runDir.resolve("trace.csv"))) {
                        trace.println("accepted_event,step,source,target,path_order,edge_id,type");
                        for (int i = 0; i < result.removals().size(); i++) {
                            var removal = result.removals().get(i); int[] path = removal.edgeIds();
                            for (int j = 0; j < path.length; j++) row(trace,i+1,removal.demandIndex(),removal.source(),removal.target(),j,path[j],types[path[j]] ? "B" : "A");
                        }
                    }
                    int event = result.maxEvent();
                    var before = result.states().get(event-1); var after = result.states().get(event);
                    var initial = result.states().getFirst();
                    row(summary,id,L,result.N(),q,c,rep,graphSeed,trialSeed,result.pairSeed(),result.pathSeed(),m,result.initialA(),result.initialB(),generated.realizedFraction(),generated.decisions(),initial.componentCount(),initial.largest(),result.requests(),result.accepted(),result.rejected(),result.stopReason(),result.elapsedNanos(),event,before.r(m),after.r(m),(before.r(m)+after.r(m))/2,(double)before.largest()/result.N(),(double)after.largest()/result.N(),(double)(before.largest()-after.largest())/result.N(),before.S(),after.S(),before.remainingA(),before.remainingB());
                    System.out.printf("id=%d L=%d q=%.2f C=%d seed=%d stop=%s ms=%.3f%n",id,L,q,c,graphSeed,result.stopReason(),result.elapsedNanos()/1e6);
                    if (!result.stopReason().equals("ALL_EDGES_REMOVED")) throw new IllegalStateException("incomplete pilot; inspect before continuing");
                    id++;
                }
            }
        }
        Files.writeString(output.resolve("COMPLETE"),"72 small trials; no finite-size fits\n",StandardOpenOption.CREATE_NEW);
    }
}
