#!/bin/bash

# Hook triggered after file save
# Check if saved file is in backend/checks or backend/extract

FILE_PATH="$1"
WORKSPACE_ROOT="/home/dell/Documents/Coding/Clausenstein"

# Extract relative path from workspace root
REL_PATH="${FILE_PATH#$WORKSPACE_ROOT/}"

# Check if file is in backend/checks or backend/extract
if [[ "$REL_PATH" == backend/checks/* ]] || [[ "$REL_PATH" == backend/extract/* ]]; then
    if [[ -f "$FILE_PATH" ]]; then
        echo "Hook: Running pytest for backend changes..."
        cd "$WORKSPACE_ROOT" && python3 -m pytest tests/ -v --tb=short
    fi
fi