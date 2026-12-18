from __future__ import annotations

import importlib.util
import shutil
import subprocess
from pathlib import Path

FORMATOS_DOCUMENTO = {"pdf", "docx", "odt", "xlsx", "ods", "pptx", "odp", "txt", "csv", "html"}
FORMATOS_IMAGEN = {"jpg", "jpeg", "png", "webp"}
FORMATOS_TODOS = ["pdf", "docx", "odt", "xlsx", "ods", "pptx", "odp", "txt", "csv", "jpg", "png", "webp"]

DESTINOS_POR_ORIGEN: dict[str, list[str]] = {
    ".pdf": ["docx", "txt"],
    ".odt": ["pdf", "docx", "odt", "txt"],
    ".doc": ["pdf", "docx", "odt", "txt"],
    ".docx": ["pdf", "docx", "odt", "txt"],
    ".txt": ["pdf", "docx", "odt", "txt"],
    ".csv": ["pdf", "xlsx", "ods", "csv"],
    ".ods": ["pdf", "xlsx", "ods", "csv"],
    ".xls": ["pdf", "xlsx", "ods", "csv"],
    ".xlsx": ["pdf", "xlsx", "ods", "csv"],
    ".odp": ["pdf", "pptx", "odp"],
    ".ppt": ["pdf", "pptx", "odp"],
    ".pptx": ["pdf", "pptx", "odp"],
    ".png": ["jpg", "png", "webp", "pdf"],
    ".jpg": ["jpg", "png", "webp", "pdf"],
    ".jpeg": ["jpg", "png", "webp", "pdf"],
    ".webp": ["jpg", "png", "webp", "pdf"],
}


def formatos_destino_para(origen: Path) -> list[str]:
    ext = origen.suffix.lower()
    return DESTINOS_POR_ORIGEN.get(ext, FORMATOS_TODOS)


def validar_conversion(origen: Path, formato: str) -> tuple[bool, str]:
    ext = origen.suffix.lower()
    fmt = formato.lstrip(".").lower()
    permitidos = DESTINOS_POR_ORIGEN.get(ext)
    if permitidos and fmt not in permitidos:
        return False, f"No se admite convertir {ext or 'archivo'} a .{fmt} con este motor."
    return True, ""


def siguiente_ruta_conversion(carpeta: Path, base_nombre: str, ext: str) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    limpia_ext = ext.lstrip(".").lower()
    candidato = carpeta / f"{base_nombre}.{limpia_ext}"
    if not candidato.exists():
        return candidato
    idx = 1
    while True:
        alternativa = carpeta / f"{base_nombre}_{idx:03d}.{limpia_ext}"
        if not alternativa.exists():
            return alternativa
        idx += 1


def _extraer_texto_pdf_python(origen: Path) -> tuple[bool, list[str], str]:
    if importlib.util.find_spec("pypdf") is None:
        return False, [], "Falta 'pypdf' en el entorno de Funkanux."
    try:
        from pypdf import PdfReader  # type: ignore[import-not-found]

        reader = PdfReader(str(origen))
        paginas = [(page.extract_text() or "") for page in reader.pages]
        return True, paginas, ""
    except Exception as exc:
        return False, [], f"Error leyendo PDF con pypdf: {exc}"


def _pdf_a_docx(origen: Path, destino_dir: Path) -> tuple[bool, Path | None, str]:
    destino = siguiente_ruta_conversion(destino_dir, origen.stem, "docx")
    errores: list[str] = []

    if importlib.util.find_spec("pdf2docx") is not None:
        try:
            from pdf2docx import Converter  # type: ignore[import-not-found]

            convertidor = Converter(str(origen))
            try:
                convertidor.convert(str(destino))
            finally:
                convertidor.close()
            if destino.exists() and destino.stat().st_size > 0:
                return True, destino, f"Convertido PDF a DOCX en {destino}"
            errores.append("pdf2docx no generó contenido.")
        except Exception as exc:
            errores.append(f"pdf2docx: {exc}")
    else:
        errores.append("pdf2docx no instalado.")

    ok_txt, paginas, err_txt = _extraer_texto_pdf_python(origen)
    if not ok_txt:
        return False, None, f"No se pudo convertir PDF a DOCX ({'; '.join(errores + [err_txt])})."

    texto_total = "\n".join(p.strip() for p in paginas if p.strip())
    if not texto_total:
        return False, None, "El PDF no tiene texto extraíble (parece escaneado)."

    if importlib.util.find_spec("docx") is None:
        return False, None, "Falta 'python-docx' en el entorno de Funkanux."

    try:
        from docx import Document  # type: ignore[import-not-found]

        doc = Document()
        for i, pagina in enumerate(paginas):
            lineas = [ln.strip() for ln in pagina.splitlines() if ln.strip()]
            for ln in lineas:
                doc.add_paragraph(ln)
            if i < len(paginas) - 1 and lineas:
                doc.add_page_break()
        doc.save(str(destino))
        return True, destino, f"Convertido PDF a DOCX (texto) en {destino}"
    except Exception as exc:
        return False, None, f"Error escribiendo DOCX: {exc}"


def _pdf_a_txt(origen: Path, destino_dir: Path) -> tuple[bool, Path | None, str]:
    ok_txt, paginas, err_txt = _extraer_texto_pdf_python(origen)
    if not ok_txt:
        return False, None, err_txt
    texto = "\n\n---\n\n".join(p.strip() for p in paginas if p.strip())
    if not texto:
        return False, None, "El PDF no tiene texto extraíble."
    destino = siguiente_ruta_conversion(destino_dir, origen.stem, "txt")
    destino.write_text(texto, encoding="utf-8")
    return True, destino, f"Texto guardado en {destino}"


def convertir_documento(origen: Path, destino_dir: Path, formato: str) -> tuple[bool, Path | None, str]:
    if not origen.exists():
        return False, None, f"No existe el archivo: {origen}"

    fmt = formato.lstrip(".").lower()
    ok_val, msg_val = validar_conversion(origen, fmt)
    if not ok_val:
        return False, None, msg_val

    if origen.suffix.lower() == ".pdf":
        if fmt == "docx":
            return _pdf_a_docx(origen, destino_dir)
        if fmt == "txt":
            return _pdf_a_txt(origen, destino_dir)

    if not shutil.which("soffice"):
        return False, None, "No se encontró 'soffice' (LibreOffice)."

    destino_dir.mkdir(parents=True, exist_ok=True)
    antes = {p.resolve() for p in destino_dir.iterdir() if p.is_file()}

    cmd = [
        "soffice",
        "--headless",
        "--convert-to",
        fmt,
        "--outdir",
        str(destino_dir),
        str(origen),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout).strip() or "Error al convertir documento."
        return False, None, msg

    candidato_directo = destino_dir / f"{origen.stem}.{fmt}"
    if candidato_directo.exists():
        return True, candidato_directo, f"Convertido a {fmt} en {candidato_directo}"

    nuevos = [
        p
        for p in destino_dir.iterdir()
        if p.is_file() and p.resolve() not in antes and p.suffix.lower() == f".{fmt}"
    ]
    if nuevos:
        reciente = max(nuevos, key=lambda p: p.stat().st_mtime)
        return True, reciente, f"Convertido a {fmt} en {reciente}"

    return True, destino_dir, f"Convertido a {fmt} en {destino_dir}"


def convertir_imagen(origen: Path, destino: Path) -> tuple[bool, Path | None, str]:
    if not origen.exists():
        return False, None, f"No existe la imagen: {origen}"

    destino.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("magick"):
        cmd = ["magick", str(origen), str(destino)]
    elif shutil.which("convert"):
        cmd = ["convert", str(origen), str(destino)]
    elif shutil.which("ffmpeg"):
        cmd = ["ffmpeg", "-y", "-i", str(origen), str(destino)]
    else:
        return False, None, "No se encontró 'magick', 'convert' ni 'ffmpeg'."

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout).strip() or "Error al convertir imagen."
        return False, None, msg
    return True, destino, f"Imagen guardada en {destino}"