// Viggo для Windows: окно приложения открывает сайт Viggo (вход, чат, кабинет).
// Без консольного окна в релизной сборке.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    tauri::Builder::default()
        .run(tauri::generate_context!())
        .expect("не удалось запустить Viggo");
}
