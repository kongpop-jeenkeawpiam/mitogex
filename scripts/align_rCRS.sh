#!/bin/bash
set -e  # Exit script if any command fails

# shellcheck source-path=SCRIPTDIR source=samples.sh
source "$(dirname "${BASH_SOURCE[0]}")/samples.sh"

# Arguments
# $1 = new_workingDir
# $2 = thread count
# $3 = inputDir (kept for the callers; select_dir.sh has already listed its files)
# $4 = BWA-MEM minimum score

# Directories
fastp_dir="$1/Results/Fastp"
sam_dir="$1/Results/SAM_rCRS"
bam_dir="$1/Results/BAM_rCRS"
hg38_ref="$1/Software/References/hg38/Homo_sapiens_assembly38.fasta"

mkdir -p "$sam_dir"
mkdir -p "$bam_dir"

load_samples "$1" fastq

# Trimmed reads count only when fastp made them from these very files, and after the files last changed.
# An earlier run may have trimmed another sample of the same name.
trimmed_from_input() {
    local trimmed="$fastp_dir/$1/$1"
    [ -f "${trimmed}_1.fastq.gz" ] && [ -f "${trimmed}_2.fastq.gz" ] && [ -f "$trimmed.json" ] &&
        [ ! "${READ1[$1]}" -nt "${trimmed}_1.fastq.gz" ] && [ ! "${READ2[$1]}" -nt "${trimmed}_2.fastq.gz" ] &&
        grep -qF -- " -i ${READ1[$1]} -I ${READ2[$1]} " "$trimmed.json"
}

for filename1 in "${SAMPLES[@]}"; do
    i="${READ1[$filename1]}"
    file2="${READ2[$filename1]}"
    if trimmed_from_input "$filename1"; then
        i="$fastp_dir/$filename1/${filename1}_1.fastq.gz"
        file2="$fastp_dir/$filename1/${filename1}_2.fastq.gz"
        echo "[INFO] Using Fastp processed files of $filename1"
    else
        echo "[INFO] Using original FASTQ files of $filename1"
    fi

    echo "[INFO] Processing sample: $filename1"

    # Run BWA MEM
    bwa mem -t "$2" -T $4 -M -P "$hg38_ref" "$i" "$file2" > "$sam_dir/${filename1}.sam"

    # Convert SAM to BAM
    samtools view -@${2} -bS "$sam_dir/${filename1}.sam" > "$bam_dir/${filename1}.bam"

    # Cleanup SAM
    rm "$sam_dir/${filename1}.sam"
done
