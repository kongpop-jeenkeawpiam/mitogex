package com.mitogex;

import static com.mitogex.AnalysisStep.*;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.EnumSet;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class AnalysisStepTest {
    private static final InputFiles.Kind FASTQ = InputFiles.Kind.FASTQ;

    @Test
    void turningAStepOnBringsWhatItNeeds() {
        assertEquals(EnumSet.of(ALIGNMENT, SORTING, VARIANT_CALLING, HAPLOGROUPS), select(Set.of(), HAPLOGROUPS, FASTQ, Set.of()));
    }

    @Test
    void earlierOutputReplacesTheStepsBeforeIt() {
        assertEquals(EnumSet.of(HAPLOGROUPS), select(Set.of(), HAPLOGROUPS, FASTQ, Set.of(VARIANT_CALLING)));
    }

    @Test
    void turningAStepOffTakesItsDependentsAlong() {
        assertEquals(EnumSet.of(QUALITY, ALIGNMENT, SORTING, ALIGNMENT_QUALITY), deselect(EnumSet.allOf(AnalysisStep.class), VARIANT_CALLING, FASTQ, Set.of()));
        assertEquals(EnumSet.of(QUALITY), deselect(EnumSet.allOf(AnalysisStep.class), ALIGNMENT, FASTQ, Set.of()));
    }

    @Test
    void bamInputStartsAtSorting() {
        assertEquals(EnumSet.of(SORTING, VARIANT_CALLING), select(Set.of(), VARIANT_CALLING, InputFiles.Kind.BAM, Set.of()));
    }

    @Test
    void findsOutputOfEarlierRuns(@TempDir Path results) throws Exception {
        Files.createDirectories(results.resolve("Sort_rCRS"));
        Files.createFile(results.resolve("Sort_rCRS/A.sort.bam"));

        assertEquals(EnumSet.of(SORTING), alreadyDone(results));
    }
}
