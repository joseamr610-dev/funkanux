from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class DispositivoEscaner:
    etiqueta: str
    device_id: str


_LINE_RE = re.compile(r"^device\s+`([^']+)'\s+is\s+(.+)$")


def listar_dispositivos_escaner() -> tuple[bool, list[DispositivoEscaner], str]:
    if not shutil.which("scanimage"):
        return False, [], "No se encontró 'scanimage' (instala sane-backends)."

    proc = subprocess.run(["scanimage", "-L"], capture_output=True, text=True, timeout=30)
    raw = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")

    dispositivos: list[DispositivoEscaner] = []
    for linea in raw.splitlines():
        linea_limpia = linea.strip()
        match = _LINE_RE.match(linea_limpia)
        if not match:
            continue
        dev_id, modelo = match.group(1).strip(), match.group(2).strip()
        if dev_id.startswith("v4l:"):
            continue
        modelo_limpio = re.sub(r"^a\s+", "", modelo, flags=re.IGNORECASE).strip()
        dispositivos.append(DispositivoEscaner(etiqueta=modelo_limpio, device_id=dev_id))

    if dispositivos:
        return True, dispositivos, f"Se detectaron {len(dispositivos)} escáner(es)."
    return proc.returncode == 0, [], (raw.strip() or "No se detectaron escáneres.")


def detectar_escaneres() -> tuple[bool, str]:
    ok, dispositivos, msg = listar_dispositivos_escaner()
    if not dispositivos:
        return ok, msg
    resumen = ", ".join(f"{d.etiqueta} [{d.device_id}]" for d in dispositivos)
    return True, resumen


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
    if not proc.stdout:
        return False, "scanimage no devolvió datos de imagen."
    salida_archivo.write_bytes(proc.stdout)
    return True, f"Guardado en {salida_archivo}"


def abrir_en_sistema(ruta: Path) -> tuple[bool, str]:
    if not shutil.which("xdg-open"):
        return False, "No se encontró 'xdg-open'."
    objetivo = ruta if ruta.is_dir() else ruta.parent
    objetivo.mkdir(parents=True, exist_ok=True)
    if not ruta.exists():
        return False, f"No existe la ruta: {ruta}"
    subprocess.Popen(["xdg-open", str(ruta)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True, f"Abriendo {ruta}"