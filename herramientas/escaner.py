from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def detectar_escaneres() -> tuple[bool, str]:
    if not shutil.which("scanimage"):
        return False, "No se encontró 'scanimage' (instala sane-backends)."
    proc = subprocess.run(["scanimage", "-L"], capture_output=True, text=True, timeout=30)
    salida = (proc.stdout or proc.stderr).strip()
    return proc.returncode == 0, salida or "Sin dispositivos detectados."


def siguiente_ruta_incremental(carpeta: Path, prefijo: str = "escaneo", ext: str = "png") -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    idx = 1
    while True:
        candidato = carpeta / f"{prefijo}_{idx:03d}.{ext.lstrip('.')}"
        if not candidato.exists():
            return candidato
        idx += 1


def escanear_documento(
    dispositivo: str,
    salida_archivo: Path,
    dpi: int = 300,
    modo: str = "Color",
) -> tuple[bool, str]:
    if not shutil.which("scanimage"):
        return False, "No se encontró 'scanimage'."
    modo_sane = "Gray" if modo.lower().startswith("blanco") else "Color"
    cmd = ["scanimage"]
    if dispositivo:
        cmd.extend(["-d", dispositivo])
    cmd.extend(["--resolution", str(dpi), "--mode", modo_sane, "--format=png"])
    salida_archivo.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(cmd, capture_output=True, timeout=180)
    if proc.returncode != 0:
        return False, proc.stderr.decode("utf-8", errors="replace").strip() or "Error al escanear."
    salida_archivo.write_bytes(proc.stdout)
    return True, f"Guardado en {salida_archivo}"
