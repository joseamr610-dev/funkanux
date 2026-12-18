from __future__ import annotations

import tkinter as tk
from pathlib import Path

from config.ajustes import cargar_ajustes
from ui.ventana import FunkanuxApp


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    ajustes = cargar_ajustes()
    root = tk.Tk()
    root.title("Funkanux")

    ancho_pantalla = root.winfo_screenwidth()
    alto_pantalla = root.winfo_screenheight()
    ancho = min(1120, max(960, int(ancho_pantalla * 0.72)))
    alto = min(760, max(640, int(alto_pantalla * 0.76)))
    pos_x = max(0, (ancho_pantalla - ancho) // 2)
    pos_y = max(0, (alto_pantalla - alto) // 2)

    root.geometry(f"{ancho}x{alto}+{pos_x}+{pos_y}")
    root.minsize(920, 620)

    FunkanuxApp(root, ajustes, base_dir)
    root.mainloop()


if __name__ == "__main__":
    main()