#!/bin/bash
set -e

# shellcheck source-path=SCRIPTDIR source=samples.sh
source "$(dirname "${BASH_SOURCE[0]}")/samples.sh"

# Arguments
# $1 = working directory
# $2 = number of threads
# $3 = memory (e.g., -Xmx8g)
# $4 = project title
# $5 = input BAM path (used if provided)

bam_input="$5"

# Fall back to default path if empty
if [ -z "$bam_input" ]; then
    bam_input="$1/Results/BAM_rCRS"
fi

echo "Using BAM input directory: $bam_input"

mkdir -p "$1/Results/Sort_rCRS"

# The web platform leaves $5 empty for FASTQ input, and the desktop app passes the BAM_rCRS folder
if [ "${bam_input%/}" = "$1/Results/BAM_rCRS" ]; then
    load_samples "$1" fastq
else
    load_samples "$1" bam
fi
find_results "$bam_input/" .bam "BAM file"

for filename in "${FOUND[@]}"; do
    i="$bam_input/$filename.bam"

    java -jar $3 "$1/Software/picard/picard.jar" AddOrReplaceReadGroups \
        I="$i" \
        O="$1/Results/Sort_rCRS/${filename}.sort.bam" \
        SORT_ORDER=coordinate \
        RGID="$4" \
        RGLB="lib-${filename}" \
        RGPL=illumina \
        RGPU=HiSeq \
        RGSM="${filename}" \
        TMP_DIR="$1/Results/Sort_rCRS/"

    samtools index -@"$2" "$1/Results/Sort_rCRS/${filename}.sort.bam"
done
