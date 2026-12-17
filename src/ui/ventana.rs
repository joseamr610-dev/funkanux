use std::path::PathBuf;
use std::sync::mpsc::{self, Receiver};
use std::thread;

use crate::herramientas::{conversor, discos, escaner, modulos};
use eframe::egui;

pub struct FunkanuxApp {
    pestana: u8,
    escala_ui: f32,
    modo_oscuro: bool,
    dispositivo: String,
    escaneres_detectados: Vec<String>,
    resolucion: u32,
    modo: String,
    archivo_salida: String,
    ultimo_escaneo: Option<PathBuf>,
    escaneando: bool,
    receptor_escaneo: Option<Receiver<Result<(String, PathBuf), String>>>,
    argumento_modulos: String,
    tamano_prueba_mb: usize,
    resumen_discos: Vec<String>,
    archivo_convertir: String,
    carpeta_convertidos: String,
    formato_destino: conversor::FormatoDestino,
    ultimo_convertido: Option<PathBuf>,
    archivos_rapidos: Vec<PathBuf>,
    mostrar_archivos_rapidos: bool,
    registro: Vec<String>,
}

impl Default for FunkanuxApp {
    fn default() -> Self {
        Self {
            pestana: 0,
            escala_ui: 1.2,
            modo_oscuro: true,
            dispositivo: String::new(),
            escaneres_detectados: Vec::new(),
            resolucion: 300,
            modo: "Color".to_string(),
            archivo_salida: "datos/escaneo.png".to_string(),
            ultimo_escaneo: None,
            escaneando: false,
            receptor_escaneo: None,
            argumento_modulos: ".".to_string(),
            tamano_prueba_mb: 128,
            resumen_discos: discos::listar_discos(),
            archivo_convertir: "datos/escaneo_001.png".to_string(),
            carpeta_convertidos: "datos/convertidos".to_string(),
            formato_destino: conversor::FormatoDestino::Jpg,
            ultimo_convertido: None,
            archivos_rapidos: Vec::new(),
            mostrar_archivos_rapidos: false,
            registro: vec!["Funkanux listo.".to_string()],
        }
    }
}

impl FunkanuxApp {
    fn tarjeta(ui: &mut egui::Ui, contenido: impl FnOnce(&mut egui::Ui)) {
        egui::Frame::group(ui.style())
            .inner_margin(egui::Margin::same(14))
            .corner_radius(egui::CornerRadius::same(8))
            .show(ui, |ui| {
                ui.set_min_width(ui.available_width());
                contenido(ui);
            });
        ui.add_space(10.0);
    }

    fn revisar_escaneo_en_curso(&mut self, ui: &mut egui::Ui) {
        if let Some(rx) = &self.receptor_escaneo {
            match rx.try_recv() {
                Ok(resultado) => {
                    self.escaneando = false;
                    self.receptor_escaneo = None;
                    match resultado {
                        Ok((msg, ruta_guardada)) => {
                            self.ultimo_escaneo = Some(ruta_guardada);
                            self.registro.push(msg);
                        }
                        Err(err) => self.registro.push(format!("Error: {err}")),
                    }
                }
                Err(mpsc::TryRecvError::Empty) => {
                    ui.ctx().request_repaint();
                }
                Err(mpsc::TryRecvError::Disconnected) => {
                    self.escaneando = false;
                    self.receptor_escaneo = None;
                    self.registro
                        .push("Error: el hilo de escaneo se cerro inesperadamente.".to_string());
                }
            }
        }
    }
}

impl eframe::App for FunkanuxApp {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        ui.ctx().set_pixels_per_point(self.escala_ui);
        ui.ctx().set_theme(if self.modo_oscuro {
            egui::Theme::Dark
        } else {
            egui::Theme::Light
        });

        self.revisar_escaneo_en_curso(ui);

        egui::Panel::top("barra_superior")
            .frame(
                egui::Frame::new()
                    .fill(ui.style().visuals.panel_fill)
                    .inner_margin(egui::Margin::symmetric(14, 10)),
            )
            .show(ui, |ui| {
                ui.horizontal_wrapped(|ui| {
                    ui.heading("Funkanux");
                    ui.add_space(12.0);
                    ui.selectable_value(&mut self.pestana, 0, "Escaner");
                    ui.selectable_value(&mut self.pestana, 1, "Modulos / Codigo");
                    ui.selectable_value(&mut self.pestana, 2, "Discos y Pruebas");
                    ui.selectable_value(&mut self.pestana, 3, "Conversor de archivos");
                    ui.selectable_value(&mut self.pestana, 4, "Settings");
                });
            });

        egui::Panel::bottom("panel_registro")
            .resizable(true)
            .default_size(150.0)
            .frame(
                egui::Frame::new()
                    .fill(ui.style().visuals.panel_fill)
                    .inner_margin(egui::Margin::symmetric(14, 10)),
            )
            .show(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.strong("Salida y estado");
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        if ui.small_button("Limpiar").clicked() {
                            self.registro.clear();
                        }
                    });
                });
                ui.add_space(6.0);
                egui::ScrollArea::vertical()
                    .stick_to_bottom(true)
                    .show(ui, |ui| {
                        for linea in &self.registro {
                            ui.label(linea);
                        }
                    });
            });

        egui::CentralPanel::default()
            .frame(
                egui::Frame::new()
                    .fill(ui.style().visuals.window_fill)
                    .inner_margin(egui::Margin::same(16)),
            )
            .show(ui, |ui| {
                egui::ScrollArea::vertical().show(ui, |ui| match self.pestana {
                    0 => {
                        ui.heading("Escaner Epson");
                        ui.add_space(10.0);

                        let mut dispositivo = self.dispositivo.clone();
                        let mut resolucion = self.resolucion;
                        let mut modo = self.modo.clone();
                        let mut archivo_salida = self.archivo_salida.clone();
                        let mut detectados = self.escaneres_detectados.clone();
                        let mut disparar_deteccion = false;
                        let mut disparar_escaneo = false;
                        let mut abrir_carpeta = false;
                        let mut abrir_archivo = false;

                        Self::tarjeta(ui, |ui| {
                            ui.strong("Parametros de escaneo");
                            ui.add_space(8.0);
                            egui::Grid::new("grid_escaner")
                                .num_columns(2)
                                .spacing([12.0, 10.0])
                                .show(ui, |ui| {
                                    ui.label("Dispositivo (vacio = auto):");
                                    ui.horizontal(|ui| {
                                        ui.text_edit_singleline(&mut dispositivo);
                                        if ui.button("Detectar escaner").clicked() {
                                            disparar_deteccion = true;
                                        }
                                    });
                                    ui.end_row();

                                    if !detectados.is_empty() {
                                        ui.label("Detectados:");
                                        ui.horizontal_wrapped(|ui| {
                                            for dev in &detectados {
                                                if ui
                                                    .selectable_label(dispositivo == *dev, dev)
                                                    .clicked()
                                                {
                                                    dispositivo = dev.clone();
                                                }
                                            }
                                        });
                                        ui.end_row();
                                    }

                                    ui.label("Resolucion (DPI):");
                                    ui.add(egui::DragValue::new(&mut resolucion).range(75..=1200));
                                    ui.end_row();

                                    ui.label("Modo:");
                                    ui.horizontal(|ui| {
                                        if ui
                                            .selectable_label(modo == "Color", "Color")
                                            .clicked()
                                        {
                                            modo = "Color".to_string();
                                        }
                                        if ui
                                            .selectable_label(modo == "Blanco y negro", "Blanco y negro")
                                            .clicked()
                                        {
                                            modo = "Blanco y negro".to_string();
                                        }
                                    });
                                    ui.end_row();

                                    ui.label("Archivo base de salida:");
                                    ui.text_edit_singleline(&mut archivo_salida);
                                    ui.end_row();
                                });

                            let proxima_ruta =
                                escaner::siguiente_ruta_incremental(&PathBuf::from(&archivo_salida));
                            ui.add_space(6.0);
                            ui.label(format!(
                                "Siguiente archivo: {}",
                                proxima_ruta.display()
                            ));

                            ui.add_space(12.0);
                            ui.horizontal(|ui| {
                                ui.add_enabled_ui(!self.escaneando, |ui| {
                                    let texto_boton = if self.escaneando {
                                        "Escaneando..."
                                    } else {
                                        "Escanear ahora"
                                    };
                                    if ui.button(texto_boton).clicked() {
                                        disparar_escaneo = true;
                                    }
                                });
                                if ui.button("Abrir carpeta").clicked() {
                                    abrir_carpeta = true;
                                }
                                if ui.button("Abrir archivo").clicked() {
                                    abrir_archivo = true;
                                }
                            });
                        });

                        self.dispositivo = dispositivo;
                        self.resolucion = resolucion;
                        self.modo = modo;
                        self.archivo_salida = archivo_salida;

                        if disparar_deteccion {
                            match escaner::detectar_escaneres() {
                                Ok(lista) => {
                                    if let Some(elegido) =
                                        escaner::elegir_dispositivo_preferido(&lista)
                                    {
                                        self.dispositivo = elegido;
                                    }
                                    self.registro.push(format!(
                                        "Escaneres detectados: {}",
                                        lista.join(", ")
                                    ));
                                    detectados = lista;
                                }
                                Err(err) => {
                                    self.registro.push(format!("Deteccion: {err}"));
                                }
                            }
                        }
                        self.escaneres_detectados = detectados;

                        if disparar_escaneo && !self.escaneando {
                            let (tx, rx) = mpsc::channel();
                            let dev = self.dispositivo.clone();
                            let ruta_base = PathBuf::from(&self.archivo_salida);
                            let dpi = self.resolucion;
                            let modo_str = self.modo.clone();

                            self.escaneando = true;
                            self.receptor_escaneo = Some(rx);
                            self.registro.push(format!(
                                "Iniciando escaneo incremental desde '{}'...",
                                ruta_base.display()
                            ));

                            thread::spawn(move || {
                                let res =
                                    escaner::escanear_epson(&dev, &ruta_base, dpi, &modo_str);
                                let _ = tx.send(res);
                            });
                        }

                        if abrir_carpeta {
                            let ruta = self
                                .ultimo_escaneo
                                .clone()
                                .unwrap_or_else(|| PathBuf::from(&self.archivo_salida));
                            let carpeta = ruta
                                .parent()
                                .filter(|p| !p.as_os_str().is_empty())
                                .map(PathBuf::from)
                                .unwrap_or_else(|| PathBuf::from("."));
                            match escaner::abrir_ruta_en_sistema(&carpeta) {
                                Ok(msg) => self.registro.push(msg),
                                Err(err) => self.registro.push(format!("Error: {err}")),
                            }
                        }

                        if abrir_archivo {
                            let ruta = self
                                .ultimo_escaneo
                                .clone()
                                .unwrap_or_else(|| PathBuf::from(&self.archivo_salida));
                            if ruta.exists() {
                                match escaner::abrir_ruta_en_sistema(&ruta) {
                                    Ok(msg) => self.registro.push(msg),
                                    Err(err) => self.registro.push(format!("Error: {err}")),
                                }
                            } else {
                                self.registro.push(format!(
                                    "El archivo '{}' aun no existe.",
                                    ruta.display()
                                ));
                            }
                        }
                    }
                    1 => {
                        ui.heading("Modulos externos y preparacion de codigo");
                        ui.add_space(10.0);

                        let mut argumento = self.argumento_modulos.clone();
                        let mut ejecutar_modulos = false;

                        Self::tarjeta(ui, |ui| {
                            ui.strong("Ejecutar scripts de modulos/");
                            ui.add_space(8.0);
                            ui.horizontal(|ui| {
                                ui.label("Ruta / argumento:");
                                ui.add_space(6.0);
                                ui.text_edit_singleline(&mut argumento);
                            });
                            ui.add_space(12.0);
                            if ui.button("Ejecutar scripts en modulos/").clicked() {
                                ejecutar_modulos = true;
                            }
                        });

                        self.argumento_modulos = argumento;

                        if ejecutar_modulos {
                            let resultados = modulos::ejecutar_carpeta_modulos(
                                &PathBuf::from("modulos"),
                                &self.argumento_modulos,
                            );
                            self.registro.extend(resultados);
                        }
                    }
                    2 => {
                        ui.heading("Espacio en discos y pruebas de rendimiento");
                        ui.add_space(10.0);

                        let mut actualizar_discos = false;
                        let mut tamano_mb = self.tamano_prueba_mb;
                        let mut ejecutar_prueba = false;

                        Self::tarjeta(ui, |ui| {
                            ui.horizontal(|ui| {
                                ui.strong("Unidades detectadas");
                                ui.with_layout(
                                    egui::Layout::right_to_left(egui::Align::Center),
                                    |ui| {
                                        if ui.button("Actualizar discos").clicked() {
                                            actualizar_discos = true;
                                        }
                                    },
                                );
                            });
                            ui.add_space(8.0);
                            for linea in &self.resumen_discos {
                                ui.label(linea);
                                ui.add_space(4.0);
                            }
                        });

                        Self::tarjeta(ui, |ui| {
                            ui.strong("Prueba rapida de lectura y escritura");
                            ui.add_space(8.0);
                            ui.horizontal(|ui| {
                                ui.label("Tamano (MB):");
                                ui.add(egui::DragValue::new(&mut tamano_mb).range(16..=1024));
                                ui.add_space(10.0);
                                if ui.button("Ejecutar prueba").clicked() {
                                    ejecutar_prueba = true;
                                }
                            });
                        });

                        self.tamano_prueba_mb = tamano_mb;

                        if actualizar_discos {
                            self.resumen_discos = discos::listar_discos();
                            self.registro
                                .push("Informacion de discos actualizada.".to_string());
                        }

                        if ejecutar_prueba {
                            match discos::prueba_rapida_lectura_escritura(
                                &PathBuf::from("datos"),
                                self.tamano_prueba_mb,
                            ) {
                                Ok(res) => self.registro.push(res),
                                Err(err) => self.registro.push(format!("Error: {err}")),
                            }
                        }
                    }
                    3 => {
                        ui.heading("Conversor de archivos");
                        ui.add_space(10.0);

                        let mut archivo_in = self.archivo_convertir.clone();
                        let mut carpeta_out = self.carpeta_convertidos.clone();
                        let mut destino = self.formato_destino;
                        let mut disparar_seleccion = false;
                        let mut alternar_lista_rapida = false;
                        let mut disparar_conversion = false;
                        let mut abrir_carpeta_conv = false;

                        Self::tarjeta(ui, |ui| {
                            ui.strong(
                                "ODT <-> DOCX / PDF  |  ODS <-> XLS  |  ODP <-> PPTX  |  PNG -> JPG",
                            );
                            ui.add_space(8.0);
                            egui::Grid::new("grid_conversor")
                                .num_columns(2)
                                .spacing([12.0, 10.0])
                                .show(ui, |ui| {
                                    ui.label("Archivo de origen:");
                                    ui.horizontal(|ui| {
                                        ui.text_edit_singleline(&mut archivo_in);
                                        if ui.button("Seleccionar archivo").clicked() {
                                            disparar_seleccion = true;
                                        }
                                        if ui.small_button("Lista rapida").clicked() {
                                            alternar_lista_rapida = true;
                                        }
                                    });
                                    ui.end_row();

                                    ui.label("Carpeta de salida:");
                                    ui.text_edit_singleline(&mut carpeta_out);
                                    ui.end_row();

                                    ui.label("Convertir a:");
                                    ui.horizontal_wrapped(|ui| {
                                        let sugeridos = conversor::FormatoDestino::para_origen(
                                            &PathBuf::from(&archivo_in),
                                        );
                                        for fmt in sugeridos {
                                            if ui
                                                .selectable_label(destino == fmt, fmt.etiqueta())
                                                .clicked()
                                            {
                                                destino = fmt;
                                            }
                                        }
                                    });
                                    ui.end_row();
                                });

                            if self.mostrar_archivos_rapidos {
                                ui.add_space(8.0);
                                ui.separator();
                                ui.add_space(6.0);
                                ui.small("Archivos encontrados en carpetas locales:");
                                if self.archivos_rapidos.is_empty() {
                                    ui.small(
                                        "No se encontraron .odt, .docx, .ods, .xls, .odp, .pptx o .png.",
                                    );
                                } else {
                                    egui::ScrollArea::vertical()
                                        .max_height(120.0)
                                        .show(ui, |ui| {
                                            for ruta_doc in &self.archivos_rapidos {
                                                let texto = ruta_doc.display().to_string();
                                                if ui
                                                    .selectable_label(archivo_in == texto, &texto)
                                                    .clicked()
                                                {
                                                    archivo_in = texto;
                                                    self.mostrar_archivos_rapidos = false;
                                                }
                                            }
                                        });
                                }
                            }

                            ui.add_space(8.0);
                            ui.horizontal_wrapped(|ui| {
                                ui.small("Todos los destinos:");
                                for fmt in conversor::FormatoDestino::todos() {
                                    if ui
                                        .small_button(format!(".{}", fmt.extension()))
                                        .clicked()
                                    {
                                        destino = *fmt;
                                    }
                                }
                            });

                            ui.add_space(12.0);
                            ui.horizontal(|ui| {
                                if ui.button("Convertir ahora").clicked() {
                                    disparar_conversion = true;
                                }
                                if ui.button("Abrir carpeta de salida").clicked() {
                                    abrir_carpeta_conv = true;
                                }
                            });
                        });

                        self.archivo_convertir = archivo_in;
                        self.carpeta_convertidos = carpeta_out;
                        self.formato_destino = destino;

                        if alternar_lista_rapida {
                            self.archivos_rapidos = conversor::buscar_archivos_locales();
                            self.mostrar_archivos_rapidos = !self.mostrar_archivos_rapidos;
                        }

                        if disparar_seleccion {
                            match conversor::seleccionar_archivo_en_sistema() {
                                Ok(Some(ruta_elegida)) => {
                                    self.archivo_convertir = ruta_elegida.display().to_string();
                                    self.mostrar_archivos_rapidos = false;
                                    self.registro.push(format!(
                                        "Archivo seleccionado: {}",
                                        ruta_elegida.display()
                                    ));
                                }
                                Ok(None) => {}
                                Err(err) => {
                                    self.archivos_rapidos = conversor::buscar_archivos_locales();
                                    self.mostrar_archivos_rapidos = true;
                                    self.registro.push(err);
                                }
                            }
                        }

                        if disparar_conversion {
                            match conversor::convertir_archivo(
                                &PathBuf::from(&self.archivo_convertir),
                                &PathBuf::from(&self.carpeta_convertidos),
                                self.formato_destino,
                            ) {
                                Ok(ruta_res) => {
                                    self.ultimo_convertido = Some(ruta_res.clone());
                                    self.registro.push(format!(
                                        "Convertido correctamente: {}",
                                        ruta_res.display()
                                    ));
                                }
                                Err(err) => self.registro.push(format!("Error: {err}")),
                            }
                        }

                        if abrir_carpeta_conv {
                            let objetivo = self
                                .ultimo_convertido
                                .clone()
                                .filter(|p| p.exists())
                                .unwrap_or_else(|| PathBuf::from(&self.carpeta_convertidos));
                            match escaner::abrir_ruta_en_sistema(&objetivo) {
                                Ok(msg) => self.registro.push(msg),
                                Err(err) => self.registro.push(format!("Error: {err}")),
                            }
                        }
                    }
                    _ => {
                        ui.heading("Settings");
                        ui.add_space(10.0);

                        Self::tarjeta(ui, |ui| {
                            ui.strong("Apariencia y tamano de texto");
                            ui.add_space(8.0);
                            ui.horizontal(|ui| {
                                ui.label("Escala de interfaz / letra:");
                                ui.add(
                                    egui::Slider::new(&mut self.escala_ui, 0.9..=1.8)
                                        .step_by(0.05)
                                        .suffix("x"),
                                );
                                if ui.small_button("Restablecer (1.2x)").clicked() {
                                    self.escala_ui = 1.2;
                                }
                            });
                            ui.add_space(8.0);
                            ui.checkbox(&mut self.modo_oscuro, "Modo oscuro");
                        });

                        Self::tarjeta(ui, |ui| {
                            ui.strong("Valores predeterminados");
                            ui.add_space(8.0);
                            egui::Grid::new("grid_settings")
                                .num_columns(2)
                                .spacing([12.0, 10.0])
                                .show(ui, |ui| {
                                    ui.label("Dispositivo Epson:");
                                    ui.text_edit_singleline(&mut self.dispositivo);
                                    ui.end_row();

                                    ui.label("Salida de escaneo:");
                                    ui.text_edit_singleline(&mut self.archivo_salida);
                                    ui.end_row();

                                    ui.label("Argumento de modulos:");
                                    ui.text_edit_singleline(&mut self.argumento_modulos);
                                    ui.end_row();
                                });
                        });
                    }
                });
            });
    }
}
