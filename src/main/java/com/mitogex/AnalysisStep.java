package com.mitogex;

import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.EnumSet;
import java.util.Set;

/** The stops of an analysis, in the order they run. */
public enum AnalysisStep {
    QUALITY("Quality control", "fastp, FastQC", "Checks the reads. fastp also trims them.", null, null),
    ALIGNMENT("Alignment", "BWA", "Maps reads to GRCh38.", null, "BAM_rCRS/*.bam"),
    SORTING("Sorting and read groups", "Picard", "Sorts each BAM file and labels it with the project name.", ALIGNMENT, "Sort_rCRS/*.sort.bam"),
    VARIANT_CALLING("Variant calling", "GATK Mutect2", "Calls variants in mitochondrial mode. Includes the HaploCheck contamination check.", SORTING, "Main_analysis_pipeline_output/VCF/*.sort.final.split.vcf"),
    ANNOTATION("Variant annotation", "ANNOVAR with MitImpact", "Adds genes, predictors and MITOMAP records.", VARIANT_CALLING, null),
    ALIGNMENT_QUALITY("Alignment quality", "Qualimap 2", "Reports coverage and mapping quality.", SORTING, null),
    HAPLOGROUPS("Haplogroups", "Haplogrep 3", "Assigns a haplogroup to each sample.", VARIANT_CALLING, "Haplogroup/*.fasta"),
    TREE("Phylogenetic tree", "IQ-TREE 2", "Needs at least three samples.", HAPLOGROUPS, null);

    private final String title;
    private final String tool;
    private final String description;
    private final AnalysisStep requires;
    private final String output;

    AnalysisStep(String title, String tool, String description, AnalysisStep requires, String output) {
        this.title = title;
        this.tool = tool;
        this.description = description;
        this.requires = requires;
        this.output = output;
    }

    public String title() {
        return title;
    }

    public String tool() {
        return tool;
    }

    public String description() {
        return description;
    }

    /** The step whose output this one reads, or null when it starts from the input files. */
    public AnalysisStep requires(InputFiles.Kind kind) {
        return this == SORTING && kind == InputFiles.Kind.BAM ? null : requires;
    }

    /** Steps that can run on this kind of input. BAM files are already aligned. */
    public static Set<AnalysisStep> availableFor(InputFiles.Kind kind) {
        return kind == InputFiles.Kind.BAM ? EnumSet.range(SORTING, TREE) : EnumSet.allOf(AnalysisStep.class);
    }

    /**
     * Steps that can be chosen one by one. For BAM input the variant calling script takes its
     * sample list from an alignment this run did not make, so only the all-in-one pipeline works.
     */
    public static Set<AnalysisStep> choosableFor(InputFiles.Kind kind) {
        return kind == InputFiles.Kind.BAM ? EnumSet.of(SORTING, ALIGNMENT_QUALITY) : EnumSet.allOf(AnalysisStep.class);
    }

    /** Steps with usable output from an earlier run, so a later step can start from there. */
    public static Set<AnalysisStep> alreadyDone(Path resultsDir) {
        Set<AnalysisStep> done = EnumSet.noneOf(AnalysisStep.class);
        for (AnalysisStep step : values()) {
            if (step.output != null && hasMatch(resultsDir, step.output)) {
                done.add(step);
            }
        }
        return done;
    }

    private static boolean hasMatch(Path resultsDir, String pattern) {
        int slash = pattern.lastIndexOf('/');
        Path directory = resultsDir.resolve(pattern.substring(0, slash));
        if (!Files.isDirectory(directory)) {
            return false;
        }
        try (DirectoryStream<Path> matches = Files.newDirectoryStream(directory, pattern.substring(slash + 1))) {
            return matches.iterator().hasNext();
        } catch (IOException e) {
            return false;
        }
    }

    /** Turns a step on together with everything it still needs. */
    public static Set<AnalysisStep> select(Set<AnalysisStep> selected, AnalysisStep step, InputFiles.Kind kind, Set<AnalysisStep> done) {
        Set<AnalysisStep> result = copy(selected);
        for (AnalysisStep s = step; s != null && result.add(s); s = s.requires(kind)) {
            AnalysisStep needed = s.requires(kind);
            if (needed != null && done.contains(needed)) {
                break;
            }
        }
        return result;
    }

    /** Turns a step off together with the steps that can no longer run without it. */
    public static Set<AnalysisStep> deselect(Set<AnalysisStep> selected, AnalysisStep step, InputFiles.Kind kind, Set<AnalysisStep> done) {
        Set<AnalysisStep> result = copy(selected);
        result.remove(step);
        for (AnalysisStep s : values()) {
            AnalysisStep needed = s.requires(kind);
            if (needed != null && !result.contains(needed) && !done.contains(needed)) {
                result.remove(s);
            }
        }
        return result;
    }

    private static Set<AnalysisStep> copy(Set<AnalysisStep> steps) {
        Set<AnalysisStep> result = EnumSet.noneOf(AnalysisStep.class);
        result.addAll(steps);
        return result;
    }
}
