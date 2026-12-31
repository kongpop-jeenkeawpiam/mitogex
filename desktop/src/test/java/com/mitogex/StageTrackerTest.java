package com.mitogex;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.EnumSet;
import org.junit.jupiter.api.Test;

class StageTrackerTest {
    @Test
    void followsThePipelineAndItsSampleLoop() {
        StageTracker tracker = new StageTracker(EnumSet.allOf(AnalysisStep.class));
        assertEquals(AnalysisStep.QUALITY, tracker.current());

        assertTrue(tracker.accept("[M::bwa_idx_load_from_disk] read 0 ALT contigs"));
        assertTrue(tracker.accept("INFO 2026-01-01 10:00:00 AddOrReplaceReadGroups"));
        assertTrue(tracker.accept("[M::process] read 100000 sequences"));
        assertEquals(AnalysisStep.ALIGNMENT, tracker.current());
        assertEquals(2, tracker.sample(), "alignment and sorting take turns, sample by sample");
        assertTrue(tracker.accept("All JSON files generated."));
        assertEquals(0, tracker.sample());
        assertFalse(tracker.accept("[M::mem_process_seqs] Processed 1000 reads"), "Cromwell realigns inside variant calling");
        assertTrue(tracker.accept("Processing /app/Results/Main_analysis_pipeline_output/VCF/A.sort.final.split.vcf"));
        assertTrue(tracker.accept("Directory /app/Results/AlignmentQuality/ exists."));
        assertTrue(tracker.accept("Haplogroup processing A"));
        assertTrue(tracker.accept("Directory /app/Results/Phylogenetic/ does not exists, Creating Directory..."));
        assertEquals(AnalysisStep.TREE, tracker.current());
    }

    @Test
    void noticesThatTheTreeWasLeftOut() {
        StageTracker tracker = new StageTracker(AnalysisStep.availableFor(InputFiles.Kind.BAM));
        assertEquals(AnalysisStep.SORTING, tracker.current());
        tracker.accept("Error: At least 3 FASTA files are required for phylogenetic analysis, but only 1 were found.");
        assertTrue(tracker.treeSkipped());
    }
}
