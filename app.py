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
    root.geometry("880x580")
    FunkanuxApp(root, ajustes, base_dir)
    root.mainloop()


if __name__ == "__main__":
    main()
