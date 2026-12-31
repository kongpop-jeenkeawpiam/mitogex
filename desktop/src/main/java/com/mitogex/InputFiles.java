package com.mitogex;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;

/** What a folder of sequencing files holds, sample by sample, before anything runs. */
public record InputFiles(Path directory, Kind kind, List<Sample> samples, List<String> unrecognised) {
    private static final Pattern READS = Pattern.compile("(.+)_([12])\\.(?:fastq|fq)(?:\\.gz)?");
    private static final Pattern READ_LIKE = Pattern.compile(".+\\.(?:fastq|fq)(?:\\.gz)?");

    public enum Kind {
        FASTQ, BAM, NONE
    }

    /** For BAM input, read1 is the BAM file and read2 is null. */
    public record Sample(String name, Path read1, Path read2) {
    }

    public static InputFiles scan(Path directory) throws IOException {
        Map<String, Path[]> pairs = new TreeMap<>();
        List<Sample> bams = new ArrayList<>();
        List<String> unrecognised = new ArrayList<>();
        try (Stream<Path> files = Files.list(directory)) {
            for (Path file : files.filter(Files::isRegularFile).sorted().toList()) {
                String name = file.getFileName().toString();
                Matcher reads = READS.matcher(name);
                if (reads.matches()) {
                    pairs.computeIfAbsent(reads.group(1), key -> new Path[2])[reads.group(2).equals("1") ? 0 : 1] = file;
                } else if (name.endsWith(".bam")) {
                    bams.add(new Sample(name.substring(0, name.length() - 4), file, null));
                } else if (READ_LIKE.matcher(name).matches()) {
                    unrecognised.add(name);
                }
            }
        }
        // The pipeline treats any folder that contains a BAM file as BAM input.
        if (!bams.isEmpty()) {
            return new InputFiles(directory, Kind.BAM, List.copyOf(bams), List.of());
        }
        List<Sample> samples = pairs.entrySet().stream()
                .map(e -> new Sample(e.getKey(), e.getValue()[0], e.getValue()[1]))
                .toList();
        return new InputFiles(directory, samples.isEmpty() ? Kind.NONE : Kind.FASTQ, samples, List.copyOf(unrecognised));
    }

    public List<Sample> complete() {
        return kind == Kind.BAM ? samples : samples.stream().filter(s -> s.read1() != null && s.read2() != null).toList();
    }

    public List<Sample> missingPair() {
        return kind == Kind.BAM ? List.of() : samples.stream().filter(s -> s.read1() == null || s.read2() == null).toList();
    }
}
