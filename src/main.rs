use eframe::egui;

mod herramientas;
mod ui;

fn main() -> eframe::Result<()> {
    let opciones = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default().with_inner_size([880.0, 580.0]),
        ..Default::default()
    };
    eframe::run_native(
        "Funkanux",
        opciones,
        Box::new(|_cc| Ok(Box::new(ui::ventana::FunkanuxApp::default()))),
    )
}
