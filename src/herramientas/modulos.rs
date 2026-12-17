use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

pub fn ejecutar_carpeta_modulos(dir: &Path, argumento: &str) -> Vec<String> {
    let mut registros = Vec::new();
    if !dir.exists() {
        let _ = fs::create_dir_all(dir);
        registros.push("Carpeta modulos/ creada (estaba vacia).".to_string());
        return registros;
    }

    let mut rutas: Vec<PathBuf> = match fs::read_dir(dir) {
        Ok(rd) => rd.filter_map(|e| e.ok().map(|entry| entry.path())).collect(),
        Err(e) => {
            registros.push(format!("Error leyendo {}: {e}", dir.display()));
            return registros;
        }
    };
    rutas.sort();

    for ruta in rutas {
        if !ruta.is_file() {
            continue;
        }
        let nombre = ruta.file_name().and_then(|n| n.to_str()).unwrap_or("modulo");
        if nombre.starts_with('_') {
            continue;
        }

        let salida_cmd = match ruta.extension().and_then(|ext| ext.to_str()) {
            Some("py") => Command::new("python3").arg(&ruta).arg(argumento).output(),
            _ => Command::new(&ruta).arg(argumento).output(),
        };

        match salida_cmd {
            Ok(out) => {
                let texto = String::from_utf8_lossy(&out.stdout).trim().to_string();
                let err_txt = String::from_utf8_lossy(&out.stderr).trim().to_string();
                if out.status.success() {
                    registros.push(format!("[OK] {nombre}: {texto}"));
                } else {
                    registros.push(format!("[ERROR] {nombre} ({:?}): {err_txt}", out.status.code()));
                }
            }
            Err(e) => registros.push(format!("[FALLO] {nombre}: {e}")),
        }
    }

    if registros.is_empty() {
        registros.push("No se encontraron scripts en modulos/.".to_string());
    }
    registros
}
