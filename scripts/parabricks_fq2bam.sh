#!/bin/bash
set -euo pipefail

# shellcheck source-path=SCRIPTDIR source=samples.sh
source "$(dirname "${BASH_SOURCE[0]}")/samples.sh"

# MitoGEx Hybrid GPU Alignment & Sorting Helper (NVIDIA Clara Parabricks fq2bam)
# Produces coordinate-sorted, read-group-tagged, indexed BAMs under:
#   $1/Results/Sort_rCRS/<sample>.sort.bam (+ .bai)
# so Broad MitochondriaPipeline.wdl (GATK Mutect2 --mitochondria-mode) runs seamlessly downstream.
#
# Arguments:
#   $1 = isolated project_dir
#   $2 = uploads_dir (paired FASTQ input directory)
#   $3 = project_title
#   $4 = num_gpus (default: 1)
#   $5 = runtime (apptainer | docker | native, default: apptainer)
#   $6 = container image (default: nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1)

PROJECT_DIR="$1"
UPLOADS_DIR="$2"
PROJECT_TITLE="${3:-MitoGEx}"
NUM_GPUS="${4:-1}"
RUNTIME="${5:-apptainer}"
IMAGE="${6:-nvcr.io/nvidia/clara/clara-parabricks:4.3.1-1}"

REF_FASTA="$PROJECT_DIR/Software/References/hg38/Homo_sapiens_assembly38.fasta"
SORT_DIR="$PROJECT_DIR/Results/Sort_rCRS"

mkdir -p "$SORT_DIR"

if [ ! -f "$REF_FASTA" ]; then
    echo "[ERROR] GRCh38 reference FASTA not found at: $REF_FASTA" >&2
    exit 1
fi

REF_DIR="$(dirname "$(readlink -f "$REF_FASTA")")"
ABS_PROJECT="$(readlink -f "$PROJECT_DIR")"
ABS_UPLOADS="$(readlink -f "$UPLOADS_DIR")"

load_samples "$PROJECT_DIR" fastq
use_trimmed_reads "$PROJECT_DIR"

for sample in "${SAMPLES[@]}"; do
    r1="${READ1[$sample]}"
    r2="${READ2[$sample]}"
    out_bam="$SORT_DIR/${sample}.sort.bam"
    echo "[INFO] Running NVIDIA Parabricks fq2bam for sample=$sample (GPUs=$NUM_GPUS, runtime=$RUNTIME)"

    PB_ARGS=(
        pbrun fq2bam
        --ref "$REF_FASTA"
        --in-fq "$r1" "$r2"
        --out-bam "$out_bam"
        --read-group-sm "$sample"
        --read-group-lb "lib-${sample}"
        --read-group-pl illumina
        --read-group-id-prefix "$PROJECT_TITLE"
        --num-gpus "$NUM_GPUS"
    )

    case "$RUNTIME" in
        native)
            "${PB_ARGS[@]}"
            ;;
        docker)
            docker run --rm --gpus "count=${NUM_GPUS}" \
                -v "${ABS_PROJECT}:${ABS_PROJECT}" \
                -v "${ABS_UPLOADS}:${ABS_UPLOADS}:ro" \
                -v "${REF_DIR}:${REF_DIR}:ro" \
                "$IMAGE" "${PB_ARGS[@]}"
            ;;
        apptainer)
            IMG_REF="$IMAGE"
            if [[ "$IMG_REF" != *.sif && "$IMG_REF" != *"://"* ]]; then
                IMG_REF="docker://${IMG_REF}"
            fi
            apptainer exec --nv \
                -B "${ABS_PROJECT}:${ABS_PROJECT},${ABS_UPLOADS}:${ABS_UPLOADS},${REF_DIR}:${REF_DIR}" \
                "$IMG_REF" "${PB_ARGS[@]}"
            ;;
        *)
            echo "[ERROR] Unsupported Parabricks runtime: $RUNTIME" >&2
            exit 1
            ;;
    esac
done
