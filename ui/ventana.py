from __future__ import annotations

import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from config.ajustes import Ajustes, guardar_ajustes
from herramientas import conversor, discos, escaner, modulos


class FunkanuxApp(ttk.Frame):
    def __init__(self, master: tk.Tk, ajustes: Ajustes, base_dir: Path) -> None:
        super().__init__(master, padding=10)
        self.ajustes = ajustes
        self.base_dir = base_dir
        self._dispositivos: list[escaner.DispositivoEscaner] = []
        self.ultimo_escaneo: Path | None = None
        self.ultimo_convertido: Path | None = None
        self.pack(fill="both", expand=True)

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)

        tab_escaner = ttk.Frame(notebook, padding=12)
        tab_modulos = ttk.Frame(notebook, padding=12)
        tab_discos = ttk.Frame(notebook, padding=12)
        tab_conversor = ttk.Frame(notebook, padding=12)
        tab_settings = ttk.Frame(notebook, padding=12)

        notebook.add(tab_escaner, text="Escaner")
        notebook.add(tab_modulos, text="Modulos")
        notebook.add(tab_discos, text="Discos")
        notebook.add(tab_conversor, text="Conversor")
        notebook.add(tab_settings, text="Settings")

        self._build_escaner(tab_escaner)
        self._build_modulos(tab_modulos)
        self._build_discos(tab_discos)
        self._build_conversor(tab_conversor)
        self._build_settings(tab_settings)

        barra = ttk.Frame(self)
        barra.pack(fill="x", pady=(10, 2))
        ttk.Label(barra, text="Salida y estado").pack(side="left")
        ttk.Button(barra, text="Limpiar", command=self._limpiar_salida).pack(side="right")

        self.salida = tk.Text(self, height=9, wrap="word")
        self.salida.pack(fill="both", expand=False)

    def log(self, texto: str) -> None:
        def _append() -> None:
            self.salida.insert("end", texto.rstrip() + "\n")
            self.salida.see("end")

        self.after(0, _append)

    def _limpiar_salida(self) -> None:
        self.salida.delete("1.0", "end")

    def _run_bg(self, fn) -> None:
        threading.Thread(target=fn, daemon=True).start()

    def _ocultar_dotfiles_tk(self) -> None:
        try:
            self.tk.call("set", "::tk::dialog::file::showHiddenVar", 0)
        except tk.TclError:
            pass

    def _pedir_archivo(self, inicial: Path, filetypes: list[tuple[str, str]]) -> str:
        if shutil.which("zenity"):
            filtros_zenity = [
                "--file-filter=Documentos e imágenes | *.pdf *.doc *.docx *.odt *.xls *.xlsx *.ods *.ppt *.pptx *.odp *.txt *.csv *.png *.jpg *.jpeg *.webp",
                "--file-filter=Documentos (LibreOffice) | *.doc *.docx *.odt *.xls *.xlsx *.ods *.ppt *.pptx *.odp *.txt *.csv",
                "--file-filter=Imágenes | *.png *.jpg *.jpeg *.webp",
                "--file-filter=Todos los archivos | *",
            ]
            cmd = ["zenity", "--file-selection", f"--filename={inicial}/", *filtros_zenity]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                if proc.returncode == 0:
                    return proc.stdout.strip()
                return ""
            except Exception:
                pass

        self._ocultar_dotfiles_tk()
        return filedialog.askopenfilename(initialdir=str(inicial), filetypes=filetypes)

    def _pedir_carpeta(self, inicial: Path) -> str:
        if shutil.which("zenity"):
            cmd = ["zenity", "--file-selection", "--directory", f"--filename={inicial}/"]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                if proc.returncode == 0:
                    return proc.stdout.strip()
                return ""
            except Exception:
                pass

        self._ocultar_dotfiles_tk()
        return filedialog.askdirectory(initialdir=str(inicial))

    def _carpeta_escaneo_activa(self) -> Path:
        if self.usar_otra_carpeta_var.get():
            custom = self.otra_carpeta_var.get().strip()
            if custom:
                return Path(custom).expanduser()
        return Path(self.ajustes.carpeta_salida).expanduser()

    def _carpeta_conversion_activa(self) -> Path:
        if self.usar_otra_carpeta_conv_var.get():
            custom = self.otra_carpeta_conv_var.get().strip()
            if custom:
                return Path(custom).expanduser()
        return Path(self.ajustes.carpeta_salida).expanduser()

    def _dispositivo_seleccionado(self) -> str:
        etiqueta = self.dev_label_var.get().strip()
        for disp in self._dispositivos:
            if disp.etiqueta == etiqueta:
                return disp.device_id
        return ""

    def _build_escaner(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(1, weight=1)

        self.dev_label_var = tk.StringVar()
        self.dpi_var = tk.StringVar(value=str(self.ajustes.dpi_escaner))
        self.modo_var = tk.StringVar(value=self.ajustes.modo_escaner)
        self.usar_otra_carpeta_var = tk.BooleanVar(value=False)
        self.otra_carpeta_var = tk.StringVar(value=self.ajustes.carpeta_salida)

        ttk.Label(parent, text="Impresora / Escáner:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.dev_combo = ttk.Combobox(
            parent,
            textvariable=self.dev_label_var,
            state="readonly",
            width=42,
        )
        self.dev_combo.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ttk.Button(parent, text="Detectar", command=self._detectar_scanner).grid(row=0, column=2, padx=4)

        ttk.Label(parent, text="DPI:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(parent, textvariable=self.dpi_var, width=12).grid(row=1, column=1, sticky="w", padx=4, pady=4)

        ttk.Label(parent, text="Modo:").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        ttk.Combobox(
            parent,
            textvariable=self.modo_var,
            values=["Color", "Blanco y negro"],
            state="readonly",
            width=16,
        ).grid(row=2, column=1, sticky="w", padx=4, pady=4)

        ttk.Checkbutton(
            parent,
            text="Guardar en otra carpeta",
            variable=self.usar_otra_carpeta_var,
            command=self._toggle_otra_carpeta,
        ).grid(row=3, column=0, columnspan=2, sticky="w", padx=4, pady=(8, 4))

        self.entry_otra_carpeta = ttk.Entry(parent, textvariable=self.otra_carpeta_var, state="disabled")
        self.entry_otra_carpeta.grid(row=4, column=0, columnspan=2, sticky="ew", padx=4, pady=2)
        self.btn_elegir_carpeta = ttk.Button(
            parent,
            text="Elegir carpeta",
            command=self._elegir_carpeta_escaneo,
            state="disabled",
        )
        self.btn_elegir_carpeta.grid(row=4, column=2, padx=4)

        acciones = ttk.Frame(parent)
        acciones.grid(row=5, column=0, columnspan=3, sticky="w", pady=(12, 4))
        ttk.Button(acciones, text="Escanear", command=self._escanear).pack(side="left", padx=(0, 6))
        ttk.Button(acciones, text="Abrir carpeta", command=self._abrir_carpeta_escaneo).pack(side="left", padx=(0, 6))
        self.btn_abrir_archivo = ttk.Button(
            acciones,
            text="Abrir último archivo",
            command=self._abrir_ultimo_escaneo,
            state="disabled",
        )
        self.btn_abrir_archivo.pack(side="left")

    def _toggle_otra_carpeta(self) -> None:
        estado = "normal" if self.usar_otra_carpeta_var.get() else "disabled"
        self.entry_otra_carpeta.configure(state=estado)
        self.btn_elegir_carpeta.configure(state=estado)

    def _elegir_carpeta_escaneo(self) -> None:
        inicial = Path(self.otra_carpeta_var.get().strip() or str(Path.home())).expanduser()
        carpeta = self._pedir_carpeta(inicial)
        if carpeta:
            self.otra_carpeta_var.set(carpeta)

    def _detectar_scanner(self) -> None:
        def job() -> None:
            ok, dispositivos, msg = escaner.listar_dispositivos_escaner()

            def _apply() -> None:
                self._dispositivos = dispositivos
                etiquetas = [d.etiqueta for d in dispositivos]
                self.dev_combo.configure(values=etiquetas)
                if etiquetas:
                    self.dev_label_var.set(etiquetas[0])
                    self.log(f"[Escaner] {msg} Seleccionado: {etiquetas[0]}")
                else:
                    self.dev_label_var.set("")
                    self.log(f"[Escaner] {'OK' if ok else 'ERROR'}: {msg}")

            self.after(0, _apply)

        self._run_bg(job)

    def _escanear(self) -> None:
        dev_id = self._dispositivo_seleccionado()
        etiqueta = self.dev_label_var.get().strip()
        if not dev_id:
            self.log("[Escaner] Primero pulsa Detectar y selecciona una impresora.")
            return
        modo = self.modo_var.get().strip()
        try:
            dpi = int(self.dpi_var.get().strip())
        except ValueError:
            self.log("[Escaner] DPI inválido.")
            return
        carpeta_destino = self._carpeta_escaneo_activa()
        salida = escaner.siguiente_ruta_incremental(carpeta_destino)

        def job() -> None:
            ok, msg = escaner.escanear_documento(dev_id, salida, dpi=dpi, modo=modo)

            def _finish() -> None:
                if ok:
                    self.ultimo_escaneo = salida
                    self.btn_abrir_archivo.configure(state="normal")
                    self.log(f"[Escaner] OK ({etiqueta}): {msg}")
                else:
                    self.log(f"[Escaner] ERROR ({etiqueta}): {msg}")

            self.after(0, _finish)

        self._run_bg(job)

    def _abrir_carpeta_escaneo(self) -> None:
        carpeta = self._carpeta_escaneo_activa()
        ok, msg = escaner.abrir_en_sistema(carpeta)
        self.log(f"[Escaner] {'OK' if ok else 'ERROR'}: {msg}")

    def _abrir_ultimo_escaneo(self) -> None:
        if not self.ultimo_escaneo:
            self.log("[Escaner] Aún no hay un archivo escaneado en esta sesión.")
            return
        ok, msg = escaner.abrir_en_sistema(self.ultimo_escaneo)
        self.log(f"[Escaner] {'OK' if ok else 'ERROR'}: {msg}")

    def _build_modulos(self, parent: ttk.Frame) -> None:
        carpeta = self.base_dir / "modulos"
        scripts = [p.name for p in modulos.listar_scripts(carpeta)]
        self.script_var = tk.StringVar(value=scripts[0] if scripts else "01_diagnostico.sh")
        self.args_var = tk.StringVar(value=self.ajustes.arg_modulos)

        ttk.Label(parent, text="Script:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Combobox(parent, textvariable=self.script_var, values=scripts, state="readonly", width=32).grid(
            row=0, column=1, sticky="w", padx=4, pady=4
        )
        ttk.Label(parent, text="Argumentos:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(parent, textvariable=self.args_var, width=34).grid(row=1, column=1, sticky="w", padx=4, pady=4)
        ttk.Button(parent, text="Ejecutar", command=self._ejecutar_script).grid(row=2, column=0, pady=10, sticky="w")

    def _ejecutar_script(self) -> None:
        script = self.base_dir / "modulos" / self.script_var.get().strip()
        args = self.args_var.get()

        def job() -> None:
            ok, msg = modulos.ejecutar_script(script, args)
            self.log(f"[Modulos] {'OK' if ok else 'ERROR'}\n{msg}")

        self._run_bg(job)

    def _build_discos(self, parent: ttk.Frame) -> None:
        self.mb_var = tk.StringVar(value="64")
        ttk.Button(parent, text="Listar discos", command=self._listar_discos).grid(row=0, column=0, padx=4, pady=4)
        ttk.Label(parent, text="MB prueba I/O:").grid(row=0, column=1, padx=4, pady=4)
        ttk.Entry(parent, textvariable=self.mb_var, width=8).grid(row=0, column=2, padx=4, pady=4)
        ttk.Button(parent, text="Probar I/O", command=self._probar_io).grid(row=0, column=3, padx=4, pady=4)

    def _listar_discos(self) -> None:
        def job() -> None:
            ok, msg = discos.listar_discos()
            self.log(f"[Discos] {'OK' if ok else 'ERROR'}\n{msg}")

        self._run_bg(job)

    def _probar_io(self) -> None:
        try:
            mb = int(self.mb_var.get().strip())
        except ValueError:
            self.log("[Discos] Cantidad de MB inválida.")
            return

        def job() -> None:
            ok, msg = discos.prueba_lectura_escritura(mb)
            self.log(f"[Discos] {'OK' if ok else 'ERROR'}: {msg}")

        self._run_bg(job)

    def _build_conversor(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(1, weight=1)

        self.origen_var = tk.StringVar()
        self.fmt_var = tk.StringVar(value="")
        self.usar_otra_carpeta_conv_var = tk.BooleanVar(value=False)
        self.otra_carpeta_conv_var = tk.StringVar(value=self.ajustes.carpeta_salida)

        ttk.Label(parent, text="Archivo:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        entry_origen = ttk.Entry(parent, textvariable=self.origen_var, width=42)
        entry_origen.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        entry_origen.bind("<FocusOut>", lambda _e: self._actualizar_formatos_conversor())
        ttk.Button(parent, text="Buscar", command=self._elegir_archivo).grid(row=0, column=2, padx=4)

        ttk.Label(parent, text="Formato destino:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        self.fmt_combo = ttk.Combobox(
            parent,
            textvariable=self.fmt_var,
            values=[],
            state="disabled",
            width=18,
            postcommand=self._actualizar_formatos_conversor,
        )
        self.fmt_combo.grid(row=1, column=1, sticky="w", padx=4, pady=4)
        self.origen_var.trace_add("write", self._actualizar_formatos_conversor)

        ttk.Checkbutton(
            parent,
            text="Guardar en otra carpeta",
            variable=self.usar_otra_carpeta_conv_var,
            command=self._toggle_otra_carpeta_conv,
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=4, pady=(8, 4))

        self.entry_otra_carpeta_conv = ttk.Entry(
            parent,
            textvariable=self.otra_carpeta_conv_var,
            state="disabled",
        )
        self.entry_otra_carpeta_conv.grid(row=3, column=0, columnspan=2, sticky="ew", padx=4, pady=2)
        self.btn_elegir_carpeta_conv = ttk.Button(
            parent,
            text="Elegir carpeta",
            command=self._elegir_carpeta_conv,
            state="disabled",
        )
        self.btn_elegir_carpeta_conv.grid(row=3, column=2, padx=4)

        acciones = ttk.Frame(parent)
        acciones.grid(row=4, column=0, columnspan=3, sticky="w", pady=(12, 4))
        self.btn_convertir = ttk.Button(acciones, text="Convertir", command=self._convertir, state="disabled")
        self.btn_convertir.pack(side="left", padx=(0, 6))
        ttk.Button(acciones, text="Abrir carpeta", command=self._abrir_carpeta_conv).pack(side="left", padx=(0, 6))
        self.btn_abrir_convertido = ttk.Button(
            acciones,
            text="Abrir último convertido",
            command=self._abrir_ultimo_convertido,
            state="disabled",
        )
        self.btn_abrir_convertido.pack(side="left")

    def _actualizar_formatos_conversor(self, *_args: object) -> None:
        ruta_txt = self.origen_var.get().strip()
        if not ruta_txt:
            self.fmt_combo.configure(values=[], state="disabled")
            self.fmt_var.set("")
            self.btn_convertir.configure(state="disabled")
            return

        origen = Path(ruta_txt).expanduser()
        opciones = conversor.formatos_destino_para(origen)

        self.fmt_combo.configure(values=opciones)
        if opciones:
            self.fmt_combo.configure(state="readonly")
            if self.fmt_var.get().lower() not in opciones:
                self.fmt_var.set(opciones[0])
            self.btn_convertir.configure(state="normal")
        else:
            self.fmt_combo.configure(state="disabled")
            self.fmt_var.set("Sin conversión directa")
            self.btn_convertir.configure(state="disabled")

    def _toggle_otra_carpeta_conv(self) -> None:
        estado = "normal" if self.usar_otra_carpeta_conv_var.get() else "disabled"
        self.entry_otra_carpeta_conv.configure(state=estado)
        self.btn_elegir_carpeta_conv.configure(state=estado)

    def _elegir_carpeta_conv(self) -> None:
        inicial = Path(self.otra_carpeta_conv_var.get().strip() or str(Path.home())).expanduser()
        carpeta = self._pedir_carpeta(inicial)
        if carpeta:
            self.otra_carpeta_conv_var.set(carpeta)

    def _elegir_archivo(self) -> None:
        descargas = Path.home() / "Descargas"
        inicial = descargas if descargas.exists() else Path.home()
        filetypes = [
            (
                "Documentos e imágenes",
                "*.pdf *.doc *.docx *.odt *.xls *.xlsx *.ods *.ppt *.pptx *.odp *.txt *.csv *.png *.jpg *.jpeg *.webp",
            ),
            ("Documentos (LibreOffice)", "*.doc *.docx *.odt *.xls *.xlsx *.ods *.ppt *.pptx *.odp *.txt *.csv"),
            ("Imágenes", "*.png *.jpg *.jpeg *.webp"),
            ("Todos los archivos", "*.*"),
        ]
        ruta = self._pedir_archivo(inicial, filetypes)
        if ruta:
            self.origen_var.set(ruta)
            self._actualizar_formatos_conversor()

    def _convertir(self) -> None:
        origen_texto = self.origen_var.get().strip()
        if not origen_texto:
            self.log("[Conversor] Selecciona un archivo antes de convertir.")
            return
        origen = Path(origen_texto).expanduser()
        fmt = self.fmt_var.get().strip().lower()
        ok_val, msg_val = conversor.validar_conversion(origen, fmt)
        if not ok_val:
            self.log(f"[Conversor] Aviso: {msg_val}")
            return
        salida_dir = self._carpeta_conversion_activa()

        self.btn_convertir.configure(state="disabled")

        def job() -> None:
            es_img_origen = origen.suffix.lower().lstrip(".") in conversor.FORMATOS_IMAGEN
            es_img_destino = fmt in conversor.FORMATOS_IMAGEN
            if es_img_origen and es_img_destino:
                destino = conversor.siguiente_ruta_conversion(salida_dir, origen.stem, fmt)
                ok, ruta_out, msg = conversor.convertir_imagen(origen, destino)
            else:
                ok, ruta_out, msg = conversor.convertir_documento(origen, salida_dir, fmt)

            def _finish() -> None:
                self._actualizar_formatos_conversor()
                if ok and ruta_out and ruta_out.exists():
                    self.ultimo_convertido = ruta_out
                    self.btn_abrir_convertido.configure(state="normal")
                self.log(f"[Conversor] {'OK' if ok else 'ERROR'}: {msg}")

            self.after(0, _finish)

        self._run_bg(job)

    def _abrir_carpeta_conv(self) -> None:
        carpeta = self._carpeta_conversion_activa()
        ok, msg = escaner.abrir_en_sistema(carpeta)
        self.log(f"[Conversor] {'OK' if ok else 'ERROR'}: {msg}")

    def _abrir_ultimo_convertido(self) -> None:
        if not self.ultimo_convertido:
            self.log("[Conversor] Aún no hay un archivo convertido en esta sesión.")
            return
        ok, msg = escaner.abrir_en_sistema(self.ultimo_convertido)
        self.log(f"[Conversor] {'OK' if ok else 'ERROR'}: {msg}")

    def _build_settings(self, parent: ttk.Frame) -> None:
        self.cfg_dpi = tk.StringVar(value=str(self.ajustes.dpi_escaner))
        self.cfg_carpeta = tk.StringVar(value=self.ajustes.carpeta_salida)
        self.cfg_args = tk.StringVar(value=self.ajustes.arg_modulos)

        ttk.Label(parent, text="DPI por defecto:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(parent, textvariable=self.cfg_dpi, width=10).grid(row=0, column=1, sticky="w", padx=4, pady=4)

        ttk.Label(parent, text="Carpeta salida:").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(parent, textvariable=self.cfg_carpeta, width=42).grid(row=1, column=1, sticky="w", padx=4, pady=4)

        ttk.Label(parent, text="Args módulos:").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(parent, textvariable=self.cfg_args, width=32).grid(row=2, column=1, sticky="w", padx=4, pady=4)

        ttk.Button(parent, text="Guardar ajustes", command=self._guardar_settings).grid(
            row=3, column=0, pady=10, sticky="w"
        )

    def _guardar_settings(self) -> None:
        try:
            self.ajustes.dpi_escaner = int(self.cfg_dpi.get().strip())
        except ValueError:
            self.log("[Settings] DPI inválido.")
            return
        self.ajustes.carpeta_salida = self.cfg_carpeta.get().strip()
        self.ajustes.arg_modulos = self.cfg_args.get().strip()
        guardar_ajustes(self.ajustes)
        self.log("[Settings] Guardado en ~/.config/funkanux/config.json")