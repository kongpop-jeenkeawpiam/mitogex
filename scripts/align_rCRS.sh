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

sam_dir="$base_dir/Results/SAM_rCRS"
bam_dir="$base_dir/Results/BAM_rCRS"
hg38_ref="$base_dir/Software/References/hg38/Homo_sapiens_assembly38.fasta"

mkdir -p "$sam_dir" "$bam_dir"

load_samples "$base_dir" fastq
use_trimmed_reads "$base_dir"

for filename1 in "${SAMPLES[@]}"; do
    i="${READ1[$filename1]}"
    file2="${READ2[$filename1]}"

    echo "[INFO] Processing sample: $filename1"

    # Run BWA MEM
    bwa mem -t "$threads" -T "$min_score" -M -P "$hg38_ref" "$i" "$file2" > "$sam_dir/${filename1}.sam"

    # Convert SAM to BAM
    samtools view -@"$threads" -bS "$sam_dir/${filename1}.sam" > "$bam_dir/${filename1}.bam"

    # Cleanup SAM
    rm -f "$sam_dir/${filename1}.sam"
done
