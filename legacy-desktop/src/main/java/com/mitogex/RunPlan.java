package com.mitogex;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * One analysis, ready to run. Script names and argument order are a contract with
 * the files in Software/scripts, so they are written down here and nowhere else.
 */
public record RunPlan(String project, InputFiles input, boolean recommended, QcTool recommendedQc, int threads,
        Set<AnalysisStep> steps, Set<QcTool> qcTools, Map<Setting, Integer> settings) {

    public enum QcTool {
        FASTP("fastp"), FASTQC("fastqc");

        private final String argument;

        QcTool(String argument) {
            this.argument = argument;
        }
    }

    public record Command(AnalysisStep step, List<String> arguments, Path directory) {
    }

    public static RunPlan recommended(String project, InputFiles input, QcTool qc, int threads) {
        return new RunPlan(project, input, true, qc, threads, AnalysisStep.availableFor(input.kind()), Set.of(qc), Map.of());
    }

    public static RunPlan chosen(String project, InputFiles input, Set<AnalysisStep> steps, Set<QcTool> qcTools, Map<Setting, Integer> settings) {
        return new RunPlan(project, input, false, QcTool.FASTP, 0, Set.copyOf(steps), Set.copyOf(qcTools), Map.copyOf(settings));
    }

    public int value(Setting setting) {
        return settings.getOrDefault(setting, setting.defaultValue());
    }

    /** Problems that would make the run fail, in words for the person who can fix them. */
    public static List<String> problems(String project, InputFiles input, boolean recommended, Set<AnalysisStep> steps, Set<QcTool> qcTools) {
        List<String> problems = new ArrayList<>();
        if (input == null) {
            problems.add("Choose the folder that holds your sequencing files.");
        } else if (input.kind() == InputFiles.Kind.NONE) {
            problems.add("This folder has no paired FASTQ or BAM files. FASTQ names must end in _1.fastq.gz and _2.fastq.gz.");
        } else if (input.complete().isEmpty()) {
            problems.add("No sample has both read files. Add the missing _1 or _2 files.");
        } else if (input.directory().toString().contains(" ")) {
            problems.add("Move the files to a folder whose path has no spaces. The alignment scripts cannot read paths with spaces.");
        } else if (!recommended && input.kind() == InputFiles.Kind.FASTQ
                && input.complete().stream().anyMatch(s -> !s.read1().toString().endsWith("_1.fastq.gz"))) {
            problems.add("With chosen steps, read files must end in _1.fastq.gz and _2.fastq.gz.");
        }
        if (project.isEmpty()) {
            problems.add("Give the project a name.");
        } else if (!project.matches("[A-Za-z0-9._-]+")) {
            problems.add("Use only letters, numbers, dots, hyphens and underscores in the project name.");
        }
        if (!recommended && steps.isEmpty()) {
            problems.add("Choose at least one step.");
        } else if (!recommended && steps.contains(AnalysisStep.QUALITY) && qcTools.isEmpty()) {
            problems.add("Choose fastp, FastQC or both for quality control, or turn that step off.");
        }
        return problems;
    }

    /** Records the chosen files where the pipeline scripts look for them. Always runs first. */
    public Command selectInput(RuntimePaths paths) {
        String cores = String.valueOf(Runtime.getRuntime().availableProcessors());
        return new Command(null, List.of(script(paths, "select_dir.sh"), root(paths), cores, input.directory().toString()), paths.appRoot());
    }

    public List<Command> commands(RuntimePaths paths) {
        String root = root(paths);
        if (recommended) {
            String pipeline = input.kind() == InputFiles.Kind.BAM ? "BAM_pipeline_rCRS.sh" : "pipeline_rCRS.sh";
            return List.of(new Command(null, List.of(script(paths, pipeline), root, String.valueOf(threads), project,
                    recommendedQc.argument, input.directory().toString()), paths.appRoot()));
        }

        String bwaThreads = String.valueOf(value(Setting.BWA_THREADS));
        Map<AnalysisStep, List<Command>> byStep = new EnumMap<>(AnalysisStep.class);
        byStep.put(AnalysisStep.QUALITY, qualityCommands(paths));
        byStep.put(AnalysisStep.ALIGNMENT, script(paths, AnalysisStep.ALIGNMENT, "align_rCRS.sh", root, bwaThreads,
                input.directory().toString(), String.valueOf(value(Setting.BWA_SCORE))));
        byStep.put(AnalysisStep.SORTING, script(paths, AnalysisStep.SORTING, "sort_rCRS.sh", root, bwaThreads,
                "-Xmx" + value(Setting.MEMORY) + "g", project,
                input.kind() == InputFiles.Kind.BAM ? input.directory().toString() : root + "/Results/BAM_rCRS"));
        byStep.put(AnalysisStep.VARIANT_CALLING, script(paths, AnalysisStep.VARIANT_CALLING, "mitPipeline_rCRS.sh", root, bwaThreads));
        byStep.put(AnalysisStep.ANNOTATION, script(paths, AnalysisStep.ANNOTATION, "annotate_rCRS.sh", root, bwaThreads));
        // Variant calling writes the realigned BAM files, which are the better ones to measure.
        byStep.put(AnalysisStep.ALIGNMENT_QUALITY, script(paths, AnalysisStep.ALIGNMENT_QUALITY, "alignQuality_rCRS.sh", root,
                String.valueOf(value(Setting.QUALIMAP_THREADS)),
                steps.contains(AnalysisStep.VARIANT_CALLING) ? "Main_analysis_pipeline_output/Align" : "Sort_rCRS"));
        byStep.put(AnalysisStep.HAPLOGROUPS, script(paths, AnalysisStep.HAPLOGROUPS, "haplogroupClassifier_rCRS.sh", root, bwaThreads));
        byStep.put(AnalysisStep.TREE, script(paths, AnalysisStep.TREE, "phylogenetic_rCRS.sh", root, bwaThreads, project));
        return byStep.entrySet().stream().filter(e -> steps.contains(e.getKey())).flatMap(e -> e.getValue().stream()).toList();
    }

    private List<Command> qualityCommands(RuntimePaths paths) {
        List<Command> commands = new ArrayList<>();
        if (qcTools.contains(QcTool.FASTQC)) {
            commands.addAll(script(paths, AnalysisStep.QUALITY, "qualityControl_FastQC_rCRS.sh", root(paths),
                    String.valueOf(value(Setting.FASTQC_THREADS))));
        }
        if (qcTools.contains(QcTool.FASTP)) {
            for (InputFiles.Sample sample : input.complete()) {
                Path out = paths.resultsDir().resolve(ReportPaths.FASTP_DIR).resolve(sample.name());
                commands.add(new Command(AnalysisStep.QUALITY, List.of("fastp",
                        "-q", String.valueOf(value(Setting.FASTP_QUALITY)),
                        "-u", String.valueOf(value(Setting.FASTP_UNQUALIFIED)),
                        "-w", String.valueOf(value(Setting.FASTP_THREADS)),
                        "-l", String.valueOf(value(Setting.FASTP_LENGTH)),
                        "-i", sample.read1().toString(), "-I", sample.read2().toString(),
                        "-o", out.resolve(sample.name() + "_1.fastq.gz").toString(),
                        "-O", out.resolve(sample.name() + "_2.fastq.gz").toString(),
                        "--verbose", "--html", sample.name() + ".html", "--json", sample.name() + ".json"), out));
            }
        }
        return commands;
    }

    /** Writes the report pages again so they include every step that has just run. */
    public static Command rebuildPages(RuntimePaths paths) {
        return new Command(null, List.of("/bin/bash", script(paths, "webIndex_rCRS.sh"), root(paths)), paths.appRoot());
    }

    private static List<Command> script(RuntimePaths paths, AnalysisStep step, String name, String... arguments) {
        List<String> command = new ArrayList<>();
        command.add(script(paths, name));
        command.addAll(List.of(arguments));
        return List.of(new Command(step, List.copyOf(command), paths.appRoot()));
    }

    private static String script(RuntimePaths paths, String name) {
        return paths.script(name).toString();
    }

    private static String root(RuntimePaths paths) {
        return paths.appRoot().toString();
    }
}
