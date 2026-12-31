#!/bin/bash
set -e

# shellcheck source-path=SCRIPTDIR source=samples.sh
source "$(dirname "${BASH_SOURCE[0]}")/samples.sh"

base_dir=$1
threads=$2
bam_subfolder=$3  # Either Main_analysis_pipeline_output/Align or Sort_rCRS

input_path="$base_dir/Results/$bam_subfolder"
output_dir="$base_dir/Results/AlignmentQuality"
multi_sample_path_log="$output_dir/multi_sample_input.txt"


echo $bam_subfolder

# Ensure output directories exist
mkdir -p "$output_dir"

# Remove existing multi-sample file if present
[ -f "$multi_sample_path_log" ] && rm "$multi_sample_path_log"

# Variant calling adds .realigned to the names of the sorted files
suffix=.sort
if [ "$bam_subfolder" != "Sort_rCRS" ]; then
    suffix=.sort.realigned
fi
load_samples "$base_dir"
find_results "$input_path/" "$suffix.bam" "BAM file"

# Run per-sample BAM QC
for sample in "${FOUND[@]}"; do
    filename="$sample$suffix"
    i="$input_path/$filename.bam"
    qualimap bamqc -bam "$i" -nt "$threads" -outdir "$output_dir/$filename" -outformat html
    echo "$filename   $output_dir/$filename" >> "$multi_sample_path_log"
done

# Run multi-sample QC if more than one sample
mkdir -p "$base_dir/Results/MultiSample_QC"
if [ "$(wc -l < "$multi_sample_path_log")" -gt 1 ]; then
    qualimap multi-bamqc -d "$multi_sample_path_log" -outdir "$base_dir/Results/MultiSample_QC" -outformat html
else
    echo "Only one sample found; skipping multi-sample QC."
fi
