use serde::Serialize;

#[derive(Serialize)]
pub struct PlatformCapabilities {
    pub os: &'static str,
    pub screen_capture_api: &'static str,
    pub accessibility_api: &'static str,
    pub supports_window_metadata: bool,
    pub supports_ui_automation: bool,
    pub covert_capture_prohibited: bool,
}

pub fn detect_capabilities() -> PlatformCapabilities {
    #[cfg(target_os = "windows")]
    return PlatformCapabilities {
        os: "windows",
        screen_capture_api: "Windows.Graphics.Capture",
        accessibility_api: "UI Automation (UIA)",
        supports_window_metadata: true,
        supports_ui_automation: true,
        covert_capture_prohibited: true,
    };

    #[cfg(target_os = "macos")]
    return PlatformCapabilities {
        os: "macos",
        screen_capture_api: "ScreenCaptureKit",
        accessibility_api: "AXUIElement",
        supports_window_metadata: true,
        supports_ui_automation: true,
        covert_capture_prohibited: true,
    };

    #[cfg(target_os = "linux")]
    return PlatformCapabilities {
        os: "linux",
        screen_capture_api: "PipeWire / xdg-desktop-portal",
        accessibility_api: "AT-SPI2",
        supports_window_metadata: true,
        supports_ui_automation: false,
        covert_capture_prohibited: true,
    };
}
