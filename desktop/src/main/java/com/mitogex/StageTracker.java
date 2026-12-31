package com.mitogex;

import java.util.Set;
import java.util.regex.Pattern;

/**
 * Works out which step the all-in-one pipeline script has reached from what it prints.
 * The script reports no progress of its own, so these are lines it always writes.
 */
final class StageTracker {
    private static final Pattern BWA = Pattern.compile("^\\[M::(bwa_idx|mem_|process|main_mem|main).*");
    private static final Pattern ANNOTATE = Pattern.compile("^Processing .*\\.sort\\.final\\.split\\.vcf$");

    private final Set<AnalysisStep> steps;
    private AnalysisStep current;
    private boolean treeSkipped;
    private int sample;

    StageTracker(Set<AnalysisStep> steps) {
        this.steps = steps;
        this.current = steps.stream().sorted().findFirst().orElseThrow();
    }

    AnalysisStep current() {
        return current;
    }

    boolean treeSkipped() {
        return treeSkipped;
    }

    /** Which sample alignment or sorting is working on, from 1, or 0 when the step covers every sample. */
    int sample() {
        return current == AnalysisStep.ALIGNMENT || current == AnalysisStep.SORTING ? sample : 0;
    }

    /** Returns true when the line moves the run to another step. */
    boolean accept(String line) {
        if (line.contains("At least 3 FASTA files are required")) {
            treeSkipped = true;
        }
        AnalysisStep next = stepOf(line);
        // Alignment and sorting take turns, sample by sample. Every other step only moves forward.
        boolean backToAlignment = next == AnalysisStep.ALIGNMENT && current == AnalysisStep.SORTING;
        if (next == null || !steps.contains(next) || (next.compareTo(current) <= 0 && !backToAlignment)) {
            return false;
        }
        current = next;
        if (next == AnalysisStep.ALIGNMENT) {
            sample++;
        }
        return true;
    }

    private static AnalysisStep stepOf(String line) {
        if (BWA.matcher(line).matches()) {
            return AnalysisStep.ALIGNMENT;
        }
        if (line.contains("AddOrReplaceReadGroups")) {
            return AnalysisStep.SORTING;
        }
        if (line.startsWith("All JSON files generated")) {
            return AnalysisStep.VARIANT_CALLING;
        }
        if (ANNOTATE.matcher(line).matches()) {
            return AnalysisStep.ANNOTATION;
        }
        if (line.startsWith("Directory ") && line.contains("/Results/AlignmentQuality/")) {
            return AnalysisStep.ALIGNMENT_QUALITY;
        }
        if (line.startsWith("Haplogroup processing ")) {
            return AnalysisStep.HAPLOGROUPS;
        }
        if (line.startsWith("Directory ") && line.contains("/Results/Phylogenetic/")) {
            return AnalysisStep.TREE;
        }
        return null;
    }
}
