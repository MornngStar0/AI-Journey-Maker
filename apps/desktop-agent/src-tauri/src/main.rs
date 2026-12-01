#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod platform_adapters;

#[tauri::command]
fn get_platform_capabilities() -> platform_adapters::PlatformCapabilities {
    platform_adapters::detect_capabilities()
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![get_platform_capabilities])
        .run(tauri::generate_context!())
        .expect("error while running AI Journey Maker Desktop Agent");
}
