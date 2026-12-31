#!/bin/bash
set -euo pipefail

ROOT="${1:?Usage: select_dir.sh <mitogex-root> <threads> <input-dir>}"
INPUT_DIR="${3:?Usage: select_dir.sh <mitogex-root> <threads> <input-dir>}"
INPUT_DIR="${INPUT_DIR%/}"

# Check if the directory exists, and if not, create it
if [ ! -d "$ROOT/Software/file_log" ]; then
  mkdir -p "$ROOT/Software/file_log"
  echo "Directory $ROOT/Software/file_log created."
fi

# Check and remove log files only if they exist
if [ -f "$ROOT/Software/file_log/file_log.txt" ]; then
  rm -f "$ROOT/Software/file_log/file_log.txt"
fi

if [ -f "$ROOT/Software/file_log/all_file_log.txt" ]; then
  rm -f "$ROOT/Software/file_log/all_file_log.txt"
fi

if [ -f "$ROOT/Software/file_log/file_log_R1.txt" ]; then
  rm -f "$ROOT/Software/file_log/file_log_R1.txt"
fi

if [ -f "$ROOT/Software/file_log/file_log_R2.txt" ]; then
  rm -f "$ROOT/Software/file_log/file_log_R2.txt"
fi

for file in "$INPUT_DIR"/*; do
  # Check if it's a regular file (not a directory or special file)
  if [[ ! -f "$file" ]]; then
    continue
  fi
  case "$file" in
    *.fastq.gz | *.fastq | *.fq.gz | *.fq | *.bam)
      echo "$file" >> "$ROOT/Software/file_log/all_file_log.txt"
      ;;
    *)
      echo "Not a valid file type: $file"
      ;;
  esac
  # Only the _1 or _2 right before the extension is a read number. patient_10_2.fastq.gz is read 2.
  case "$file" in
    *_1.fastq.gz | *_1.fastq | *_1.fq.gz | *_1.fq)
      echo "$file" >> "$ROOT/Software/file_log/file_log.txt"
      echo "$file" >> "$ROOT/Software/file_log/file_log_R1.txt"
      ;;
    *_2.fastq.gz | *_2.fastq | *_2.fq.gz | *_2.fq)
      echo "$file" >> "$ROOT/Software/file_log/file_log_R2.txt"
      ;;
  esac
done
