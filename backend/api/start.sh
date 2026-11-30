#!/bin/bash

cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD:$PYTHONPATH"

uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --reload