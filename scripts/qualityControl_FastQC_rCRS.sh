#!/bin/bash
set -e  # Exit script if any command fails

# shellcheck source-path=SCRIPTDIR source=samples.sh
source "$(dirname "${BASH_SOURCE[0]}")/samples.sh"

filename="$1/Software/file_log/all_file_log.txt"
# FastQC
if [ -d "$1/Results/FastQC/" ]
        then
            echo "Directory $1/Results/FastQC/ exists."
        else
            echo "Directory $1/Results/FastQC/ does not exists, Creating Directory..."
            mkdir $1/Results/FastQC/
        fi

# Every sequencing file of the chosen folder, also one without its pair
declare -A qc_dirs
while IFS= read -r p <&3; do
    filename1=$(sample_name "$p")
    mkdir -p "$1/Results/FastQC/${filename1}"
    qc_dirs["$1/Results/FastQC/${filename1}"]=1
    fastqc -t ${2} "$p" --outdir="$1/Results/FastQC/${filename1}"
done 3< "$filename"

##Multiqc
if [ -d "$1/Results/MultiQC/" ]
then
    echo "Directory $1/Results/MultiQC/ exists."
    
else
    echo "Directory $1/Results/MultiQC/ does not exists, Creating Directory..."
    mkdir $1/Results/MultiQC/
fi

multiqc "${!qc_dirs[@]}" -f -o $1/Results/MultiQC
