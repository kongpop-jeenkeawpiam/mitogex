package com.mitogex;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Stream;

/** Which samples and reports exist under Results, and what to say about the ones that do not. */
public final class ReportCatalog {
    private static final Set<String> NOT_SAMPLES = Set.of("multiqc_data", "trees", "temp", "summary");

    /** @param missing what the reader can do when the file is not there */
    public record Report(String title, Path file, String missing) {
        public boolean exists() {
            return Files.isRegularFile(file);
        }
    }

    private final Path results;

    public ReportCatalog(Path results) {
        this.results = results;
    }

    public List<String> samples() {
        Set<String> names = new TreeSet<>();
        for (String directory : List.of(ReportPaths.FASTQC_DIR, ReportPaths.FASTP_DIR, ReportPaths.ALIGNMENT_QUALITY_DIR)) {
            for (Path path : list(results.resolve(directory))) {
                String name = path.getFileName().toString();
                if (Files.isDirectory(path) && !NOT_SAMPLES.contains(name.toLowerCase())) {
                    names.add(name);
                }
            }
        }
        for (Path path : list(results.resolve(ReportPaths.WEB_DIR))) {
            String name = path.getFileName().toString();
            if (name.startsWith("variants_") && name.endsWith(".html")) {
                names.add(name.substring("variants_".length(), name.length() - ".html".length()));
            }
        }
        return List.copyOf(names);
    }

    public List<Report> forAllSamples() {
        return List.of(
                new Report("Samples", results.resolve(ReportPaths.WEB_DIR).resolve("index.html"),
                        "The sample list is written at the end of a run. If this run finished, choose File > Rebuild report pages."),
                new Report("Read quality", results.resolve(ReportPaths.MULTIQC_DIR).resolve(ReportPaths.MULTIQC_REPORT),
                        "MultiQC writes this report after quality control with recommended settings, or after FastQC."),
                new Report("Alignment quality", results.resolve(ReportPaths.MULTI_SAMPLE_QC_DIR).resolve(ReportPaths.MULTI_SAMPLE_QC_REPORT),
                        "Qualimap compares samples when at least two have been aligned."),
                new Report("Haplogroups", results.resolve(ReportPaths.WEB_DIR).resolve(ReportPaths.HAPLOGROUP_REPORT),
                        "Run the haplogroup step to see how your samples are distributed."),
                new Report("Tree", results.resolve(ReportPaths.PHYLOGENETIC_DIR).resolve(ReportPaths.TREE_REPORT),
                        "A tree needs at least three samples with haplogroup results."));
    }

    public List<Report> forSample(String sample) {
        List<Report> reports = new ArrayList<>();
        reports.add(new Report("Variants", results.resolve(ReportPaths.WEB_DIR).resolve(ReportPaths.variantsReport(sample)),
                "Run variant calling and variant annotation for this sample to list its variants."));
        List<Report> quality = List.of(
                new Report("Read quality", results.resolve(ReportPaths.FASTP_DIR).resolve(sample).resolve(ReportPaths.fastpReport(sample)), ""),
                new Report("Read 1 quality", fastqc(sample, 1), ""),
                new Report("Read 2 quality", fastqc(sample, 2), ""));
        List<Report> made = quality.stream().filter(Report::exists).toList();
        reports.addAll(made.isEmpty()
                ? List.of(new Report("Read quality", quality.get(0).file(), "Run quality control with fastp or FastQC. BAM files skip this step."))
                : made);
        reports.add(new Report("Alignment quality", results.resolve(ReportPaths.ALIGNMENT_QUALITY_DIR).resolve(sample).resolve(ReportPaths.QUALIMAP_REPORT),
                "Run the alignment quality step to see coverage and mapping quality."));
        return List.copyOf(reports);
    }

    /** The page to open outside the app: the variants of a sample have a version there with links to its other reports. */
    public static Path standalone(Path page) {
        String name = page.getFileName().toString();
        Path full = page.resolveSibling(name.replaceFirst("^variants_", "sample_"));
        return Files.isRegularFile(full) ? full : page;
    }

    /** FastQC names its report after the read file, which may end in _1, _R1 or _R1_001. */
    private Path fastqc(String sample, int read) {
        Path directory = results.resolve(ReportPaths.FASTQC_DIR).resolve(sample);
        return Stream.of("_" + read, "_R" + read, "_R" + read + "_001").map(end -> directory.resolve(sample + end + "_fastqc.html"))
                .filter(Files::isRegularFile).findFirst().orElse(directory.resolve(read == 1 ? ReportPaths.fastqcRead1(sample) : ReportPaths.fastqcRead2(sample)));
    }

    private static List<Path> list(Path directory) {
        if (!Files.isDirectory(directory)) {
            return List.of();
        }
        try (Stream<Path> files = Files.list(directory)) {
            return files.toList();
        } catch (IOException e) {
            return List.of();
        }
    }
}
