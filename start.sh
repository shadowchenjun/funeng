#!/bin/sh
set -eu
exec python -m uvicorn app_entry:app --host 0.0.0.0 --port 8080 --timeout-keep-alive 75
