from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def convertir_documento(origen: Path, destino_dir: Path, formato: str) -> tuple[bool, str]:
    if not shutil.which("soffice"):
        return False, "No se encontró 'soffice' (LibreOffice)."
    if not origen.exists():
        return False, f"No existe el archivo: {origen}"
    destino_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        "soffice",
        "--headless",
        "--convert-to",
        formato.lstrip("."),
        "--outdir",
        str(destino_dir),
        str(origen),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout).strip() or "Error al convertir documento."
    return True, f"Convertido a {formato} en {destino_dir}"


def convertir_imagen(origen: Path, destino: Path) -> tuple[bool, str]:
    if not origen.exists():
        return False, f"No existe la imagen: {origen}"
    destino.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("magick"):
        cmd = ["magick", str(origen), str(destino)]
    elif shutil.which("convert"):
        cmd = ["convert", str(origen), str(destino)]
    elif shutil.which("ffmpeg"):
        cmd = ["ffmpeg", "-y", "-i", str(origen), str(destino)]
    else:
        return False, "No se encontró 'magick', 'convert' ni 'ffmpeg'."
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout).strip() or "Error al convertir imagen."
    return True, f"Imagen guardada en {destino}"
