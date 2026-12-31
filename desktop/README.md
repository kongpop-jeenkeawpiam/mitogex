# MitoGEx desktop app

The desktop app runs the whole analysis on your own computer. Tools, input files and results stay there. It needs no MitoGEx server, and reports leave the computer only when you choose **Share online**.

It runs on Linux (tested on Ubuntu 22.04) and on Windows 11 through WSLg. Plan for 4 CPU cores, 8 GB of memory and at least 15 GB of disk space.

## Install

You need Miniconda or Anaconda, a Java runtime (17 or later), and an internet connection for this step only.

1. Get ANNOVAR from its [registration page](https://www.openbioinformatics.org/annovar/annovar_download_form.php) and put `annovar.latest.tar.gz` in `Software/`.
2. Download MitImpact 3.1.3 from [mitimpact.mcb2lab.org](https://mitimpact.mcb2lab.org/), convert it, and put the result in `Software/annovar/humandb/`:
   ```bash
   bash mitimpact_format.sh mitimpact_original.txt > hg38_MitImpact313.txt
   ```
3. From the repository folder, install the tools, reference genomes and JavaFX:
   ```bash
   source install.sh
   ```

## Start

```bash
bash desktop/run.sh
```

1. **New analysis**: choose or drop a folder, check the samples it found, then start with recommended settings or choose steps and settings.
2. The run appears on the left as a line with one stop per step. Select it to read the tool output. The full log is in `Logs/`.
3. Select a sample for its variants and quality reports, or **All samples** for cohort reports.

After updating MitoGEx, choose **File > Rebuild report pages** to give results from earlier runs the current pages. Report pages open without a network connection and can be sent as single files.

## Docker

Put `annovar.latest.tar.gz` and `hg38_MitImpact313.txt` in the repository folder, then:

```bash
./desktop/docker-setup.sh
./desktop/run-gui-x11.sh
```

`desktop/docker-compose.yml` is separate from the `docker-compose.yml` of the web platform.

## Share online

Set these before starting the app:

```bash
export MITOGEX_UPLOAD_URL="https://mitogex.com/upload.php"
export MITOGEX_UPLOAD_TOKEN="<your upload token>"
```

## Automatic updates

Off by default. To opt in:

```bash
export MITOGEX_ENABLE_AUTO_UPDATE=true
export MITOGEX_UPDATE_JAR_SHA256="<expected jar sha256>"
export MITOGEX_UPDATE_SCRIPTS_SHA256="<expected scripts.zip sha256>"
```

## Build from source

```bash
cd desktop
mvn package
cp target/mitogex-1.0.0.jar MitoGEx-1.0.jar
```

`Software/scripts` is a link to `scripts/`, the folder the web platform uses too. The report pages need all of `scripts/Web`, including `assets/`, `report_lib.sh` and `variants.awk`.
