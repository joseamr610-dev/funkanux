#!/usr/bin/env bash
set -euo pipefail
echo "Diagnostico Funkanux para: ${1:-.}"
command -v scanimage >/dev/null 2>&1 && echo "  [OK] scanimage disponible" || echo "  [FALTA] scanimage"
command -v gcc >/dev/null 2>&1 && echo "  [OK] gcc disponible" || echo "  [FALTA] gcc"
