#!/bin/bash
set -euo pipefail
shopt -s nullglob

base_dir="$1"
OUTPUT_JSON_DIR="$base_dir/Software/file_log/json"

# Reset OUTPUT_JSON_DIR cleanly
if [ -d "$OUTPUT_JSON_DIR" ]; then
    echo "Directory $OUTPUT_JSON_DIR exists. Removing old files..."
    rm -rf "$OUTPUT_JSON_DIR"
else
    echo "Directory $OUTPUT_JSON_DIR does not exist. Skipping removal of old files."
fi
mkdir -p "$OUTPUT_JSON_DIR"

GATK_PATH="${base_dir}/Software/gatk/gatk"
GATK_LOCAL_PATH="${base_dir}/Software/gatk/gatk-package-4.6.0.0-local.jar"
PICARD_PATH="${base_dir}/Software/picard/picard.jar"
HAPLOCHECK_PATH="${base_dir}/Software/mtdnaserver/haplocheckCLI.jar"
REF_FASTA="${base_dir}/Software/References/hg38/Homo_sapiens_assembly38.fasta"
REF_DICT="${base_dir}/Software/References/hg38/Homo_sapiens_assembly38.dict"
REF_FASTA_INDEX="${base_dir}/Software/References/hg38/Homo_sapiens_assembly38.fasta.fai"
MT_DICT="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.dict"
MT_FASTA="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.fasta"
MT_FASTA_INDEX="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.fasta.fai"
MT_AMB="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.fasta.amb"
MT_ANN="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.fasta.ann"
MT_BWT="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.fasta.bwt"
MT_PAC="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.fasta.pac"
MT_SA="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.fasta.sa"
BLACKLISTED_SITES="${base_dir}/Software/References/chrM/blacklist_sites.hg38.chrM.bed"
BLACKLISTED_SITES_INDEX="${base_dir}/Software/References/chrM/blacklist_sites.hg38.chrM.bed.idx"
MT_SHIFTED_DICT="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.shifted_by_8000_bases.dict"
MT_SHIFTED_FASTA="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.shifted_by_8000_bases.fasta"
MT_SHIFTED_FASTA_INDEX="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.shifted_by_8000_bases.fasta.fai"
MT_SHIFTED_AMB="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.shifted_by_8000_bases.fasta.amb"
MT_SHIFTED_ANN="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.shifted_by_8000_bases.fasta.ann"
MT_SHIFTED_BWT="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.shifted_by_8000_bases.fasta.bwt"
MT_SHIFTED_PAC="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.shifted_by_8000_bases.fasta.pac"
MT_SHIFTED_SA="${base_dir}/Software/References/chrM/Homo_sapiens_assembly38.chrM.shifted_by_8000_bases.fasta.sa"
SHIFT_BACK_CHAIN="${base_dir}/Software/References/chrM/ShiftBack.chain"
CONTROL_REGION_SHIFTED_REFERENCE_INTERVAL_LIST="${base_dir}/Software/References/chrM/control_region_shifted.chrM.interval_list"
NON_CONTROL_REGION_INTERVAL_LIST="${base_dir}/Software/References/chrM/non_control_region.chrM.interval_list"

# Ensure directories exist
mkdir -p "$base_dir/Results/SAM_rCRS"
mkdir -p "$base_dir/Results/BAM_rCRS"
mkdir -p "$base_dir/Results/Sort_rCRS"

# Prefer sorted BAMs in Sort_rCRS (supports BAM-only runs), falling back to BAM_rCRS
input_bams=("$base_dir/Results/Sort_rCRS"/*.sort.bam)
using_sort_dir=true
if [ "${#input_bams[@]}" -eq 0 ]; then
    input_bams=("$base_dir/Results/BAM_rCRS"/*.bam)
    using_sort_dir=false
fi

if [ "${#input_bams[@]}" -eq 0 ]; then
    echo "[ERROR] No BAM files found in Sort_rCRS or BAM_rCRS." >&2
    exit 1
fi

for i in "${input_bams[@]}"; do
    if [ "$using_sort_dir" = true ]; then
        filename1=$(basename -- "$i" .sort.bam)
        bam_file="$i"
    else
        filename=$(basename -- "$i" .bam)
        filename1="${filename%%_*}"
        bam_file="$base_dir/Results/Sort_rCRS/${filename1}.sort.bam"
    fi

    bam_index="${bam_file}.bai"
    output_json="${OUTPUT_JSON_DIR}/${filename1}_inputs.json"

    cat <<EOF > "$output_json"
{
  "MitochondriaPipeline.gatk_path": "$GATK_PATH",
  "MitochondriaPipeline.gatk_local_path": "$GATK_LOCAL_PATH",
  "MitochondriaPipeline.AlignAndCall.picard_path": "$PICARD_PATH",
  "MitochondriaPipeline.picard_path": "$PICARD_PATH",
  "MitochondriaPipeline.haplocheck_path": "$HAPLOCHECK_PATH",
  "MitochondriaPipeline.wgs_aligned_input_bam_or_cram": "$bam_file",
  "MitochondriaPipeline.wgs_aligned_input_bam_or_cram_index": "$bam_index",
  "MitochondriaPipeline.ref_fasta": "$REF_FASTA",
  "MitochondriaPipeline.ref_dict": "$REF_DICT",
  "MitochondriaPipeline.ref_fasta_index": "$REF_FASTA_INDEX",
  "MitochondriaPipeline.mt_dict": "$MT_DICT",
  "MitochondriaPipeline.mt_fasta": "$MT_FASTA",
  "MitochondriaPipeline.mt_fasta_index": "$MT_FASTA_INDEX",
  "MitochondriaPipeline.mt_amb": "$MT_AMB",
  "MitochondriaPipeline.mt_ann": "$MT_ANN",
  "MitochondriaPipeline.mt_bwt": "$MT_BWT",
  "MitochondriaPipeline.mt_pac": "$MT_PAC",
  "MitochondriaPipeline.mt_sa": "$MT_SA",
  "MitochondriaPipeline.blacklisted_sites": "$BLACKLISTED_SITES",
  "MitochondriaPipeline.blacklisted_sites_index": "$BLACKLISTED_SITES_INDEX",
  "MitochondriaPipeline.mt_shifted_dict": "$MT_SHIFTED_DICT",
  "MitochondriaPipeline.mt_shifted_fasta": "$MT_SHIFTED_FASTA",
  "MitochondriaPipeline.mt_shifted_fasta_index": "$MT_SHIFTED_FASTA_INDEX",
  "MitochondriaPipeline.mt_shifted_amb": "$MT_SHIFTED_AMB",
  "MitochondriaPipeline.mt_shifted_ann": "$MT_SHIFTED_ANN",
  "MitochondriaPipeline.mt_shifted_bwt": "$MT_SHIFTED_BWT",
  "MitochondriaPipeline.mt_shifted_pac": "$MT_SHIFTED_PAC",
  "MitochondriaPipeline.mt_shifted_sa": "$MT_SHIFTED_SA",
  "MitochondriaPipeline.shift_back_chain": "$SHIFT_BACK_CHAIN",
  "MitochondriaPipeline.control_region_shifted_reference_interval_list": "$CONTROL_REGION_SHIFTED_REFERENCE_INTERVAL_LIST",
  "MitochondriaPipeline.non_control_region_interval_list": "$NON_CONTROL_REGION_INTERVAL_LIST"
}
EOF

    echo "Created JSON file: $output_json"
done

# Check if files exist in SAM_rCRS directory and remove them
if [ -d "$base_dir/Results/SAM_rCRS" ] && [ -n "$(ls -A "$base_dir/Results/SAM_rCRS")" ]; then
    echo "Removing files in $base_dir/Results/SAM_rCRS"
    rm -rf "$base_dir/Results/SAM_rCRS"
else
    echo "No files to remove in $base_dir/Results/SAM_rCRS"
fi

echo "All JSON files generated."

# Mitochondrial Analysis Pipeline with Cromwell
mkdir -p "$base_dir/Results/JSON_output"
for jsonFile in "$OUTPUT_JSON_DIR"/*.json; do
    cd "$base_dir/Results"
    sample_name=$(basename -- "$jsonFile" _inputs.json)
    java -jar "${base_dir}/Software/cromwell-87.jar" run \
        "${base_dir}/Software/scripts/WDL/MitochondriaPipeline.wdl" \
        --inputs "${jsonFile}" \
        -m "$base_dir/Results/JSON_output/${sample_name}_output.json"

    output_dirs=(
        "Main_analysis_pipeline_output/Align"
        "Main_analysis_pipeline_output/Sort"
        "Main_analysis_pipeline_output/Statistics"
        "Main_analysis_pipeline_output/VCF"
        "Main_analysis_pipeline_output/Haplogroup_check"
    )
    for dir in "${output_dirs[@]}"; do
        mkdir -p "$base_dir/Results/$dir"
    done

    json_output="$base_dir/Results/JSON_output/${sample_name}_output.json"
    declare -A paths=(
        ["MitochondriaPipeline.mt_aligned_bai"]="Main_analysis_pipeline_output/Align"
        ["MitochondriaPipeline.subset_bai"]="Main_analysis_pipeline_output/Sort"
        ["MitochondriaPipeline.base_level_coverage_metrics"]="Main_analysis_pipeline_output/Statistics/${sample_name}_per_base_coverage.tsv"
        ["MitochondriaPipeline.subset_bam"]="Main_analysis_pipeline_output/Sort"
        ["MitochondriaPipeline.theoretical_sensitivity_metrics"]="Main_analysis_pipeline_output/Statistics/${sample_name}_theoretical_sensitivity.txt"
        ["MitochondriaPipeline.coverage_metrics"]="Main_analysis_pipeline_output/Statistics/${sample_name}_metrics.txt"
        ["MitochondriaPipeline.split_vcf"]="Main_analysis_pipeline_output/VCF/${sample_name}.sort.final.split.vcf"
        ["MitochondriaPipeline.split_vcf_index"]="Main_analysis_pipeline_output/VCF/${sample_name}.index.sort.final.split.vcf"
        ["MitochondriaPipeline.duplicate_metrics"]="Main_analysis_pipeline_output/Statistics"
        ["MitochondriaPipeline.input_vcf_for_haplochecker"]="Main_analysis_pipeline_output/Haplogroup_check/${sample_name}_splitAndPassOnly.vcf"
        ["MitochondriaPipeline.mt_aligned_bam"]="Main_analysis_pipeline_output/Align"
        ["MitochondriaPipeline.out_vcf_index"]="Main_analysis_pipeline_output/Sort"
        ["MitochondriaPipeline.out_vcf"]="Main_analysis_pipeline_output/Sort"
        ["MitochondriaPipeline.contamination_metrics"]="Main_analysis_pipeline_output/Statistics/${sample_name}.contamination_metrics.txt"
    )

    for key in "${!paths[@]}"; do
        file_path=$(jq -r ".outputs[\"$key\"] // empty" "$json_output")
        dest_dir="${paths[$key]}"
        if [[ -n "$file_path" && -f "$file_path" ]]; then
            cp "$file_path" "$base_dir/Results/$dest_dir"
            echo "Moved $file_path to $base_dir/Results/$dest_dir"
        else
            echo "Key '$key' not found in the JSON or the file does not exist."
        fi
    done

    echo "Cleaning up cromwell directories..."
    rm -rf "$base_dir/Results/cromwell-executions" "$base_dir/Results/cromwell-workflow-logs"
    echo "Cleanup complete."
done
