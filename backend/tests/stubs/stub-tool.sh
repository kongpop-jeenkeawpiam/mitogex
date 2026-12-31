#!/bin/bash
# Stands in for every analysis tool. test_pipeline_scripts.py installs it as bwa, java, fastp and so on.
# Records each call in $CALLS and writes the small files the next step looks for.
tool=$(basename "$0")
echo "$tool $*" >> "$CALLS"

# Prints the argument that follows option $1.
after() {
    local want="$1" previous=""
    shift
    for argument in "$@"; do
        [ "$previous" = "$want" ] && echo "$argument"
        previous="$argument"
    done
}

case "$tool" in
    fastp)
        # The real tool records its command line in the JSON report, unescaped and with a trailing space.
        touch "$(after -o "$@")" "$(after -O "$@")"
        printf '{\n\t"command": "fastp %s "\n}\n' "$*" > "$(after --json "$@")"
        ;;
    samtools)
        [ "$1" = index ] && touch "${!#}.bai"
        ;;
    java)
        for argument in "$@"; do
            [[ "$argument" == O=* ]] && touch "${argument#O=}"
        done
        if [[ "$*" == *" run "* ]]; then
            # Cromwell: one output folder per run, and a metadata file that says where things are.
            bam=$(sed -n 's/.*input_bam_or_cram": "\(.*\)".*/\1/p' "$(after --inputs "$@")")
            [ -f "$bam" ] || { echo "missing BAM: $bam" >&2; exit 1; }
            out="$PWD/cromwell-executions"
            mkdir -p "$out" "$PWD/cromwell-workflow-logs"
            touch "$out/split.vcf" "$out/$(basename "$bam" .bam).realigned.bam"
            printf '%s\n' "MitochondriaPipeline.split_vcf=$out/split.vcf" \
                "MitochondriaPipeline.split_vcf_index=$out/split.vcf" \
                "MitochondriaPipeline.mt_aligned_bam=$out/$(basename "$bam" .bam).realigned.bam" > "$(after -m "$@")"
        fi
        ;;
    pbrun)
        touch "$(after --out-bam "$@")" "$(after --out-bam "$@").bai"
        ;;
    jq)
        key=$(sed 's/.*\["\(.*\)"\].*/\1/' <<< "$2")
        sed -n "s|^$key=||p" "$3"
        ;;
    perl)
        [[ "$1" == *table_annovar.pl ]] && touch "$(after -out "$@").hg38_multianno.txt"
        ;;
    python)
        [[ "$2" == *_multianno.txt ]] && touch "${2%.txt}_clean.txt"
        ;;
    haplogrep3)
        for argument in "$@"; do
            [[ "$argument" == --output=* ]] && output="${argument#--output=}"
        done
        echo haplogroup > "$output"
        echo ">$(basename "$output" .txt)" > "${output%.txt}.fasta"
        ;;
esac
exit 0
