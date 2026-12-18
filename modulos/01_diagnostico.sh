#!/usr/bin/env bash
set -euo pipefail

echo "=== Diagnóstico Funkanux ==="
echo "Host: $(hostname)"
echo "Kernel: $(uname -r)"
echo "Argumentos: $*"
for tool in scanimage soffice magick convert ffmpeg lsblk; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "[OK] $tool -> $(command -v "$tool")"
  else
    echo "[--] $tool no instalado"
  fi
done
