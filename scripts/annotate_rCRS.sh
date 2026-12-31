#!/bin/bash
set -euo pipefail
shopt -s nullglob

base_dir="$1"

mkdir -p "$base_dir/Results/ANNOVAR"
mkdir -p "$base_dir/Results/Web"

# Annotate Variants
for VCFFile in "$base_dir/Results/Main_analysis_pipeline_output/VCF"/*.sort.final.split.vcf; do
    sample_name=$(basename -- "$VCFFile" .sort.final.split.vcf)
    cd "$base_dir/Results/ANNOVAR"
    if [[ "$VCFFile" != *"index"* ]]; then
        echo "Processing $VCFFile"
        perl "$base_dir/Software/annovar/convert2annovar.pl" -format vcf4 -includeinfo "${VCFFile}" > "${sample_name}.avinput"
        perl "$base_dir/Software/annovar/table_annovar.pl" "${sample_name}.avinput" "$base_dir/Software/annovar/humandb" -buildver hg38 -out "${sample_name}" -remove -protocol MitImpact313 -operation f -nastring . -polish -otherinfo
        python "$base_dir/Software/scripts/python/extract_heteroplasmy.py" "${sample_name}.hg38_multianno.txt"
    else
        echo "Skipping $VCFFile (contains 'index')"
    fi
done

# Generate sample.html and variants.html for each BASENAME
for FILE in "$base_dir/Results/ANNOVAR"/*.hg38_multianno_clean.txt; do
    BASENAME=$(basename -- "$FILE" .hg38_multianno_clean.txt)
    bash "$base_dir/Software/scripts/Web/web_sample.sh" "${base_dir}" "${BASENAME}" > "$base_dir/Results/Web/sample_${BASENAME}.html"
    bash "$base_dir/Software/scripts/Web/web_variants.sh" "${base_dir}" "${BASENAME}" > "$base_dir/Results/Web/variants_${BASENAME}.html"
done
