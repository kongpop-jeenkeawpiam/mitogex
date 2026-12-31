#!/bin/bash
set -euo pipefail
shopt -s nullglob

# Arguments
# $1 = workingDir
# $2 = thread count
# $3 = inputDir (used when Fastp not selected)
# $4 = BWA-MEM minimum score (-T, default 30)

base_dir="$1"
threads="${2:-4}"
input_dir="${3:-$base_dir/uploads}"
min_score="${4:-30}"

fastp_dir="$base_dir/Results/Fastp"
sam_dir="$base_dir/Results/SAM_rCRS"
bam_dir="$base_dir/Results/BAM_rCRS"
hg38_ref="$base_dir/Software/References/hg38/Homo_sapiens_assembly38.fasta"

mkdir -p "$sam_dir" "$bam_dir"

# Collect R1 FASTQ files from Fastp output if present, else from original input directory
r1_files=(
    "$fastp_dir"/*/*_1.fastq.gz
    "$fastp_dir"/*/*_1.fastq
    "$fastp_dir"/*/*_1.fq.gz
    "$fastp_dir"/*/*_1.fq
)
if [ "${#r1_files[@]}" -gt 0 ]; then
    echo "[INFO] Using Fastp processed files..."
else
    echo "[INFO] Using original FASTQ files from: $input_dir"
    r1_files=(
        "$input_dir"/*_1.fastq.gz
        "$input_dir"/*_1.fastq
        "$input_dir"/*_1.fq.gz
        "$input_dir"/*_1.fq
    )
fi

if [ "${#r1_files[@]}" -eq 0 ]; then
    echo "[ERROR] No R1 FASTQ files found for alignment." >&2
    exit 1
fi

# Loop through R1 files and resolve matching R2 pairs across .fastq.gz, .fastq, .fq.gz, .fq
for i in "${r1_files[@]}"; do
    filename=$(basename -- "$i")
    filename1="${filename%_1.*}"

    if [[ "$i" == *_1.fastq.gz ]]; then
        file2="${i%_1.fastq.gz}_2.fastq.gz"
    elif [[ "$i" == *_1.fastq ]]; then
        file2="${i%_1.fastq}_2.fastq"
    elif [[ "$i" == *_1.fq.gz ]]; then
        file2="${i%_1.fq.gz}_2.fq.gz"
    elif [[ "$i" == *_1.fq ]]; then
        file2="${i%_1.fq}_2.fq"
    else
        echo "[WARNING] Unrecognized R1 filename format: $i — skipping."
        continue
    fi

    if [[ ! -f "$file2" ]]; then
        echo "[WARNING] Missing R2 pair for: $i (expected $file2) — skipping."
        continue
    fi

    echo "[INFO] Processing sample: $filename1"

    # Run BWA MEM
    bwa mem -t "$threads" -T "$min_score" -M -P "$hg38_ref" "$i" "$file2" > "$sam_dir/${filename1}.sam"

    # Convert SAM to BAM
    samtools view -@"$threads" -bS "$sam_dir/${filename1}.sam" > "$bam_dir/${filename1}.bam"

    # Cleanup SAM
    rm -f "$sam_dir/${filename1}.sam"
done
