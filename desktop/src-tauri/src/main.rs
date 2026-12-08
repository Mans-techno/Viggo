// Viggo для Windows.
// Интерфейс (вход, чат, настройки) зашит в установщик (client/dist) и открывается локально,
// сайт не загружается. С сервером приложение говорит только через API.
// Ссылки наружу (Telegram и т. п.) открываются в браузере системы, а не в окне Viggo.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri::{WebviewUrl, WebviewWindowBuilder};

fn is_own(url: &tauri::Url) -> bool {
    match url.scheme() {
        "tauri" => true,
        "http" | "https" => matches!(url.host_str(), Some("tauri.localhost") | Some("localhost")),
        _ => false,
    }
}

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("Viggo")
                .inner_size(1200.0, 800.0)
                .min_inner_size(380.0, 560.0)
                .center()
                .background_color(tauri::window::Color(10, 10, 11, 255))
                .on_navigation(|url| {
                    if is_own(url) {
                        return true;
                    }
                    if matches!(url.scheme(), "https" | "http" | "tg" | "mailto") {
                        let _ = open::that_detached(url.as_str());
                    }
                    false
                })
                .build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("не удалось запустить Viggo");
}
