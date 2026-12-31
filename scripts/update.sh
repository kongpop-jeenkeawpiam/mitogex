#!/bin/bash

# Configuration
Path_Program=$1
[ -d "$1/desktop" ] && Path_Program="$1/desktop"
APP_NAME="MitoGEx-1.0.jar"                   # Name of your JAR file
UPDATE_URL="https://www.mitogex.com/java/MitoGEx-1.0.jar" # URL for the updated JAR
VERSIONS_URL="https://www.mitogex.com/versions.txt"     # URL for the unified versions file
DB_BASE_URL="https://www.mitogex.com/database/annovar/"  # Base URL for the database directory
SCRIPTS_ZIP_URL="https://www.mitogex.com/scripts/scripts.zip" # URL for the updated scripts.zip
LOCAL_VERSIONS_FILE="$1/local_versions.txt"           # Unified local version file
LOCAL_DB_DIR="$1/Software/annovar/humandb"            # Directory containing database files
TEMP_DB_DIR="$1/Software/annovar/temp_humandb"        # Temporary directory for new database files
LOG_FILE="$1/update.log"                              # Log file for the update process
SCRIPTS_DIR="$1/Software/scripts"                     # Directory containing scripts
APP_SHA256="${MITOGEX_UPDATE_JAR_SHA256:-}"
SCRIPTS_SHA256="${MITOGEX_UPDATE_SCRIPTS_SHA256:-}"

# Logging function
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a $LOG_FILE
}

verify_checksum() {
    local file="$1"
    local expected="$2"
    local label="$3"

    if [ -z "$expected" ]; then
        log "Missing checksum for $label. Set MITOGEX_UPDATE_JAR_SHA256 or MITOGEX_UPDATE_SCRIPTS_SHA256 before updating."
        exit 6
    fi

    if ! echo "$expected  $file" | sha256sum -c - >/dev/null 2>&1; then
        log "Checksum verification failed for $label. Refusing to apply update."
        exit 7
    fi
    log "Checksum verified for $label."
}

# Initialize local versions file if it doesn't exist
if [ ! -f "$LOCAL_VERSIONS_FILE" ]; then
    echo "APP_VERSION=1.0" > "$LOCAL_VERSIONS_FILE"
    echo "MitImpact=313" >> "$LOCAL_VERSIONS_FILE"
    echo "SCRIPTS_VERSION=1.0" >> "$LOCAL_VERSIONS_FILE"  # Add scripts version tracking
    log "Initialized local versions file with APP_VERSION=1.0.0, MitImpact_VERSION=313, and SCRIPTS_VERSION=1.0."
fi

# Read local versions
LOCAL_APP_VERSION=$(grep 'APP_VERSION' "$LOCAL_VERSIONS_FILE" | cut -d '=' -f2)
LOCAL_DB_VERSION=$(grep 'MitImpact' "$LOCAL_VERSIONS_FILE" | cut -d '=' -f2)
LOCAL_SCRIPTS_VERSION=$(grep 'SCRIPTS_VERSION' "$LOCAL_VERSIONS_FILE" | cut -d '=' -f2)

# Step 1: Fetch latest versions from server
log "Fetching latest versions from server..."
LATEST_VERSIONS=$(curl -s $VERSIONS_URL)
LATEST_APP_VERSION=$(echo "$LATEST_VERSIONS" | grep 'APP_VERSION' | cut -d '=' -f2)
LATEST_DB_VERSION=$(echo "$LATEST_VERSIONS" | grep 'MitImpact' | cut -d '=' -f2)
LATEST_SCRIPTS_VERSION=$(echo "$LATEST_VERSIONS" | grep 'SCRIPTS_VERSION' | cut -d '=' -f2)

# Step 2: Check for application updates
log "Checking for application updates..."
if [ "$LATEST_APP_VERSION" != "$LOCAL_APP_VERSION" ]; then
    log "Application update available: $LATEST_APP_VERSION. Current version: $LOCAL_APP_VERSION."
    log "Downloading application update..."
    curl -o "$Path_Program/MitoGEx-1.0.jar" $UPDATE_URL
    if [ $? -ne 0 ]; then
        log "Failed to download the application update. Exiting."
        exit 2
    fi
    verify_checksum "$Path_Program/MitoGEx-1.0.jar" "$APP_SHA256" "application update"

    log "Stopping the current application..."
    pkill -f "java -jar $APP_NAME"
    sleep 2

    log "Replacing the old application with the new version..."
    mv -f "$Path_Program/MitoGEx-1.0.jar" "$Path_Program/$APP_NAME"

    log "Updating local APP_VERSION to $LATEST_APP_VERSION."
    sed -i "s/^APP_VERSION=.*/APP_VERSION=$LATEST_APP_VERSION/" "$LOCAL_VERSIONS_FILE"

    log "Application update to version $LATEST_APP_VERSION completed successfully."
else
    log "Application is up to date."
fi

# Step 3: Check for database updates 
log "Checking for database updates..."
if [ "$LATEST_DB_VERSION" != "$LOCAL_DB_VERSION" ]; then
    log "NOTICE: A new version of MitImpact ($LATEST_DB_VERSION) is available."
    log "Due to licensing restrictions, please update it manually:"
    log "1. Download raw data from: https://mitimpact.css-mendel.it/"
    log "2. Run: bash scripts/mitimpact_format.sh <raw_file> > hg38_MitImpact${LATEST_DB_VERSION}.txt"
    log "3. Move the file to: $LOCAL_DB_DIR"
    
   
else
    log "Database version is up to date."
fi

# Step 4: Check for script updates
log "Checking for script updates..."
if [ -L "$SCRIPTS_DIR" ]; then
    log "Scripts come from this repository. Update them with git."
    exit 0
fi
if [ "$LATEST_SCRIPTS_VERSION" != "$LOCAL_SCRIPTS_VERSION" ]; then
    log "Script update available: $LATEST_SCRIPTS_VERSION. Current version: $LOCAL_SCRIPTS_VERSION."
    log "Downloading script update..."

    # Download the updated scripts.zip
    curl -o "$SCRIPTS_DIR/scripts.zip" $SCRIPTS_ZIP_URL
    if [ $? -ne 0 ]; then
        log "Failed to download scripts.zip. Exiting."
        exit 4
    fi
    verify_checksum "$SCRIPTS_DIR/scripts.zip" "$SCRIPTS_SHA256" "scripts update"

    log "Unzipping the new scripts..."
    unzip -o "$SCRIPTS_DIR/scripts.zip" -d "$SCRIPTS_DIR/"
    if [ $? -ne 0 ]; then
        log "Failed to unzip the scripts. Exiting."
        exit 5
    fi

    log "Setting executable permissions on scripts..."
    chmod +x "$SCRIPTS_DIR"/*.sh

    # Update the local version file
    log "Updating local SCRIPTS_VERSION to $LATEST_SCRIPTS_VERSION."
    sed -i "s/^SCRIPTS_VERSION=.*/SCRIPTS_VERSION=$LATEST_SCRIPTS_VERSION/" "$LOCAL_VERSIONS_FILE"

    log "Script update to version $LATEST_SCRIPTS_VERSION completed successfully."
else
    log "Scripts are up to date."
fi

log "Update process completed."
exit 0
