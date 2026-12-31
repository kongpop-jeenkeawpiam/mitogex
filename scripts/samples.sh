#!/bin/bash
# Which samples the chosen folder holds, read from the list that select_dir.sh writes.
# The pipeline scripts source this file, so every step works on the same samples and names them the same way.

# The name of a sequencing file without its folder, extension and, for FASTQ, the read number at the end.
sample_name() {
    local name="${1##*/}"
    if [[ "$name" == *.bam ]]; then
        name="${name%.bam}"
    else
        name="${name%.gz}"
        name="${name%.fastq}"
        name="${name%.fq}"
        name="${name%_[12]}"
    fi
    echo "$name"
}

# load_samples <mitogex-root> [fastq|bam]
# Sets SAMPLES to the sample names, and READ1 and READ2 to the files of each name. A BAM file is READ1.
# Without a kind, a folder that holds any BAM file is BAM input, as in the app.
# Stops the script when there is nothing to analyse.
load_samples() {
    local list="$1/Software/file_log/all_file_log.txt" kind="${2:-}" file name prefix read2
    SAMPLES=()
    declare -gA READ1=() READ2=()

    if [ ! -f "$list" ]; then
        echo "[ERROR] There is no list of input files. Choose the folder again, or run select_dir.sh first." >&2
        exit 1
    fi
    if [ -z "$kind" ]; then
        kind=fastq
        if grep -q '\.bam$' "$list"; then
            kind=bam
        fi
    fi

    while IFS= read -r file; do
        read2=""
        case "$kind:$file" in
            bam:*.bam) ;;
            fastq:*_1.fastq.gz | fastq:*_1.fastq | fastq:*_1.fq.gz | fastq:*_1.fq)
                prefix="${file%_1.*}"
                read2="${prefix}_2${file#"${prefix}_1"}"
                if [ ! -f "$read2" ]; then
                    echo "[WARNING] Missing R2 pair for: $file — skipping." >&2
                    continue
                fi
                ;;
            *) continue ;;
        esac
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
        echo "[ERROR] The chosen folder has no complete $kind samples." >&2
        exit 1
    fi
    echo "[INFO] Samples of the chosen folder: ${SAMPLES[*]}"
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
