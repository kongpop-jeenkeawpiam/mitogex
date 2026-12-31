#!/bin/bash
set -e  # Exit script if any command fails

# shellcheck source-path=SCRIPTDIR source=samples.sh
source "$(dirname "${BASH_SOURCE[0]}")/samples.sh"

##Fastp
if [ -d "$1/Results/Fastp/" ]
then
    echo "Directory $1/Results/Fastp/ exists."
else
    echo "Directory $1/Results/Fastp/ does not exists, Creating Directory..."
    mkdir $1/Results/Fastp/
fi

load_samples "$1" fastq

qc_dirs=()
for filename1 in "${SAMPLES[@]}"; do
    file1="${READ1[$filename1]}"
    file2="${READ2[$filename1]}"

    mkdir -p "$1/Results/Fastp/${filename1}"
    qc_dirs+=("$1/Results/Fastp/${filename1}")

    echo "$file1 $file2"
    cd "$1/Results/Fastp/${filename1}"
    fastp -i "${file1}" -I "${file2}" -o "${filename1}_1.fastq.gz" -O "${filename1}_2.fastq.gz" -w ${2}  --verbose --html "${filename1}.html" --json "${filename1}.json"
done

# ✅ Add MultiQC step for Fastp results
    if [ -d "$1/Results/MultiQC/" ]; then
        echo "Directory $1/Results/MultiQC/ exists."
    else
        echo "Directory $1/Results/MultiQC/ does not exists, Creating Directory..."
        mkdir -p "$1/Results/MultiQC/"
    fi

    multiqc "${qc_dirs[@]}" -f -o "$1/Results/MultiQC/"
