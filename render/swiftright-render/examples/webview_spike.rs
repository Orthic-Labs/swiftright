//! Spike: can a WebView2 page live inside a GPUI 0.2.2 window, take typing, and have GPUI draw a menu over it?
//! One run per setup, chosen by environment: SPIKE_BG=opaque|transparent, SPIKE_HOLE=0|1, and GPUI's own
//! GPUI_DISABLE_DIRECT_COMPOSITION, plus SPIKE_CLIP=1 to cut the menu out of the page's child window. It prints one JSON line and writes a BMP of the window. It clicks and types with
//! SendInput, so it refuses to run anywhere but a GitHub-hosted runner.

#[cfg(not(windows))]
fn main() {}

#[cfg(windows)]
fn main() {
    spike::main()
}

#[cfg(windows)]
mod spike {
    use std::cell::RefCell;
    use std::rc::Rc;
    use std::sync::atomic::{AtomicUsize, Ordering::SeqCst};
    use std::time::Duration;

    use gpui::{
        div, prelude::*, px, rgb, size, App, Application, AsyncApp, Bounds, Context, IntoElement,
        MouseButton, Render, Window, WindowBackgroundAppearance, WindowBounds, WindowOptions,
    };
    use raw_window_handle::{HasWindowHandle, RawWindowHandle};
    use webview2_com::Microsoft::Web::WebView2::Win32::*;
    use webview2_com::{
        CreateCoreWebView2ControllerCompletedHandler,
        CreateCoreWebView2EnvironmentCompletedHandler, ExecuteScriptCompletedHandler,
    };
    use windows::core::{HSTRING, PCWSTR};
    use windows::Win32::Foundation::{HWND, POINT, RECT};
    use windows::Win32::Graphics::Gdi::*;
    use windows::Win32::UI::Input::KeyboardAndMouse::*;
    use windows::Win32::UI::WindowsAndMessaging::{
        GetWindow, SetCursorPos, SetForegroundWindow, GW_CHILD,
    };

    static MENU_CLICKS: AtomicUsize = AtomicUsize::new(0);

    // Logical window coordinates.
    const W: f32 = 640.0;
    const H: f32 = 480.0;
    const WEB: (f32, f32, f32, f32) = (100.0, 100.0, 440.0, 320.0); // x, y, width, height
    const MENU: (f32, f32, f32, f32) = (60.0, 70.0, 200.0, 150.0); // overlaps the page's top left
    const INPUT_AT: (f32, f32) = (350.0, 280.0); // inside the page's text box
    const MENU_AT: (f32, f32) = (150.0, 150.0); // inside both the menu and the page
    const WEB_AT: (f32, f32) = (450.0, 370.0); // page only
    const CHROME_AT: (f32, f32) = (20.0, 20.0); // GPUI only
    const BESIDE_AT: (f32, f32) = (80.0, 85.0); // menu only: the control click

    const HTML: &str = "<body style='margin:0;background:#00ff00'>\
        <input id='t' style='position:absolute;left:150px;top:160px;width:200px;height:40px'>\
        <script>window.clicks=0;onmousedown=()=>window.clicks++</script></body>";

    struct Shell {
        hole: bool,
    }

    fn block(x: f32, y: f32, w: f32, h: f32, color: u32) -> gpui::Div {
        div()
            .absolute()
            .left(px(x))
            .top(px(y))
            .w(px(w))
            .h(px(h))
            .bg(rgb(color))
    }

    impl Render for Shell {
        fn render(&mut self, _: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
            let grey = 0x808080;
            let mut root = div().size_full().relative();
            if self.hole {
                let (x, y, w, h) = WEB;
                root = root
                    .child(block(0.0, 0.0, W, y, grey))
                    .child(block(0.0, y + h, W, H - y - h, grey))
                    .child(block(0.0, y, x, h, grey))
                    .child(block(x + w, y, W - x - w, h, grey));
            } else {
                root = root.child(block(0.0, 0.0, W, H, grey));
            }
            root.child(
                block(MENU.0, MENU.1, MENU.2, MENU.3, 0xff0000).on_mouse_down(
                    MouseButton::Left,
                    |_, _, _| {
                        MENU_CLICKS.fetch_add(1, SeqCst);
                    },
                ),
            )
        }
    }

    type Slot = Rc<RefCell<Option<ICoreWebView2Controller>>>;

    /// Removes the menu's rectangle from the page's child window, so pixels and clicks there belong to the parent.
    fn cut_menu_out(parent: HWND, scale: f32) {
        let px = |v: f32| (v * scale) as i32;
        unsafe {
            let child = GetWindow(parent, GW_CHILD).expect("no child window");
            let keep = CreateRectRgn(0, 0, px(WEB.2), px(WEB.3));
            let cut = CreateRectRgn(
                px(MENU.0 - WEB.0),
                px(MENU.1 - WEB.1),
                px(MENU.0 + MENU.2 - WEB.0),
                px(MENU.1 + MENU.3 - WEB.1),
            );
            CombineRgn(Some(keep), Some(keep), Some(cut), RGN_DIFF);
            assert!(
                SetWindowRgn(child, Some(keep), true) != 0,
                "SetWindowRgn failed"
            );
            let _ = DeleteObject(cut.into());
        }
    }

    fn create_webview(hwnd: HWND, scale: f32, slot: Slot) {
        let on_environment = CreateCoreWebView2EnvironmentCompletedHandler::create(Box::new(
            move |result, environment| {
                result?;
                let environment = environment.expect("no environment");
                let slot = slot.clone();
                let on_controller = CreateCoreWebView2ControllerCompletedHandler::create(Box::new(
                    move |result, controller| {
                        result?;
                        let controller = controller.expect("no controller");
                        let (x, y, w, h) = WEB;
                        unsafe {
                            controller.SetBounds(RECT {
                                left: (x * scale) as i32,
                                top: (y * scale) as i32,
                                right: ((x + w) * scale) as i32,
                                bottom: ((y + h) * scale) as i32,
                            })?;
                            controller.SetIsVisible(true)?;
                            controller
                                .CoreWebView2()?
                                .NavigateToString(PCWSTR::from_raw(HSTRING::from(HTML).as_ptr()))?;
                        }
                        if std::env::var("SPIKE_CLIP").is_ok_and(|v| v == "1") {
                            cut_menu_out(hwnd, scale);
                        }
                        *slot.borrow_mut() = Some(controller);
                        Ok(())
                    },
                ));
                unsafe { environment.CreateCoreWebView2Controller(hwnd, &on_controller) }
            },
        ));
        unsafe {
            CreateCoreWebView2EnvironmentWithOptions(
                PCWSTR::null(),
                PCWSTR::null(),
                None::<&ICoreWebView2EnvironmentOptions>,
                &on_environment,
            )
        }
        .expect("WebView2 runtime missing");
    }

    fn screen_point(hwnd: HWND, scale: f32, at: (f32, f32)) -> POINT {
        let mut p = POINT {
            x: (at.0 * scale) as i32,
            y: (at.1 * scale) as i32,
        };
        let _ = unsafe { ClientToScreen(hwnd, &mut p) };
        p
    }

    fn click(hwnd: HWND, scale: f32, at: (f32, f32)) {
        let p = screen_point(hwnd, scale, at);
        let button = |flags| INPUT {
            r#type: INPUT_MOUSE,
            Anonymous: INPUT_0 {
                mi: MOUSEINPUT {
                    dwFlags: flags,
                    ..Default::default()
                },
            },
        };
        unsafe {
            let _ = SetCursorPos(p.x, p.y);
            SendInput(
                &[button(MOUSEEVENTF_LEFTDOWN), button(MOUSEEVENTF_LEFTUP)],
                size_of::<INPUT>() as i32,
            );
        }
    }

    fn type_text(text: &str) {
        for unit in text.encode_utf16() {
            let key = |flags| INPUT {
                r#type: INPUT_KEYBOARD,
                Anonymous: INPUT_0 {
                    ki: KEYBDINPUT {
                        wScan: unit,
                        dwFlags: flags,
                        ..Default::default()
                    },
                },
            };
            unsafe {
                SendInput(
                    &[
                        key(KEYEVENTF_UNICODE),
                        key(KEYEVENTF_UNICODE | KEYEVENTF_KEYUP),
                    ],
                    size_of::<INPUT>() as i32,
                );
            }
        }
    }

    /// The client area as it is on screen, as a top-down 32-bit BGRA buffer.
    fn capture(hwnd: HWND, scale: f32) -> (i32, i32, Vec<u8>) {
        let (w, h) = ((W * scale) as i32, (H * scale) as i32);
        let origin = screen_point(hwnd, scale, (0.0, 0.0));
        let mut pixels = vec![0u8; (w * h * 4) as usize];
        unsafe {
            let screen = GetDC(None);
            let memory = CreateCompatibleDC(Some(screen));
            let bitmap = CreateCompatibleBitmap(screen, w, h);
            let previous = SelectObject(memory, bitmap.into());
            BitBlt(
                memory,
                0,
                0,
                w,
                h,
                Some(screen),
                origin.x,
                origin.y,
                SRCCOPY | CAPTUREBLT,
            )
            .expect("BitBlt");
            SelectObject(memory, previous);
            let mut info = BITMAPINFO {
                bmiHeader: BITMAPINFOHEADER {
                    biSize: size_of::<BITMAPINFOHEADER>() as u32,
                    biWidth: w,
                    biHeight: -h,
                    biPlanes: 1,
                    biBitCount: 32,
                    ..Default::default()
                },
                ..Default::default()
            };
            GetDIBits(
                memory,
                bitmap,
                0,
                h as u32,
                Some(pixels.as_mut_ptr().cast()),
                &mut info,
                DIB_RGB_COLORS,
            );
            let _ = DeleteObject(bitmap.into());
            let _ = DeleteDC(memory);
            ReleaseDC(None, screen);
        }
        (w, h, pixels)
    }

    fn write_bmp(path: &str, (w, h, pixels): &(i32, i32, Vec<u8>)) {
        let mut out = b"BM".to_vec();
        out.extend((54 + pixels.len() as u32).to_le_bytes());
        out.extend(0u32.to_le_bytes());
        out.extend(54u32.to_le_bytes());
        out.extend(40u32.to_le_bytes());
        out.extend(w.to_le_bytes());
        out.extend((-h).to_le_bytes());
        out.extend(1u16.to_le_bytes());
        out.extend(32u16.to_le_bytes());
        out.extend([0u8; 24]);
        out.extend(pixels);
        std::fs::write(path, out).expect("write bmp");
    }

    fn color((w, _, pixels): &(i32, i32, Vec<u8>), scale: f32, at: (f32, f32)) -> String {
        let i = (((at.1 * scale) as i32 * w + (at.0 * scale) as i32) * 4) as usize;
        format!(
            "#{:02x}{:02x}{:02x}",
            pixels[i + 2],
            pixels[i + 1],
            pixels[i]
        )
    }

    async fn wait(cx: &mut AsyncApp, ms: u64) {
        cx.background_executor()
            .timer(Duration::from_millis(ms))
            .await;
    }

    async fn drive(cx: &mut AsyncApp, hwnd: HWND, scale: f32, slot: Slot, mode: String) {
        wait(cx, 10_000).await;
        unsafe {
            let _ = SetForegroundWindow(hwnd);
        }
        wait(cx, 1_000).await;
        let shot = capture(hwnd, scale);
        write_bmp(&format!("{mode}.bmp"), &shot);
        click(hwnd, scale, INPUT_AT);
        wait(cx, 1_000).await;
        type_text("hi");
        wait(cx, 1_000).await;
        click(hwnd, scale, MENU_AT);
        wait(cx, 1_000).await;
        let over_page = MENU_CLICKS.load(SeqCst);
        click(hwnd, scale, BESIDE_AT);
        wait(cx, 1_000).await;

        let answer = Rc::new(RefCell::new(String::from("null")));
        let controller = slot.borrow().clone();
        if let Some(controller) = &controller {
            let answer = answer.clone();
            let handler = ExecuteScriptCompletedHandler::create(Box::new(move |result, json| {
                result?;
                *answer.borrow_mut() = json;
                Ok(())
            }));
            let script = HSTRING::from("[document.getElementById('t').value, window.clicks]");
            unsafe {
                controller
                    .CoreWebView2()
                    .and_then(|view| {
                        view.ExecuteScript(PCWSTR::from_raw(script.as_ptr()), &handler)
                    })
                    .expect("ExecuteScript");
            }
        }
        wait(cx, 2_000).await;
        println!(
            "{{\"mode\":\"{mode}\",\"webview\":{},\"chrome\":\"{}\",\"page\":\"{}\",\"menu_over_page\":\"{}\",\"page_typed_and_clicks\":{},\"menu_clicks_over_page\":{over_page},\"menu_clicks_beside_page\":{}}}",
            controller.is_some(),
            color(&shot, scale, CHROME_AT),
            color(&shot, scale, WEB_AT),
            color(&shot, scale, MENU_AT),
            answer.borrow(),
            MENU_CLICKS.load(SeqCst) - over_page,
        );
        std::process::exit(0);
    }

    pub fn main() {
        assert!(
            std::env::var_os("GITHUB_ACTIONS").is_some(),
            "this spike sends real input: hosted runner only"
        );
        let mode = std::env::var("SPIKE_NAME").unwrap_or_else(|_| "spike".into());
        let transparent = std::env::var("SPIKE_BG").is_ok_and(|v| v == "transparent");
        let hole = std::env::var("SPIKE_HOLE").is_ok_and(|v| v == "1");
        Application::new().run(move |cx: &mut App| {
            let bounds = Bounds::centered(None, size(px(W), px(H)), cx);
            let opened = cx.open_window(
                WindowOptions {
                    window_bounds: Some(WindowBounds::Windowed(bounds)),
                    window_background: if transparent {
                        WindowBackgroundAppearance::Transparent
                    } else {
                        WindowBackgroundAppearance::Opaque
                    },
                    ..Default::default()
                },
                |window, cx| {
                    let handle =
                        HasWindowHandle::window_handle(window).expect("no native window handle");
                    let RawWindowHandle::Win32(win32) = handle.as_raw() else {
                        panic!("not a Win32 window")
                    };
                    let hwnd = HWND(win32.hwnd.get() as *mut core::ffi::c_void);
                    let scale = window.scale_factor();
                    let slot: Slot = Rc::default();
                    create_webview(hwnd, scale, slot.clone());
                    let mode = mode.clone();
                    cx.spawn(async move |cx: &mut AsyncApp| {
                        drive(cx, hwnd, scale, slot, mode).await
                    })
                    .detach();
                    cx.new(|_| Shell { hole })
                },
            );
            opened.expect("open_window failed");
        });
    }
}
