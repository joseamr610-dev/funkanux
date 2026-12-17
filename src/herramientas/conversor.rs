use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum FormatoDestino {
    Docx,
    Odt,
    Pdf,
    Xls,
    Ods,
    Pptx,
    Odp,
    Jpg,
}

impl FormatoDestino {
    pub fn todos() -> &'static [Self] {
        &[
            Self::Docx,
            Self::Odt,
            Self::Pdf,
            Self::Xls,
            Self::Ods,
            Self::Pptx,
            Self::Odp,
            Self::Jpg,
        ]
    }

    pub fn etiqueta(self) -> &'static str {
        match self {
            Self::Docx => "A .docx (Word)",
            Self::Odt => "A .odt (Writer / inverso)",
            Self::Pdf => "A .pdf (Exportar)",
            Self::Xls => "A .xls (Excel)",
            Self::Ods => "A .ods (Calc / inverso)",
            Self::Pptx => "A .pptx (PowerPoint)",
            Self::Odp => "A .odp (Impress / inverso)",
            Self::Jpg => "A .jpg (Imagen)",
        }
    }

    pub fn extension(self) -> &'static str {
        match self {
            Self::Docx => "docx",
            Self::Odt => "odt",
            Self::Pdf => "pdf",
            Self::Xls => "xls",
            Self::Ods => "ods",
            Self::Pptx => "pptx",
            Self::Odp => "odp",
            Self::Jpg => "jpg",
        }
    }

    pub fn para_origen(ruta_origen: &Path) -> Vec<Self> {
        let ext = ruta_origen
            .extension()
            .and_then(|e| e.to_str())
            .unwrap_or("")
            .to_lowercase();

        match ext.as_str() {
            "odt" => vec![Self::Docx, Self::Pdf],
            "docx" => vec![Self::Odt, Self::Pdf],
            "ods" => vec![Self::Xls, Self::Pdf],
            "xls" => vec![Self::Ods, Self::Pdf],
            "odp" => vec![Self::Pptx, Self::Pdf],
            "pptx" => vec![Self::Odp, Self::Pdf],
            "png" => vec![Self::Jpg],
            _ => Self::todos().to_vec(),
        }
    }
}

fn es_archivo_soportado(ruta: &Path) -> bool {
    let ext = ruta
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_lowercase();
    matches!(
        ext.as_str(),
        "odt" | "docx" | "ods" | "xls" | "odp" | "pptx" | "png"
    )
}

pub fn buscar_archivos_locales() -> Vec<PathBuf> {
    let mut carpetas = vec![
        PathBuf::from("."),
        PathBuf::from("datos"),
        PathBuf::from("datos/convertidos"),
    ];

    if let Ok(home) = std::env::var("HOME") {
        let base_home = PathBuf::from(home);
        carpetas.push(base_home.join("Documentos"));
        carpetas.push(base_home.join("Documents"));
        carpetas.push(base_home.join("Descargas"));
        carpetas.push(base_home.join("Downloads"));
        carpetas.push(base_home.join("Escritorio"));
        carpetas.push(base_home.join("Imágenes"));
        carpetas.push(base_home.join("Imagenes"));
        carpetas.push(base_home.join("Pictures"));
    }

    let mut encontrados = Vec::new();
    for carpeta in carpetas {
        if let Ok(entradas) = fs::read_dir(&carpeta) {
            for entrada in entradas.flatten() {
                let ruta = entrada.path();
                if ruta.is_file() && es_archivo_soportado(&ruta) && !encontrados.contains(&ruta) {
                    encontrados.push(ruta);
                }
            }
        }
    }

    encontrados.sort();
    encontrados
}

pub fn seleccionar_archivo_en_sistema() -> Result<Option<PathBuf>, String> {
    let filtro = "Archivos soportados | *.odt *.docx *.ods *.xls *.odp *.pptx *.png | Todos los archivos | *";

    if let Ok(salida) = Command::new("zenity")
        .args([
            "--file-selection",
            "--title=Seleccionar archivo para convertir",
            "--file-filter",
            filtro,
        ])
        .stderr(Stdio::piped())
        .output()
    {
        if salida.status.success() {
            let ruta = String::from_utf8_lossy(&salida.stdout).trim().to_string();
            return Ok(if ruta.is_empty() {
                None
            } else {
                Some(PathBuf::from(ruta))
            });
        }
        return Ok(None);
    }

    if let Ok(salida) = Command::new("kdialog")
        .args([
            "--getopenfilename",
            ".",
            "*.odt *.docx *.ods *.xls *.odp *.pptx *.png|Archivos soportados",
        ])
        .stderr(Stdio::piped())
        .output()
    {
        if salida.status.success() {
            let ruta = String::from_utf8_lossy(&salida.stdout).trim().to_string();
            return Ok(if ruta.is_empty() {
                None
            } else {
                Some(PathBuf::from(ruta))
            });
        }
        return Ok(None);
    }

    Err("No se encontro zenity ni kdialog; usa la lista rapida de archivos de abajo.".to_string())
}

fn convertir_imagen_jpg(ruta_in: &Path, ruta_out: &Path) -> Result<(), String> {
    if Command::new("magick")
        .arg(&ruta_in)
        .args(["-quality", "92"])
        .arg(&ruta_out)
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .output()
        .map(|o| o.status.success())
        .unwrap_or(false)
    {
        return Ok(());
    }

    if Command::new("convert")
        .arg(&ruta_in)
        .args(["-quality", "92"])
        .arg(&ruta_out)
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .output()
        .map(|o| o.status.success())
        .unwrap_or(false)
    {
        return Ok(());
    }

    let salida_ffmpeg = Command::new("ffmpeg")
        .args(["-y", "-i"])
        .arg(&ruta_in)
        .args(["-q:v", "2"])
        .arg(&ruta_out)
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .output();

    match salida_ffmpeg {
        Ok(o) if o.status.success() => Ok(()),
        Ok(o) => {
            let err_txt = String::from_utf8_lossy(&o.stderr).trim().to_string();
            Err(if err_txt.is_empty() {
                "No se pudo convertir PNG a JPG (instala ImageMagick o ffmpeg).".to_string()
            } else {
                err_txt
            })
        }
        Err(_) => Err(
            "No se encontro herramienta para convertir PNG a JPG (instala ImageMagick o ffmpeg)."
                .to_string(),
        ),
    }
}

pub fn convertir_archivo(
    archivo_origen: &Path,
    carpeta_salida: &Path,
    destino: FormatoDestino,
) -> Result<PathBuf, String> {
    let origen_limpio = archivo_origen
        .to_string_lossy()
        .trim()
        .trim_matches('"')
        .to_string();
    let ruta_in = PathBuf::from(origen_limpio);

    if !ruta_in.exists() || !ruta_in.is_file() {
        return Err(format!(
            "El archivo de origen '{}' no existe.",
            ruta_in.display()
        ));
    }

    let carpeta_out = if carpeta_salida.as_os_str().is_empty() {
        PathBuf::from("datos/convertidos")
    } else {
        carpeta_salida.to_path_buf()
    };

    fs::create_dir_all(&carpeta_out)
        .map_err(|e| format!("No se pudo crear '{}': {e}", carpeta_out.display()))?;

    let tallo = ruta_in
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or("archivo");
    let ruta_out = carpeta_out.join(format!("{tallo}.{}", destino.extension()));

    if destino == FormatoDestino::Jpg {
        convertir_imagen_jpg(&ruta_in, &ruta_out)?;
        return Ok(ruta_out);
    }

    let salida_cmd = Command::new("soffice")
        .args([
            "--headless",
            "--convert-to",
            destino.extension(),
            "--outdir",
        ])
        .arg(&carpeta_out)
        .arg(&ruta_in)
        .stderr(Stdio::piped())
        .stdout(Stdio::piped())
        .output()
        .map_err(|e| format!("No se pudo ejecutar LibreOffice (soffice): {e}"))?;

    if !salida_cmd.status.success() {
        let err_txt = String::from_utf8_lossy(&salida_cmd.stderr).trim().to_string();
        return Err(if err_txt.is_empty() {
            format!(
                "LibreOffice fallo con codigo: {:?}",
                salida_cmd.status.code()
            )
        } else {
            err_txt
        });
    }

    if ruta_out.exists() {
        Ok(ruta_out)
    } else {
        Ok(carpeta_out)
    }
}
