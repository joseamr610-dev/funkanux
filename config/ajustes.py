from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "funkanux" / "config.json"


@dataclass
class Ajustes:
    escala: float = 1.2
    tema_oscuro: bool = True
    dpi_escaner: int = 300
    modo_escaner: str = "Color"
    carpeta_salida: str = str(Path.home() / "Documentos" / "FunkanuxSalida")
    arg_modulos: str = ""


def cargar_ajustes() -> Ajustes:
    if not CONFIG_PATH.exists():
        return Ajustes()
    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    base = Ajustes()
    for campo, valor in data.items():
        if hasattr(base, campo):
            setattr(base, campo, valor)
    return base


def guardar_ajustes(ajustes: Ajustes) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps(asdict(ajustes), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
