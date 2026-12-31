#!/bin/bash
set -euo pipefail
shopt -s nullglob

base_dir="$1"
project_title="${4:-MitoGEx}"

cd "$base_dir"

mkdir -p "$base_dir/Results/Phylogenetic"

# Safely count the number of FASTA files in Haplogroup directory
num_fasta_files=$(find "$base_dir/Results/Haplogroup" -maxdepth 1 -type f -name "*.fasta" 2>/dev/null | wc -l)

if [ "$num_fasta_files" -lt 3 ]; then
    echo "Info: At least 3 FASTA files are required for phylogenetic analysis, but only $num_fasta_files were found."
    exit 0
fi

# Concatenate all .fasta files into one file
cat "$base_dir/Results/Haplogroup"/*.fasta > "$base_dir/Results/Phylogenetic/${project_title}.fasta"

# Run IQ-TREE2 for phylogenetic analysis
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
        else
            echo "Warning: Conda profile script not found; skipping ete3 tree image rendering."
        fi
    else
        echo "Warning: Conda not found; skipping ete3 tree image rendering."
    fi

    for FILE in "$base_dir/Results/Phylogenetic"/*.fasta.contree; do
        BASENAME=$(basename -- "$FILE" .fasta.contree)
        bash "$base_dir/Software/scripts/Web/web_tree.sh" "$base_dir" "$BASENAME" "$FILE" > "$base_dir/Results/Phylogenetic/tree.html"
    done
else
    echo "Error: IQ-TREE output file ($contree_path) not found. Skipping further steps."
    exit 0
fi
