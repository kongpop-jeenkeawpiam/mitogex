package com.mitogex;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Runs the pipeline scripts with stub tools and checks which files and sample names the tools are given. */
class PipelineScriptsTest {
    private static final Path SCRIPTS = Path.of("scripts").toAbsolutePath();
    private static final Path STUB = Path.of("src/test/resources/pipeline/stub-tool.sh").toAbsolutePath();
    private static final List<String> TOOLS = List.of("bwa", "samtools", "java", "fastp", "fastqc", "multiqc", "qualimap", "perl",
            "python", "jq", "iqtree2", "conda");
    @TempDir
    Path temp;
    private Path root;
    /** Its path holds _1 on purpose: that must not be mistaken for a read number. */
    private Path input;
    private String output;

    @BeforeEach
    void installStubs() throws IOException {
        root = Files.createDirectories(temp.resolve("mitogex"));
        input = Files.createDirectories(temp.resolve("batch_1/reads"));
        Path bin = Files.createDirectories(temp.resolve("bin"));
        for (String tool : TOOLS) {
            link(bin.resolve(tool));
        }
        link(Files.createDirectories(root.resolve("Software/haplogrep3")).resolve("haplogrep3"));
        Path web = Files.createDirectories(root.resolve("Software/scripts/Web"));
        for (String page : List.of("web_index.sh", "web_sample.sh", "web_variants.sh", "web_haplogroup.sh", "web_tree.sh")) {
            Files.writeString(web.resolve(page), "echo page\n");
        }
        Files.createDirectories(root.resolve("Results/Web"));
    }

    /** A wrapper instead of a link, so the test does not depend on file permissions in the checkout. */
    private static void link(Path tool) throws IOException {
        Files.writeString(tool, "#!/bin/bash\nsource \"$STUB\"\n");
        assertTrue(tool.toFile().setExecutable(true));
    }

    private int script(String name, String... arguments) throws Exception {
        List<String> command = new ArrayList<>(List.of("bash", SCRIPTS.resolve(name).toString(), root.toString()));
        command.addAll(List.of(arguments));
        ProcessBuilder builder = new ProcessBuilder(command).directory(root.toFile()).redirectErrorStream(true);
        builder.environment().merge("PATH", temp.resolve("bin").toString(), (path, bin) -> bin + ":" + path);
        builder.environment().put("CALLS", temp.resolve("calls").toString());
        builder.environment().put("STUB", STUB.toString());
        Process process = builder.start();
        process.getOutputStream().close();
        output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        return process.waitFor();
    }

    private void run(String name, String... arguments) throws Exception {
        assertEquals(0, script(name, arguments), () -> name + " failed:\n" + output);
    }

    private void choose(Path folder) throws Exception {
        run("select_dir.sh", "4", folder.toString());
    }

    /** First group of every match in the recorded calls, in order. */
    private List<String> calls(String pattern) throws IOException {
        List<String> found = new ArrayList<>();
        Matcher matcher = Pattern.compile(pattern, Pattern.MULTILINE).matcher(Files.readString(temp.resolve("calls")));
        while (matcher.find()) {
            found.add(matcher.group(1));
        }
        return found;
    }

    private List<String> alignedReads() throws IOException {
        return calls("^bwa mem .*assembly38.fasta (.*)$");
    }

    private List<String> readGroups() throws IOException {
        return calls("^java .* RGSM=(\\S+)");
    }

    private List<String> calledVariants() throws IOException {
        return calls("^java .* -m \\S*/(\\S+)_output.json$");
    }

    private static String pair(Path folder, String sample) {
        return folder.resolve(sample + "_1.fastq.gz") + " " + folder.resolve(sample + "_2.fastq.gz");
    }

    private Path trimmed(String sample) {
        return root.resolve("Results/Fastp").resolve(sample);
    }

    private static void reads(Path folder, String... samples) throws IOException {
        Files.createDirectories(folder);
        for (String sample : samples) {
            Files.writeString(folder.resolve(sample + "_1.fastq.gz"), "");
            Files.writeString(folder.resolve(sample + "_2.fastq.gz"), "");
        }
    }

    private void result(String path) throws IOException {
        Path file = root.resolve("Results").resolve(path);
        Files.createDirectories(file.getParent());
        Files.writeString(file, ">old\n");
    }

    /** Output of every step for a sample of an earlier project. */
    private void earlierRun(String sample) throws IOException {
        reads(trimmed(sample), sample);
        result("FastQC/" + sample + "/" + sample + "_1_fastqc.zip");
        result("BAM_rCRS/" + sample + ".bam");
        result("Sort_rCRS/" + sample + ".sort.bam");
        result("Main_analysis_pipeline_output/Align/" + sample + ".sort.realigned.bam");
        result("Main_analysis_pipeline_output/VCF/" + sample + ".sort.final.split.vcf");
        result("Haplogroup/" + sample + ".fasta");
    }

    private void assertEarlierRunUntouched(String sample) throws IOException {
        for (String tool : List.of("bwa", "java", "fastp", "fastqc", "multiqc", "qualimap", "perl", "haplogrep3")) {
            assertEquals(List.of(), calls("^(" + tool + " .*\\b" + sample + "\\b.*)$"));
        }
    }

    private List<String> treeSamples(String project) throws IOException {
        return Files.readAllLines(root.resolve("Results/Phylogenetic/" + project + ".fasta")).stream().map(l -> l.substring(1)).toList();
    }

    @Test
    void scriptsHaveUnixLineEndings() throws IOException {
        try (Stream<Path> files = Files.walk(SCRIPTS)) {
            for (Path file : files.filter(f -> f.toString().matches(".*\\.(sh|py|wdl)")).toList()) {
                assertFalse(Files.readString(file).contains("\r"), file.toString());
            }
        }
    }

    @Test
    void chosenStepsAnalyseOnlyTheChosenFolder() throws Exception {
        List<String> samples = List.of("index_case", "patient_01", "patient_02", "patient_10");
        reads(input, "index_case", "patient_01", "patient_02", "patient_10");
        earlierRun("former");

        choose(input);
        run("align_rCRS.sh", "4", input.toString(), "30");
        run("sort_rCRS.sh", "4", "-Xmx8g", "demo", root + "/Results/BAM_rCRS");
        run("mitPipeline_rCRS.sh", "4");
        run("annotate_rCRS.sh", "4");
        run("alignQuality_rCRS.sh", "4", "Main_analysis_pipeline_output/Align");
        run("haplogroupClassifier_rCRS.sh", "4");
        run("phylogenetic_rCRS.sh", "4", "demo");

        assertEquals(samples.stream().map(s -> pair(input, s)).toList(), alignedReads());
        assertEquals(samples, readGroups());
        assertEquals(samples, calledVariants());
        assertEquals(samples, calls("^perl \\S*convert2annovar.pl .*/(\\S+).sort.final.split.vcf$"));
        assertEquals(samples, calls("^qualimap bamqc -bam \\S*/(\\S+).sort.realigned.bam .*$"));
        assertEquals(samples, calls("^haplogrep3 .*/(\\S+).txt .*$"));
        assertEquals(samples, treeSamples("demo"));
        assertEarlierRunUntouched("former");
    }

    @Test
    void qualityOfSortedFilesCoversOnlyTheChosenFolder() throws Exception {
        reads(input, "patient_01");
        earlierRun("former");
        result("Sort_rCRS/patient_01.sort.bam");

        choose(input);
        run("alignQuality_rCRS.sh", "4", "Sort_rCRS");

        assertEquals(List.of(root + "/Results/AlignmentQuality/patient_01.sort"), calls("^qualimap bamqc .* -outdir (\\S+) .*$"));
    }

    @Test
    void trimmedReadsAreUsedOnlyWhenTheyComeFromTheChosenFiles() throws Exception {
        reads(input, "patient_01", "patient_02");
        choose(input);
        run("qualityControl_Fastp_rCRS.sh", "4");
        assertEquals(List.of(pair(input, "patient_01").replace(" ", " -I "), pair(input, "patient_02").replace(" ", " -I ")),
                calls("^fastp -i (.*) -o .*$"));
        Files.delete(trimmed("patient_02").resolve("patient_02_2.fastq.gz"));

        run("align_rCRS.sh", "4", input.toString(), "30");
        assertEquals(List.of(pair(trimmed("patient_01"), "patient_01"), pair(input, "patient_02")), alignedReads());

        // Another folder with a sample of the same name must not get the trimmed reads of this one.
        Path other = temp.resolve("other");
        reads(other, "patient_01");
        choose(other);
        run("align_rCRS.sh", "4", other.toString(), "30");
        assertEquals(pair(other, "patient_01"), alignedReads().get(2));
    }

    @Test
    void recommendedPipelineTrimsAndAnalysesOnlyTheChosenFolder() throws Exception {
        List<String> samples = List.of("patient_01", "patient_10", "patient_1_x");
        reads(input, "patient_01", "patient_10", "patient_1_x");
        earlierRun("former");

        choose(input);
        run("pipeline_rCRS.sh", "4", "demo", "fastp", input.toString());

        assertEquals(samples.stream().map(s -> pair(input, s).replace(" ", " -I ")).toList(), calls("^fastp -i (.*) -o .*$"));
        assertEquals(samples.stream().map(s -> pair(trimmed(s), s)).toList(), alignedReads());
        assertEquals(samples, readGroups());
        assertEquals(samples.stream().sorted().toList(), calledVariants().stream().sorted().toList());
        assertEquals(samples, calls("^haplogrep3 .*/(\\S+).txt .*$"));
        assertEquals(samples, treeSamples("demo"));
        assertEarlierRunUntouched("former");
    }

    @Test
    void recommendedPipelineWithFastqcReadsTheChosenFiles() throws Exception {
        reads(input, "patient_01");
        Files.writeString(input.resolve("patient_02_1.fq"), "");
        Files.writeString(input.resolve("patient_02_2.fq"), "");
        // Trimmed earlier from these very files, but this run did not ask for trimming.
        choose(input);
        run("qualityControl_Fastp_rCRS.sh", "4");

        run("pipeline_rCRS.sh", "4", "demo", "fastqc", input.toString());

        assertEquals(List.of(pair(input, "patient_01"), input.resolve("patient_02_1.fq") + " " + input.resolve("patient_02_2.fq")), alignedReads());
        assertEquals(List.of("patient_01", "patient_01", "patient_02", "patient_02"), calls("^fastqc .*/FastQC/(\\S+)$"));
        // Two samples are too few for a tree, but the report pages must still be written.
        assertTrue(output.contains("At least 3 FASTA files are required"), output);
        assertTrue(Files.exists(root.resolve("Results/Web/index.html")));
        assertTrue(Files.exists(root.resolve("Results/Web/sample_patient_02.html")));
    }

    @Test
    void fastqcFilesEachSampleUnderItsFullName() throws Exception {
        reads(input, "patient_01", "patient.2");
        earlierRun("former");

        choose(input);
        run("qualityControl_FastQC_rCRS.sh", "4");

        assertEquals(List.of("patient_01", "patient_01", "patient.2", "patient.2"),
                calls("^fastqc .*/FastQC/(\\S+)$").stream().sorted(java.util.Comparator.comparing(s -> s.contains("."))).toList());
        String multiqc = calls("^multiqc (.*) -f -o .*$").get(0);
        assertEquals(java.util.Set.of(root + "/Results/FastQC/patient_01", root + "/Results/FastQC/patient.2"), java.util.Set.of(multiqc.split(" ")));
    }

    @Test
    void bamFilesCanGoThroughTheStepsOneByOne() throws Exception {
        bams(input, "patient_01", "patient_02", "patient_1");
        earlierRun("former");

        choose(input);
        run("sort_rCRS.sh", "4", "-Xmx8g", "demo", input.toString());
        run("mitPipeline_rCRS.sh", "4");
        run("annotate_rCRS.sh", "4");

        List<String> samples = List.of("patient_01", "patient_02", "patient_1");
        assertEquals(samples.stream().map(s -> input.resolve(s + ".bam").toString()).toList(), calls("^java .* I=(\\S+) .*$"));
        assertEquals(samples, readGroups());
        assertEquals(samples, calledVariants());
        assertEquals(samples, calls("^perl \\S*convert2annovar.pl .*/(\\S+).sort.final.split.vcf$"));
        assertEarlierRunUntouched("former");
    }

    @Test
    void recommendedBamPipelineAnalysesOnlyTheBamFiles() throws Exception {
        bams(input, "patient_01", "patient_02", "patient_03");
        reads(input, "extra");
        earlierRun("former");

        choose(input);
        run("BAM_pipeline_rCRS.sh", "4", "demo", "fastp", input.toString());

        List<String> samples = List.of("patient_01", "patient_02", "patient_03");
        assertEquals(samples.stream().map(s -> input.resolve(s + ".bam").toString()).toList(), calls("^java .* I=(\\S+) .*$"));
        assertEquals(samples, readGroups());
        assertEquals(samples, calledVariants());
        assertEquals(samples, treeSamples("demo"));
        assertEarlierRunUntouched("former");
    }

    @Test
    void incompletePairsAreSkippedEvenWithOlderResults() throws Exception {
        reads(input, "patient_01", "patient_02");
        Files.delete(input.resolve("patient_02_2.fastq.gz"));
        result("BAM_rCRS/patient_02.bam");

        choose(input);
        run("align_rCRS.sh", "4", input.toString(), "30");
        assertTrue(output.contains("patient_02"), output);
        run("sort_rCRS.sh", "4", "-Xmx8g", "demo", root + "/Results/BAM_rCRS");

        assertEquals(List.of("patient_01"), readGroups());
    }

    @Test
    void aStepWithNothingToReadFailsAndSaysWhy() throws Exception {
        reads(input, "patient_01");
        earlierRun("former");
        assertNotEquals(0, script("align_rCRS.sh", "4", input.toString(), "30"));
        assertTrue(output.contains("select_dir.sh"), output);

        choose(input);
        for (String step : List.of("sort_rCRS.sh", "mitPipeline_rCRS.sh", "annotate_rCRS.sh", "haplogroupClassifier_rCRS.sh")) {
            assertNotEquals(0, script(step, "4", "-Xmx8g", "demo", root + "/Results/BAM_rCRS"), step);
            assertTrue(output.contains("[ERROR]") && output.contains("patient_01"), step + ":\n" + output);
        }
    }

    private static void bams(Path folder, String... samples) throws IOException {
        for (String sample : samples) {
            Files.writeString(folder.resolve(sample + ".bam"), "");
        }
    }
}
