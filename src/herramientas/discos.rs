use std::fs::{self, File};
use std::io::{Read, Write};
use std::path::Path;
use std::time::Instant;
use sysinfo::Disks;

pub fn listar_discos() -> Vec<String> {
    let mut lineas = Vec::new();

    if let Ok(discos) = Disks::new_with_refreshed_list() {
        for disco in &discos {
            let nombre = disco.name().to_string_lossy();
            let punto_montaje = disco.mount_point().display();
            let sistema_arch = disco.file_system().to_string_lossy();
            let total_gb = disco.total_space() as f64 / 1_073_741_824.0;
            let libre_gb = disco.available_space() as f64 / 1_073_741_824.0;
            let usado_gb = total_gb - libre_gb;

            lineas.push(format!(
                "Disco '{}' ({}) [{}] -> Usado: {:.1} GB / Libre: {:.1} GB / Total: {:.1} GB",
                nombre, punto_montaje, sistema_arch, usado_gb, libre_gb, total_gb
            ));
        }
    } else {
        lineas.push("No se pudo consultar la lista de discos.".to_string());
    }

    if lineas.is_empty() {
        lineas.push("No se detectaron discos montados.".to_string());
    }
    lineas
}

pub fn prueba_rapida_lectura_escritura(carpeta_datos: &Path, tamano_mb: usize) -> Result<String, String> {
    let mb = tamano_mb.clamp(16, 1024);
    fs::create_dir_all(carpeta_datos)
        .map_err(|e| format!("No se pudo crear carpeta de datos: {e}"))?;

    let ruta_prueba = carpeta_datos.join("prueba_rendimiento.bin");
    let bloque = vec![0x5Au8; 1024 * 1024];

    let inicio_escritura = Instant::now();
    {
        let mut archivo = File::create(&ruta_prueba)
            .map_err(|e| format!("No se pudo crear archivo de prueba: {e}"))?;
        for _ in 0..mb {
            archivo
                .write_all(&bloque)
                .map_err(|e| format!("Error escribiendo prueba: {e}"))?;
        }
        archivo
            .sync_all()
            .map_err(|e| format!("Error sincronizando en disco: {e}"))?;
    }
    let seg_escritura = inicio_escritura.elapsed().as_secs_f64().max(0.0001);
    let vel_escritura = mb as f64 / seg_escritura;

    let inicio_lectura = Instant::now();
    {
        let mut archivo = File::open(&ruta_prueba)
            .map_err(|e| format!("No se pudo abrir archivo de prueba: {e}"))?;
        let mut buffer = vec![0u8; 1024 * 1024];
        let mut leido_total = 0usize;
        loop {
            let n = archivo
                .read(&mut buffer)
                .map_err(|e| format!("Error leyendo prueba: {e}"))?;
            if n == 0 {
                break;
            }
            leido_total += n;
        }
        let _ = leido_total;
    }
    let seg_lectura = inicio_lectura.elapsed().as_secs_f64().max(0.0001);
    let vel_lectura = mb as f64 / seg_lectura;

    let _ = fs::remove_file(&ruta_prueba);

    Ok(format!(
        "Prueba {} MB -> Escritura: {:.1} MB/s ({:.2}s) | Lectura: {:.1} MB/s ({:.2}s)",
        mb, vel_escritura, seg_escritura, vel_lectura, seg_lectura
    ))
}
