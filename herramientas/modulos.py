from __future__ import annotations

import shlex
import subprocess
from pathlib import Path


def listar_scripts(carpeta_modulos: Path) -> list[Path]:
    if not carpeta_modulos.exists():
        return []
    return sorted(carpeta_modulos.glob("*.sh"))


def ejecutar_script(script: Path, args_texto: str = "") -> tuple[bool, str]:
    if not script.exists():
        return False, f"No existe el script: {script}"
    cmd = ["bash", str(script)]
    if args_texto.strip():
        cmd.extend(shlex.split(args_texto))
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    salida = (proc.stdout + ("\n" + proc.stderr if proc.stderr else "")).strip()
    return proc.returncode == 0, salida or f"Finalizado con código {proc.returncode}"
