package com.mitogex;

/** A tool parameter that can be changed in a run with chosen steps. */
public enum Setting {
    FASTP_QUALITY(AnalysisStep.QUALITY, "Minimum base quality", "Phred", "fastp -q. A base with a lower Phred score counts as unqualified.", 15, 0, 93),
    FASTP_UNQUALIFIED(AnalysisStep.QUALITY, "Unqualified bases allowed", "%", "fastp -u. A read with a larger share of unqualified bases is dropped.", 40, 0, 100),
    FASTP_LENGTH(AnalysisStep.QUALITY, "Minimum read length", "bases", "fastp -l. Shorter reads are dropped after trimming.", 15, 1, 1000),
    FASTP_THREADS(AnalysisStep.QUALITY, "fastp threads", "", "fastp -w. fastp uses at most 16.", 4, 1, 16),
    FASTQC_THREADS(AnalysisStep.QUALITY, "FastQC threads", "", "fastqc -t.", 4, 1, 256),
    BWA_THREADS(AnalysisStep.ALIGNMENT, "Threads", "", "bwa mem -t. Also passed to the later steps.", 4, 1, 256),
    BWA_SCORE(AnalysisStep.ALIGNMENT, "Minimum alignment score", "", "bwa mem -T. Alignments with a lower score are left out.", 30, 0, 1000),
    MEMORY(AnalysisStep.SORTING, "Java memory", "GB", "Picard's Java heap, -Xmx.", 8, 1, 1024),
    QUALIMAP_THREADS(AnalysisStep.ALIGNMENT_QUALITY, "Threads", "", "qualimap -nt.", 8, 1, 256);

    private final AnalysisStep step;
    private final String label;
    private final String unit;
    private final String help;
    private final int defaultValue;
    private final int min;
    private final int max;

    Setting(AnalysisStep step, String label, String unit, String help, int defaultValue, int min, int max) {
        this.step = step;
        this.label = label;
        this.unit = unit;
        this.help = help;
        this.defaultValue = defaultValue;
        this.min = min;
        this.max = max;
    }

    public AnalysisStep step() {
        return step;
    }

    public String label() {
        return label;
    }

    public String unit() {
        return unit;
    }

    public String help() {
        return help;
    }

    public int defaultValue() {
        return defaultValue;
    }

    public int min() {
        return min;
    }

    public int max() {
        return max;
    }
}
