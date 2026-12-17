use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

pub fn detectar_escaneres() -> Result<Vec<String>, String> {
    let salida = Command::new("scanimage")
        .arg("-L")
        .output()
        .map_err(|e| format!("No se pudo ejecutar scanimage -L: {e}"))?;

    let texto_stdout = String::from_utf8_lossy(&salida.stdout);
    let texto_stderr = String::from_utf8_lossy(&salida.stderr);
    let mut dispositivos = Vec::new();

    for linea in texto_stdout.lines() {
        let trim = linea.trim();
        if let Some(restante) = trim.strip_prefix("device ") {
            if let Some(fin_comilla) = restante.find('`').and_then(|i| {
                restante[i + 1..]
                    .find('\'')
                    .map(|j| (i + 1, i + 1 + j))
            }) {
                let id = restante[fin_comilla.0..fin_comilla.1].trim().to_string();
                if !id.is_empty() && !dispositivos.contains(&id) {
                    dispositivos.push(id);
                }
            } else if let Some((id, _)) = restante.split_once(" is ") {
                let id_limpio = id.trim().trim_matches('`').trim_matches('\'').to_string();
                if !id_limpio.is_empty() && !dispositivos.contains(&id_limpio) {
                    dispositivos.push(id_limpio);
                }
            }
        }
    }

    if dispositivos.is_empty() {
        let detalle = if !texto_stderr.trim().is_empty() {
            texto_stderr.trim().to_string()
        } else if !texto_stdout.trim().is_empty() {
            texto_stdout.trim().to_string()
        } else {
            "No se detectaron escaneres con scanimage -L.".to_string()
        };
        return Err(detalle);
    }

    Ok(dispositivos)
}

pub fn elegir_dispositivo_preferido(lista: &[String]) -> Option<String> {
    lista
        .iter()
        .find(|d| {
            let b = d.to_lowercase();
            b.contains("epsonds") || b.contains("epson")
        })
        .cloned()
        .or_else(|| lista.first().cloned())
}

pub fn siguiente_ruta_incremental(base: &Path) -> PathBuf {
    let carpeta = base
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("."));

    let tallo = base
        .file_stem()
        .and_then(|s| s.to_str())
        .filter(|s| !s.trim().is_empty())
        .unwrap_or("escaneo");

    let extension = base
        .extension()
        .and_then(|s| s.to_str())
        .filter(|s| !s.trim().is_empty())
        .unwrap_or("png");

    let mut numero: u32 = 1;
    loop {
        let candidato = carpeta.join(format!("{tallo}_{numero:03}.{extension}"));
        if !candidato.exists() {
            return candidato;
        }
        numero += 1;
    }
}

fn ejecutar_scanimage(
    dispositivo: &str,
    salida: &Path,
    resolucion: Option<u32>,
    modo: Option<&str>,
) -> Result<(), String> {
    let archivo_salida = fs::File::create(salida)
        .map_err(|e| format!("No se pudo crear {}: {e}", salida.display()))?;

    let mut args = Vec::new();
    let dev_limpio = dispositivo.trim();
    if !dev_limpio.is_empty() {
        args.push("-d".to_string());
        args.push(dev_limpio.to_string());
    }
    args.push("--format=png".to_string());
    if let Some(dpi) = resolucion {
        args.push("--resolution".to_string());
        args.push(dpi.to_string());
    }
    if let Some(m) = modo {
        let m_limpio = m.trim();
        if !m_limpio.is_empty() {
            args.push("--mode".to_string());
            args.push(m_limpio.to_string());
        }
    }
    args.push("-p".to_string());

    let resultado = Command::new("scanimage")
        .args(&args)
        .stdout(archivo_salida)
        .stderr(Stdio::piped())
        .output()
        .map_err(|e| format!("No se pudo ejecutar scanimage: {e}"))?;

    if resultado.status.success() {
        Ok(())
    } else {
        let _ = fs::remove_file(salida);
        let err_msg = String::from_utf8_lossy(&resultado.stderr).trim().to_string();
        if err_msg.is_empty() {
            Err(format!("scanimage fallo con codigo: {:?}", resultado.status.code()))
        } else {
            Err(err_msg)
        }
    }
}

pub fn escanear_epson(
    dispositivo: &str,
    salida_base: &Path,
    resolucion: u32,
    modo: &str,
) -> Result<(String, PathBuf), String> {
    let salida = siguiente_ruta_incremental(salida_base);

    if let Some(padre) = salida.parent() {
        if !padre.as_os_str().is_empty() {
            fs::create_dir_all(padre)
                .map_err(|e| format!("Error creando carpeta de salida: {e}"))?;
        }
    }

    let modo_normalizado = modo.trim();
    let candidatos_modo: Vec<&str> = match modo_normalizado.to_lowercase().as_str() {
        "" => vec![""],
        "blanco y negro" | "byw" | "b/n" | "gray" | "grey" => vec!["Gray", "Lineart"],
        _ => vec![modo_normalizado],
    };

    let mut ultimo_error = String::new();

    for &modo_sane in &candidatos_modo {
        let modo_opt = if modo_sane.is_empty() {
            None
        } else {
            Some(modo_sane)
        };

        match ejecutar_scanimage(dispositivo, &salida, Some(resolucion), modo_opt) {
            Ok(()) => {
                return Ok((
                    format!("Escaneo guardado en {} (modo: {modo_normalizado})", salida.display()),
                    salida,
                ));
            }
            Err(err1) => {
                if err1.contains("resolution") || err1.contains("unrecognized option") {
                    if ejecutar_scanimage(dispositivo, &salida, None, modo_opt).is_ok() {
                        return Ok((
                            format!(
                                "Escaneo guardado en {} (sin opcion --resolution)",
                                salida.display()
                            ),
                            salida,
                        ));
                    }
                }
                ultimo_error = err1;
            }
        }
    }

    if ultimo_error.contains("mode") || ultimo_error.contains("Invalid argument") {
        if ejecutar_scanimage(dispositivo, &salida, Some(resolucion), None).is_ok()
            || ejecutar_scanimage(dispositivo, &salida, None, None).is_ok()
        {
            return Ok((
                format!(
                    "Escaneo guardado en {} (modo por defecto del dispositivo)",
                    salida.display()
                ),
                salida,
            ));
        }
    }

    Err(ultimo_error)
}

pub fn abrir_ruta_en_sistema(ruta: &Path) -> Result<String, String> {
    let objetivo = if ruta.exists() {
        ruta.to_path_buf()
    } else if let Some(padre) = ruta.parent() {
        if padre.as_os_str().is_empty() {
            Path::new(".").to_path_buf()
        } else {
            padre.to_path_buf()
        }
    } else {
        Path::new(".").to_path_buf()
    };

    let _ = fs::create_dir_all(if objetivo.is_dir() {
        objetivo.as_path()
    } else {
        objetivo.parent().unwrap_or(Path::new("."))
    });

    Command::new("xdg-open")
        .arg(&objetivo)
        .spawn()
        .map_err(|e| format!("No se pudo abrir '{}': {e}", objetivo.display()))?;

    Ok(format!("Abriendo '{}'", objetivo.display()))
}
