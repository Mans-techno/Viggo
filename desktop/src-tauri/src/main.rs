// Viggo для Windows.
// Интерфейс (вход, чат, настройки) зашит в установщик (client/dist) и открывается локально,
// сайт не загружается. С сервером приложение говорит только через API.
// Ссылки наружу (Telegram и т. п.) открываются в браузере системы, а не в окне Viggo.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{fs, thread, time::Duration};
use tauri::{Manager, WebviewUrl, WebviewWindowBuilder};
use tauri_plugin_notification::NotificationExt;

const VERSION_URL: &str = "https://viggo-blue.vercel.app/api/app/version/";

/// Номер этой сборки (CI передаёт его как VIGGO_BUILD); без него уведомлений нет.
fn installed_build() -> u64 {
    option_env!("VIGGO_BUILD").and_then(|v| v.parse().ok()).unwrap_or(u64::MAX)
}

/// Раз в 6 часов, пока Viggo открыт, спрашиваем сервер о новой версии
/// и показываем уведомление Windows. Об одной версии — один раз.
fn watch_updates(app: tauri::AppHandle) {
    thread::spawn(move || loop {
        if let Ok(resp) = ureq::get(VERSION_URL).timeout(Duration::from_secs(15)).call() {
            if let Ok(text) = resp.into_string() {
                if let Ok(v) = serde_json::from_str::<serde_json::Value>(&text) {
                    let latest = v["build"].as_u64().unwrap_or(0);
                    let mark = app.path().app_data_dir().ok().map(|d| d.join("notified_build"));
                    let notified = mark.as_ref().and_then(|p| fs::read_to_string(p).ok())
                        .and_then(|t| t.trim().parse::<u64>().ok()).unwrap_or(0);
                    if latest > installed_build() && latest > notified {
                        let _ = app.notification().builder()
                            .title("Вышла новая версия Viggo")
                            .body(format!("Версия 0.3.{latest}. Скачать: Настройки → О приложении → «Обновить»."))
                            .show();
                        if let Some(p) = mark {
                            let _ = p.parent().map(fs::create_dir_all);
                            let _ = fs::write(p, latest.to_string());
                        }
                    }
                }
            }
        }
        thread::sleep(Duration::from_secs(6 * 3600));
    });
}

fn is_own(url: &tauri::Url) -> bool {
    match url.scheme() {
        "tauri" => true,
        "http" | "https" => matches!(url.host_str(), Some("tauri.localhost") | Some("localhost")),
        _ => false,
    }
}

fn show_window(app: &tauri::AppHandle) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.unminimize();
        let _ = w.show();
        let _ = w.set_focus();
    }
}

fn main() {
    tauri::Builder::default()
        // Первым: ссылка viggo:// («Вернуться в Viggo» в браузере) запускает вторую копию программы,
        // а она только поднимает уже открытое окно и закрывается. Поэтому и Viggo всегда один.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| show_window(app)))
        .plugin(tauri_plugin_deep_link::init())
        .plugin(tauri_plugin_notification::init())
        .setup(|app| {
            watch_updates(app.handle().clone());
            WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("Viggo")
                // Как приложение в телефоне: узкое окно с мобильным интерфейсом. Можно растянуть —
                // тогда появятся боковая панель диалогов и контекст обучения.
                .inner_size(460.0, 860.0)
                .min_inner_size(380.0, 620.0)
                .center()
                .theme(Some(tauri::Theme::Dark))
                .background_color(tauri::window::Color(10, 10, 11, 255))
                // Файлы, перетащенные в окно, получает сам чат (вложения), а не система окна
                .disable_drag_drop_handler()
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
