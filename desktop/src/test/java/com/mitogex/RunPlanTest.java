package com.mitogex;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RunPlanTest {
    private static final RuntimePaths PATHS = RuntimePaths.fromWorkingDirectory(Path.of("/app"));
    private static final Path IN = Path.of("/data/in");
    private static final InputFiles FASTQ = new InputFiles(IN, InputFiles.Kind.FASTQ,
            List.of(new InputFiles.Sample("A", IN.resolve("A_1.fastq.gz"), IN.resolve("A_2.fastq.gz"))), List.of());
    private static final InputFiles BAM = new InputFiles(IN, InputFiles.Kind.BAM, List.of(new InputFiles.Sample("A", IN.resolve("A.bam"), null)), List.of());

    private static List<String> arguments(RunPlan plan, AnalysisStep step) {
        return plan.commands(PATHS).stream().filter(c -> c.step() == step).findFirst().orElseThrow().arguments();
    }

    private static RunPlan chosen(Set<AnalysisStep> steps, Map<Setting, Integer> settings) {
        return RunPlan.chosen("demo", FASTQ, steps, Set.of(RunPlan.QcTool.FASTP), settings);
    }

    @Test
    void recommendedRunKeepsThePipelineArguments() {
        assertEquals(List.of("/bin/bash", "/app/Software/scripts/pipeline_rCRS.sh", "/app", "6", "demo", "fastqc", "/data/in"),
                RunPlan.recommended("demo", FASTQ, RunPlan.QcTool.FASTQC, 6).commands(PATHS).get(0).arguments());
        assertEquals("/app/Software/scripts/BAM_pipeline_rCRS.sh",
                RunPlan.recommended("demo", BAM, RunPlan.QcTool.FASTP, 6).commands(PATHS).get(0).arguments().get(1));
    }

    @Test
    void enteredValuesReachTheTools() {
        RunPlan plan = chosen(EnumSet.allOf(AnalysisStep.class), Map.of(Setting.FASTP_QUALITY, 25, Setting.FASTP_UNQUALIFIED, 30, Setting.FASTP_LENGTH, 50,
                Setting.FASTP_THREADS, 7, Setting.BWA_THREADS, 12, Setting.BWA_SCORE, 40, Setting.MEMORY, 16, Setting.QUALIMAP_THREADS, 3));

        assertEquals(List.of("fastp", "-q", "25", "-u", "30", "-w", "7", "-l", "50"), arguments(plan, AnalysisStep.QUALITY).subList(0, 9));
        assertEquals(List.of("/bin/bash", "/app/Software/scripts/align_rCRS.sh", "/app", "12", "/data/in", "40"), arguments(plan, AnalysisStep.ALIGNMENT));
        assertEquals(List.of("/bin/bash", "/app/Software/scripts/sort_rCRS.sh", "/app", "12", "-Xmx16g", "demo", "/app/Results/BAM_rCRS"), arguments(plan, AnalysisStep.SORTING));
        assertEquals("3", arguments(plan, AnalysisStep.ALIGNMENT_QUALITY).get(3));
        assertEquals(List.of("demo", "demo"), arguments(plan, AnalysisStep.TREE).subList(4, 6));
    }

    @Test
    void untouchedValuesUseTheDocumentedDefaults() {
        RunPlan plan = chosen(EnumSet.allOf(AnalysisStep.class), Map.of());

        assertEquals(List.of("fastp", "-q", "15", "-u", "40", "-w", "4", "-l", "15"), arguments(plan, AnalysisStep.QUALITY).subList(0, 9));
        assertEquals("-Xmx8g", arguments(plan, AnalysisStep.SORTING).get(4));
    }

    @Test
    void alignmentQualityReadsTheFilesThatExist() {
        assertEquals("Main_analysis_pipeline_output/Align", arguments(chosen(EnumSet.allOf(AnalysisStep.class), Map.of()), AnalysisStep.ALIGNMENT_QUALITY).get(4));
        assertEquals("Sort_rCRS", arguments(chosen(EnumSet.of(AnalysisStep.ALIGNMENT, AnalysisStep.SORTING, AnalysisStep.ALIGNMENT_QUALITY), Map.of()), AnalysisStep.ALIGNMENT_QUALITY).get(4));
        List<AnalysisStep> order = chosen(EnumSet.allOf(AnalysisStep.class), Map.of()).commands(PATHS).stream().map(RunPlan.Command::step).toList();
        assertTrue(order.indexOf(AnalysisStep.VARIANT_CALLING) < order.indexOf(AnalysisStep.ALIGNMENT_QUALITY));
    }

    private static InputFiles named(String directory, String sample) {
        Path in = Path.of(directory);
        return new InputFiles(in, InputFiles.Kind.FASTQ, List.of(new InputFiles.Sample(sample, in.resolve(sample + "_1.fastq.gz"), in.resolve(sample + "_2.fastq.gz"))), List.of());
    }

    @Test
    void blocksNamesTheScriptsMisread() {
        Set<AnalysisStep> all = EnumSet.allOf(AnalysisStep.class);
        Set<RunPlan.QcTool> fastp = Set.of(RunPlan.QcTool.FASTP);
        assertTrue(RunPlan.problems("demo", named("/data/in", "patient_10"), true, all, fastp).get(0).contains("Rename the files of patient_10"));
        assertTrue(RunPlan.problems("demo", named("/data/run_1", "A"), true, all, fastp).get(0).contains("Rename the folder"));
        assertEquals(List.of(), RunPlan.problems("demo", named("/data/in", "patient_02"), true, all, fastp));
        assertTrue(RunPlan.problems("demo", named("/data/in", "patient_02"), false, all, fastp).get(0).contains("cut at its first underscore"));
    }

    @Test
    void earlierTrimmedReadsNeverReplaceTheChosenFolderSilently(@TempDir Path results) throws Exception {
        Files.createDirectories(results.resolve("Fastp/Old"));
        Set<AnalysisStep> all = EnumSet.allOf(AnalysisStep.class);
        assertEquals("", RunPlan.staleReads(FASTQ, false, all, Set.of(RunPlan.QcTool.FASTQC), results), "a report without reads is harmless");

        Files.createFile(results.resolve("Fastp/Old/Old_1.fastq.gz"));

        assertTrue(RunPlan.staleReads(FASTQ, false, all, Set.of(RunPlan.QcTool.FASTQC), results).contains("earlier run"));
        assertEquals("", RunPlan.staleReads(FASTQ, false, all, Set.of(RunPlan.QcTool.FASTP), results));
        assertEquals(List.of("Old"), RunPlan.processedAgain(FASTQ, true, false, results));
        assertEquals(List.of(), RunPlan.processedAgain(FASTQ, false, false, results));
    }

    @Test
    void namesProblemsThatWouldBreakTheScripts() {
        Set<AnalysisStep> all = EnumSet.allOf(AnalysisStep.class);
        Set<RunPlan.QcTool> fastp = Set.of(RunPlan.QcTool.FASTP);
        assertEquals(List.of(), RunPlan.problems("demo-1", FASTQ, true, all, fastp));
        assertTrue(RunPlan.problems("my project", FASTQ, true, all, fastp).get(0).contains("project name"));
        InputFiles spaced = new InputFiles(Path.of("/data/my reads"), InputFiles.Kind.FASTQ, FASTQ.samples(), List.of());
        assertTrue(RunPlan.problems("demo", spaced, true, all, fastp).get(0).contains("no spaces"));
        assertTrue(RunPlan.problems("demo", FASTQ, false, all, Set.of()).get(0).contains("fastp, FastQC or both"));
    }
}
