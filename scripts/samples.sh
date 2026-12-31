#!/bin/bash
# Which samples the chosen folder holds, read from the list that select_dir.sh writes.
# The scripts of the desktop app and the web platform source this file, so every step
# works on the same samples and names them the same way.

# A read number counts only right before the extension: _1, _R1 or _R1_001, and the same with 2.
# Keep this in step with _find_fastq_pairs in backend/app/pipeline/orchestrator.py.
READ_FILE='^(.+)_([12]|R[12]|R[12]_001)(\.(fastq|fq)(\.gz)?)$'

# The name of a sequencing file without its folder, read number and extension.
sample_name() {
    local name="${1##*/}"
    if [[ "$name" =~ $READ_FILE ]]; then
        name="${BASH_REMATCH[1]}"
    else
        name="${name%.bam}"
        name="${name%.gz}"
        name="${name%.fastq}"
        name="${name%.fq}"
    fi
    echo "$name"
}

# Prints 1 or 2 for a FASTQ file of a pair, and nothing for any other file.
read_number() {
    if [[ "$1" =~ $READ_FILE ]]; then
        local number="${BASH_REMATCH[2]#R}"
        echo "${number%_001}"
    fi
}

# load_samples <mitogex-root> [fastq|bam]
# Sets SAMPLES to the sample names, and READ1 and READ2 to the files of each name. A BAM file is READ1.
# Without a kind it takes both, and find_results then keeps the samples that went through the earlier steps:
# for a folder with BAM and FASTQ files, the desktop app runs the BAM files and the web platform the FASTQ files.
# Stops the script when there is nothing to analyse.
load_samples() {
    local list="$1/Software/file_log/all_file_log.txt" kind="${2:-}" file name read2
    SAMPLES=()
    declare -gA READ1=() READ2=()

    if [ ! -f "$list" ]; then
        echo "[ERROR] There is no list of input files. Choose the folder again, or run select_dir.sh first." >&2
        exit 1
    fi

    while IFS= read -r file; do
        read2=""
        if [[ "$file" == *.bam ]]; then
            [ "$kind" != fastq ] || continue
        elif [ "$kind" != bam ] && [ "$(read_number "$file")" = 1 ]; then
            [[ "$file" =~ $READ_FILE ]]
            read2="${BASH_REMATCH[1]}_${BASH_REMATCH[2]/1/2}${BASH_REMATCH[3]}"
            if [ ! -f "$read2" ]; then
                echo "[WARNING] Missing R2 pair for: $file (expected $read2) — skipping." >&2
                continue
            fi
        else
            continue
        fi
        name=$(sample_name "$file")
        if [ -n "${READ1[$name]:-}" ]; then
            echo "[WARNING] $name is in the folder twice. Using ${READ1[$name]}, not $file." >&2
            continue
        fi
        SAMPLES+=("$name")
        READ1[$name]="$file"
        # shellcheck disable=SC2034  # read by the scripts that source this file
        READ2[$name]="$read2"
    done < "$list"

    if [ "${#SAMPLES[@]}" -eq 0 ]; then
        echo "[ERROR] The chosen folder has no complete ${kind:-FASTQ or BAM} samples." >&2
        exit 1
    fi
    echo "[INFO] Samples of the chosen folder: ${SAMPLES[*]}"
}

# use_trimmed_reads <mitogex-root>
# Points READ1 and READ2 at the fastp output of each sample that has it.
# Trimmed reads count only when fastp made them from these very files, and after the files last changed:
# the desktop app keeps one Results folder, where an earlier run may have trimmed another sample of the same name.
use_trimmed_reads() {
    local sample trimmed
    for sample in "${SAMPLES[@]}"; do
        trimmed="$1/Results/Fastp/$sample/$sample"
        if [ -f "${trimmed}_1.fastq.gz" ] && [ -f "${trimmed}_2.fastq.gz" ] && [ -f "$trimmed.json" ] &&
            [ ! "${READ1[$sample]}" -nt "${trimmed}_1.fastq.gz" ] && [ ! "${READ2[$sample]}" -nt "${trimmed}_2.fastq.gz" ] &&
            grep -qF -- " -i ${READ1[$sample]} -I ${READ2[$sample]} " "$trimmed.json"; then
            READ1[$sample]="${trimmed}_1.fastq.gz"
            READ2[$sample]="${trimmed}_2.fastq.gz"
            echo "[INFO] Using Fastp processed files of $sample"
        else
            echo "[INFO] Using original FASTQ files of $sample"
        fi
    done
}

# find_results <path before the name> <path after the name> <what it is>
# Sets FOUND to the samples that have this result of an earlier step. Stops the script when none has it.
find_results() {
    local sample
    FOUND=()
    for sample in "${SAMPLES[@]}"; do
        if [ -f "$1$sample$2" ]; then
            FOUND+=("$sample")
        else
            echo "[WARNING] $sample has no $3 — skipping. Expected $1$sample$2" >&2
        fi
    done
    if [ "${#FOUND[@]}" -eq 0 ]; then
        echo "[ERROR] No $3 for any sample of the chosen folder: ${SAMPLES[*]}. Run the step that makes it first." >&2
        exit 1
    fi
}
