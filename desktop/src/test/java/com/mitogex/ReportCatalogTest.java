package com.mitogex;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportCatalogTest {
    @TempDir
    Path results;

    private void file(String path) throws IOException {
        Path file = results.resolve(path);
        Files.createDirectories(file.getParent());
        Files.createFile(file);
    }

    @Test
    void findsSamplesFromAnyStepInOrder() throws IOException {
        file("Fastp/B/B.html");
        file("AlignmentQuality/C/qualimapReport.html");
        file("Web/variants_A.html");
        file("FastQC/multiqc_data/x.txt");

        assertEquals(List.of("A", "B", "C"), new ReportCatalog(results).samples());
    }

    @Test
    void findsFastqcReportsOfIlluminaNames() throws IOException {
        file("FastQC/A/A_R1_001_fastqc.html");
        file("FastQC/A/A_R2_001_fastqc.html");

        assertEquals(List.of("Variants", "Read 1 quality", "Read 2 quality", "Alignment quality"),
                new ReportCatalog(results).forSample("A").stream().map(ReportCatalog.Report::title).toList());
    }

    @Test
    void missingReportsStayListedWithAReason() throws IOException {
        file("FastQC/A/A_1_fastqc.html");

        List<ReportCatalog.Report> reports = new ReportCatalog(results).forSample("A");

        assertEquals(List.of("Variants", "Read 1 quality", "Alignment quality"), reports.stream().map(ReportCatalog.Report::title).toList());
        assertFalse(reports.get(0).exists());
        assertFalse(reports.get(0).missing().isBlank());
        assertTrue(reports.get(1).exists());
        assertTrue(new ReportCatalog(results).forAllSamples().stream().noneMatch(r -> r.missing().isBlank()));
    }
}
