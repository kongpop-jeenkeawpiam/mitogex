#!/bin/bash
set -euo pipefail
shopt -s nullglob

# shellcheck source-path=SCRIPTDIR source=samples.sh
source "$(dirname "${BASH_SOURCE[0]}")/samples.sh"

echo "Starting the pipeline..."

base_dir="$1"
threads="${2:-4}"
project_title="${3:-MitoGEx}"

echo "Project name : ${project_title}"
date

# Define necessary directories and constants for the pipeline
OUTPUT_JSON_DIR="$base_dir/Software/file_log/json"

# Reset JSON input directory cleanly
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

# Ensure directories for BAM/CRAM and SAM/BAM processing exist
mkdir -p "$base_dir/Results/SAM_rCRS"
mkdir -p "$base_dir/Results/BAM_rCRS"
mkdir -p "$base_dir/Results/Sort_rCRS"

# Loop through BAM files and process them in one step
load_samples "$base_dir" bam
for filename1 in "${SAMPLES[@]}"; do
    i="${READ1[$filename1]}"

    # Sort BAM and add read groups
    java -jar -Xmx8g "$PICARD_PATH" AddOrReplaceReadGroups \
        I="$i" \
        O="$base_dir/Results/Sort_rCRS/${filename1}.sort.bam" \
        SORT_ORDER=coordinate \
        RGID="${project_title}" \
        RGLB="lib-${filename1}" \
        RGPL=illumina \
        RGPU=HiSeq \
        RGSM="${filename1}" \
        TMP_DIR="$base_dir/Results/Sort_rCRS"

    # Index the sorted BAM
    samtools index -@"${threads}" "$base_dir/Results/Sort_rCRS/${filename1}.sort.bam"

    # Create JSON configuration for the pipeline using the sorted BAM path
    bam_file="$base_dir/Results/Sort_rCRS/${filename1}.sort.bam"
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

# Cleanup empty or leftover SAM_rCRS directory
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

# Annotate Variants
mkdir -p "$base_dir/Results/ANNOVAR"
find_results "$base_dir/Results/Main_analysis_pipeline_output/VCF/" .sort.final.split.vcf "variant calls"
for sample_name in "${FOUND[@]}"; do
    VCFFile="$base_dir/Results/Main_analysis_pipeline_output/VCF/$sample_name.sort.final.split.vcf"
    cd "$base_dir/Results/ANNOVAR"
    echo "Processing $VCFFile"
    perl "$base_dir/Software/annovar/convert2annovar.pl" -format vcf4 -includeinfo "${VCFFile}" > "${sample_name}.avinput"
    perl "$base_dir/Software/annovar/table_annovar.pl" "${sample_name}.avinput" "$base_dir/Software/annovar/humandb" -buildver hg38 -out "${sample_name}" -remove -protocol MitImpact313 -operation f -nastring . -polish -otherinfo
    python "$base_dir/Software/scripts/python/extract_heteroplasmy.py" "${sample_name}.hg38_multianno.txt"
done

# Alignment quality assessment
mkdir -p "$base_dir/Results/AlignmentQuality"
# The desktop app follows the run by the lines that name a result directory
echo "Directory $base_dir/Results/AlignmentQuality/ is ready."
multi_sample_path_log="$base_dir/Results/AlignmentQuality/multi_sample_input.txt"
rm -f "${multi_sample_path_log}"
touch "${multi_sample_path_log}"

find_results "$base_dir/Results/Main_analysis_pipeline_output/Align/" .sort.realigned.bam "realigned BAM file"
for sample_name in "${FOUND[@]}"; do
    i="$base_dir/Results/Main_analysis_pipeline_output/Align/$sample_name.sort.realigned.bam"
    qualimap bamqc -bam "${i}" -nt "${threads}" -outdir "$base_dir/Results/AlignmentQuality/${sample_name}" -outformat html
    echo "${sample_name}   $base_dir/Results/AlignmentQuality/${sample_name}" >> "${multi_sample_path_log}"
done

# Multi-sample BAM QC
mkdir -p "$base_dir/Results/MultiSample_QC"
num_samples=$(wc -l < "${multi_sample_path_log}")
if [ "$num_samples" -gt 1 ]; then
    qualimap multi-bamqc -d "${multi_sample_path_log}" -outdir "$base_dir/Results/MultiSample_QC" -outformat html
else
    echo "Only one sample found in ${multi_sample_path_log}, skipping multi-sample BAM QC."
fi

# Haplogroup Classification
mkdir -p "$base_dir/Results/Haplogroup"
find_results "$base_dir/Results/Main_analysis_pipeline_output/VCF/" .sort.final.split.vcf "variant calls"
for sample_name in "${FOUND[@]}"; do
    VCFFile="$base_dir/Results/Main_analysis_pipeline_output/VCF/$sample_name.sort.final.split.vcf"
    echo "Haplogroup processing $VCFFile"
    cd "$base_dir/Results/Haplogroup"
    "$base_dir/Software/haplogrep3/haplogrep3" classify --tree=phylotree-fu-rcrs@1.2 --input="${VCFFile}" --output="$base_dir/Results/Haplogroup/${sample_name}.txt" --write-fasta --write-qc
done

cd "$base_dir"

# Phylogenetic analysis
mkdir -p "$base_dir/Results/Phylogenetic"
echo "Directory $base_dir/Results/Phylogenetic/ is ready."
# The tree holds the samples of the chosen folder, not everything in the Haplogroup directory
fasta_files=()
for sample in "${SAMPLES[@]}"; do
    if [ -f "$base_dir/Results/Haplogroup/$sample.fasta" ]; then
        fasta_files+=("$base_dir/Results/Haplogroup/$sample.fasta")
    fi
done
num_fasta_files=${#fasta_files[@]}

if [ "$num_fasta_files" -lt 3 ]; then
    echo "Info: At least 3 FASTA files are required for phylogenetic analysis, but only $num_fasta_files were found. Skipping IQ-TREE 2."
else
    cat "${fasta_files[@]}" > "$base_dir/Results/Phylogenetic/${project_title}.fasta"
    iqtree2 -s "$base_dir/Results/Phylogenetic/${project_title}.fasta" -m MFP -B 1000 -T AUTO

    contree_path="$base_dir/Results/Phylogenetic/${project_title}.fasta.contree"
    if [ -f "$contree_path" ]; then
        chmod 644 "$contree_path"
        if command -v conda >/dev/null 2>&1; then
            CONDA_PATH=$(conda info --base)
            if [ -f "$CONDA_PATH/etc/profile.d/conda.sh" ]; then
                # shellcheck source=/dev/null
                source "$CONDA_PATH/etc/profile.d/conda.sh"
                conda activate mitogex_ete
                python "$base_dir/Software/scripts/python/tree.py" "$base_dir" "$contree_path"
            fi
        fi

        for FILE in "$base_dir/Results/Phylogenetic"/*.fasta.contree; do
            BASENAME=$(basename "$FILE" .fasta.contree)
            bash "$base_dir/Software/scripts/Web/web_tree.sh" "$base_dir" "$BASENAME" "$FILE" > "$base_dir/Results/Phylogenetic/tree.html"
        done
    else
        echo "Warning: IQ-TREE output file ($contree_path) not found. Skipping tree HTML step."
    fi
fi

# Generate Web summary reports
mkdir -p "$base_dir/Results/Web"
bash "$base_dir/Software/scripts/Web/web_index.sh" "${base_dir}" > "$base_dir/Results/Web/index.html"

for FILE in "$base_dir/Results/ANNOVAR"/*.hg38_multianno_clean.txt; do
    BASENAME=$(basename "$FILE" .hg38_multianno_clean.txt)
    bash "$base_dir/Software/scripts/Web/web_sample.sh" "${base_dir}" "${BASENAME}" > "$base_dir/Results/Web/sample_${BASENAME}.html"
    bash "$base_dir/Software/scripts/Web/web_variants.sh" "${base_dir}" "${BASENAME}" > "$base_dir/Results/ANNOVAR/variants_${BASENAME}.html"
done

bash "$base_dir/Software/scripts/Web/web_haplogroup.sh" "${base_dir}" > "$base_dir/Results/Haplogroup/haplogroup.html"
