from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
from pathlib import Path


def listar_discos() -> tuple[bool, str]:
    if shutil.which("lsblk"):
        proc = subprocess.run(
            ["lsblk", "-o", "NAME,SIZE,FSTYPE,MOUNTPOINT,MODEL"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return True, proc.stdout.strip()
    proc_df = subprocess.run(["df", "-h"], capture_output=True, text=True, timeout=20)
    return proc_df.returncode == 0, (proc_df.stdout or proc_df.stderr).strip()


def prueba_lectura_escritura(mb: int = 64) -> tuple[bool, str]:
    mb = max(1, min(mb, 2048))
    tamano = mb * 1024 * 1024
    bloque = b"\0" * (1024 * 1024)
    with tempfile.TemporaryDirectory(prefix="funkanux_io_") as tmp:
        archivo = Path(tmp) / "prueba.bin"
        t0 = time.perf_counter()
        with archivo.open("wb") as f:
            for _ in range(mb):
                f.write(bloque)
            f.flush()
        t_write = max(time.perf_counter() - t0, 1e-6)

        t1 = time.perf_counter()
        leido = 0
        with archivo.open("rb") as f:
            while chunk := f.read(1024 * 1024):
                leido += len(chunk)
        t_read = max(time.perf_counter() - t1, 1e-6)

    w_mbs = (tamano / (1024 * 1024)) / t_write
    r_mbs = (leido / (1024 * 1024)) / t_read
    return True, f"Prueba {mb} MB -> Escritura: {w_mbs:.1f} MB/s | Lectura: {r_mbs:.1f} MB/s"
