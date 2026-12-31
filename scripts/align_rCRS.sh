#!/bin/bash
set -euo pipefail
shopt -s nullglob

# shellcheck source-path=SCRIPTDIR source=samples.sh
source "$(dirname "${BASH_SOURCE[0]}")/samples.sh"

# Arguments
# $1 = workingDir
# $2 = thread count
# $3 = inputDir (kept for the callers; select_dir.sh has already listed its files)
# $4 = BWA-MEM minimum score (-T, default 30)

base_dir="$1"
threads="${2:-4}"
min_score="${4:-30}"

bam_dir="$base_dir/Results/BAM_rCRS"
hg38_ref="$base_dir/Software/References/hg38/Homo_sapiens_assembly38.fasta"

mkdir -p "$bam_dir"

load_samples "$base_dir" fastq
use_trimmed_reads "$base_dir"

for filename1 in "${SAMPLES[@]}"; do
    i="${READ1[$filename1]}"
    file2="${READ2[$filename1]}"

    echo "[INFO] Processing sample: $filename1"

    # Later steps take any .bam file in this folder, so an unfinished one has another name and is removed on exit
    partial="$bam_dir/${filename1}.bam.partial"
    trap 'rm -f "$partial"' EXIT

    # Run BWA MEM and write its output as BAM
    bwa mem -t "$threads" -T "$min_score" -M -P "$hg38_ref" "$i" "$file2" |
        samtools view -@"$threads" -b - > "$partial"
    mv -f "$partial" "$bam_dir/${filename1}.bam"
done
