package com.mitogex;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class PipelineRunTest {
    @TempDir
    Path root;
    private RuntimePaths paths;

    @BeforeEach
    void scripts() throws IOException {
        paths = RuntimePaths.fromWorkingDirectory(root);
        Files.createDirectories(paths.scriptsDir());
        Files.createDirectories(root.resolve("in"));
        for (String name : List.of("select_dir", "align_rCRS", "sort_rCRS", "mitPipeline_rCRS", "alignQuality_rCRS", "annotate_rCRS",
                "haplogroupClassifier_rCRS", "phylogenetic_rCRS", "webIndex_rCRS")) {
            script(name, "echo ran " + name + " >> \"" + root + "/order.txt\"");
        }
    }

    private void script(String name, String body) throws IOException {
        Path file = paths.script(name + ".sh");
        Files.writeString(file, "#!/bin/bash\n" + body + "\n");
        // A fresh git checkout has no executable bit on the scripts, and that must not matter.
        assertTrue(file.toFile().setExecutable(false));
    }

    private PipelineRun run(boolean stopEarly) throws Exception {
        InputFiles input = new InputFiles(root.resolve("in"), InputFiles.Kind.FASTQ, List.of(new InputFiles.Sample("A", Path.of("A_1.fastq.gz"), Path.of("A_2.fastq.gz"))), List.of());
        Set<AnalysisStep> steps = EnumSet.complementOf(EnumSet.of(AnalysisStep.QUALITY));
        CountDownLatch ended = new CountDownLatch(1);
        PipelineRun run = new PipelineRun(RunPlan.chosen("demo", input, steps, Set.of(), Map.of()), paths, new PipelineRun.Listener() {
            @Override
            public void changed(PipelineRun changed) {
                if (changed.outcome() != PipelineRun.Outcome.RUNNING) {
                    ended.countDown();
                }
            }

            @Override
            public void output(String line) {
            }
        });
        run.start();
        if (stopEarly) {
            Thread.sleep(400);
            run.stop();
        }
        assertTrue(ended.await(15, TimeUnit.SECONDS), "run did not end");
        return run;
    }

    @Test
    void runsStepsInOrderAndRebuildsThePages() throws Exception {
        PipelineRun run = run(false);

        assertEquals(PipelineRun.Outcome.FINISHED, run.outcome());
        assertEquals(List.of("select_dir", "align_rCRS", "sort_rCRS", "mitPipeline_rCRS", "annotate_rCRS", "alignQuality_rCRS", "haplogroupClassifier_rCRS", "phylogenetic_rCRS", "webIndex_rCRS"),
                Files.readAllLines(root.resolve("order.txt")).stream().map(l -> l.substring(4)).toList());
    }

    @Test
    void failureSkipsOnlyTheStepsThatNeedIt() throws Exception {
        script("mitPipeline_rCRS", "echo out of memory; exit 3");

        PipelineRun run = run(false);

        assertEquals(PipelineRun.Outcome.FAILED, run.outcome());
        assertEquals("Variant calling failed.", run.problem());
        assertEquals(PipelineRun.State.SKIPPED, run.states().get(AnalysisStep.HAPLOGROUPS));
        assertEquals("Needs variant calling", run.note(AnalysisStep.HAPLOGROUPS));
        assertEquals(PipelineRun.State.DONE, run.states().get(AnalysisStep.ALIGNMENT_QUALITY));
        assertTrue(Files.readString(run.log()).contains("out of memory"));
    }

    @Test
    void stoppingEndsTheRunningTool() throws Exception {
        script("align_rCRS", "sleep 60");

        PipelineRun run = run(true);

        assertEquals(PipelineRun.Outcome.STOPPED, run.outcome());
        assertEquals(PipelineRun.State.SKIPPED, run.states().get(AnalysisStep.TREE));
    }

    @Test
    void missingScriptIsAFailureNotAHang() throws Exception {
        Files.delete(paths.script("sort_rCRS.sh"));

        assertEquals("Sorting and read groups failed.", run(false).problem());
    }
}
