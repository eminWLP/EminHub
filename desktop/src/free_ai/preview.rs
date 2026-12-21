//! Native, bounded preview. Sending requires the button in this window.
use eminhub_desktop::Result;
use std::{
    mem::size_of,
    ptr::{null, null_mut},
    sync::OnceLock,
};
use windows_sys::{
    Win32::{
        Foundation::{HWND, LPARAM, LRESULT, POINT, RECT, WPARAM},
        Graphics::Gdi::{
            COLOR_WINDOW, DEFAULT_GUI_FONT, GetMonitorInfoW, GetStockObject,
            MONITOR_DEFAULTTONEAREST, MONITORINFO, MonitorFromPoint,
        },
        System::LibraryLoader::GetModuleHandleW,
        UI::WindowsAndMessaging::*,
    },
    core::w,
};

const CLASS: windows_sys::core::PCWSTR = w!("EminHub.ExternalPreview");
const TITLE: windows_sys::core::PCWSTR = w!("OpenRouter · Gönderilecek metin");
const EDIT_ID: isize = 100;
// Avoid IDOK/IDCANCEL so dialog keyboard defaults cannot approve a send.
const SEND_ID: isize = 101;
const CANCEL_ID: isize = 102;
const BAD: &str = "Yerel önizleme açılamadı. Gönderim yapılmadı.";

fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(Some(0)).collect()
}

fn windows_lines(text: &str) -> String {
    text.replace("\r\n", "\n")
        .replace('\r', "\n")
        .replace('\n', "\r\n")
}

fn work_area() -> Result<RECT> {
    // The monitor and its work area are read from Windows for this invocation.
    unsafe {
        let mut point = POINT::default();
        if GetCursorPos(&mut point) == 0 {
            return Err(BAD);
        }
        let monitor = MonitorFromPoint(point, MONITOR_DEFAULTTONEAREST);
        let mut info = MONITORINFO {
            cbSize: size_of::<MONITORINFO>() as u32,
            ..Default::default()
        };
        if monitor.is_null() || GetMonitorInfoW(monitor, &mut info) == 0 {
            return Err(BAD);
        }
        Ok(info.rcWork)
    }
}

unsafe extern "system" fn window_proc(hwnd: HWND, msg: u32, wp: WPARAM, lp: LPARAM) -> LRESULT {
    // The pointer belongs to show() and stays live until this window is destroyed.
    unsafe {
        match msg {
            WM_NCCREATE => {
                let create = &*(lp as *const CREATESTRUCTW);
                SetWindowLongPtrW(hwnd, GWLP_USERDATA, create.lpCreateParams as isize);
            }
            WM_COMMAND
                if (wp & 0xffff) as isize == SEND_ID || (wp & 0xffff) as isize == CANCEL_ID =>
            {
                let result = GetWindowLongPtrW(hwnd, GWLP_USERDATA) as *mut bool;
                if !result.is_null() {
                    *result = (wp & 0xffff) as isize == SEND_ID;
                }
                DestroyWindow(hwnd);
                return 0;
            }
            WM_CLOSE => {
                DestroyWindow(hwnd);
                return 0;
            }
            _ => {}
        }
        DefWindowProcW(hwnd, msg, wp, lp)
    }
}

#[allow(clippy::too_many_arguments)]
unsafe fn child(
    parent: HWND,
    instance: *mut std::ffi::c_void,
    class: windows_sys::core::PCWSTR,
    title: windows_sys::core::PCWSTR,
    style: u32,
    x: i32,
    y: i32,
    width: i32,
    height: i32,
    id: isize,
) -> HWND {
    // The class and title pointers remain live for the synchronous creation call.
    unsafe {
        CreateWindowExW(
            0,
            class,
            title,
            WS_CHILD | WS_VISIBLE | style,
            x,
            y,
            width,
            height,
            parent,
            id as usize as HMENU,
            instance,
            null(),
        )
    }
}

pub fn show(text: &str) -> Result<bool> {
    static REGISTERED: OnceLock<bool> = OnceLock::new();
    let area = work_area()?;
    let width = (area.right - area.left - 24).min(720);
    let height = (area.bottom - area.top - 24).min(560);
    if width < 260 || height < 180 {
        return Err(BAD);
    }
    // All handles are owned by this thread. Child handles die with the parent.
    unsafe {
        let instance = GetModuleHandleW(null());
        if instance.is_null() {
            return Err(BAD);
        }
        if !*REGISTERED.get_or_init(|| {
            let class = WNDCLASSW {
                lpfnWndProc: Some(window_proc),
                hInstance: instance,
                hbrBackground: (COLOR_WINDOW + 1) as usize as _,
                lpszClassName: CLASS,
                ..Default::default()
            };
            RegisterClassW(&class) != 0
        }) {
            return Err(BAD);
        }
        let mut approved = false;
        let hwnd = CreateWindowExW(
            WS_EX_DLGMODALFRAME,
            CLASS,
            TITLE,
            WS_CAPTION | WS_SYSMENU,
            area.left + (area.right - area.left - width) / 2,
            area.top + (area.bottom - area.top - height) / 2,
            width,
            height,
            null_mut(),
            null_mut(),
            instance,
            (&raw mut approved).cast(),
        );
        if hwnd.is_null() {
            return Err(BAD);
        }
        let mut client = RECT::default();
        if GetClientRect(hwnd, &mut client) == 0 {
            DestroyWindow(hwnd);
            return Err(BAD);
        }
        let w = client.right;
        let h = client.bottom;
        let label = wide(
            "Metin OpenRouter ve seçtiği modele iletilecek. Sağlayıcı verileri saklayabilir.\nMetnin tamamını aşağıdan inceleyebilirsin.",
        );
        let content = wide(&windows_lines(text));
        let controls = [
            child(
                hwnd,
                instance,
                w!("STATIC"),
                label.as_ptr(),
                0,
                12,
                8,
                w - 24,
                42,
                0,
            ),
            child(
                hwnd,
                instance,
                w!("EDIT"),
                content.as_ptr(),
                WS_BORDER
                    | WS_VSCROLL
                    | WS_TABSTOP
                    | ES_MULTILINE as u32
                    | ES_AUTOVSCROLL as u32
                    | ES_READONLY as u32
                    | ES_NOHIDESEL as u32,
                12,
                54,
                w - 24,
                h - 110,
                EDIT_ID,
            ),
            child(
                hwnd,
                instance,
                w!("BUTTON"),
                w!("Gönder"),
                WS_TABSTOP | BS_PUSHBUTTON as u32,
                w - 216,
                h - 44,
                96,
                30,
                SEND_ID,
            ),
            child(
                hwnd,
                instance,
                w!("BUTTON"),
                w!("İptal"),
                WS_TABSTOP | BS_DEFPUSHBUTTON as u32,
                w - 108,
                h - 44,
                96,
                30,
                CANCEL_ID,
            ),
        ];
        if controls.iter().any(|c| c.is_null()) {
            DestroyWindow(hwnd);
            return Err(BAD);
        }
        let font = GetStockObject(DEFAULT_GUI_FONT) as usize;
        for control in controls {
            SendMessageW(control, WM_SETFONT, font, 1);
        }
        ShowWindow(hwnd, SW_SHOW);
        let mut message = MSG::default();
        while IsWindow(hwnd) != 0 {
            let status = GetMessageW(&mut message, null_mut(), 0, 0);
            if status <= 0 {
                DestroyWindow(hwnd);
                return Err(BAD);
            }
            if message.message == WM_KEYDOWN && message.wParam == 27 {
                DestroyWindow(hwnd);
                break;
            }
            if IsDialogMessageW(hwnd, &message) == 0 {
                TranslateMessage(&message);
                DispatchMessageW(&message);
            }
        }
        Ok(approved)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        thread,
        time::{Duration, Instant},
    };

    #[test]
    fn long_preview_fits_scrolls_to_last_line_and_cancels() {
        let text = "A\n".repeat(299) + "Z\n";
        assert_eq!(text.chars().count(), 600);
        let input = text.clone();
        let worker = thread::spawn(move || show(&input));
        let deadline = Instant::now() + Duration::from_secs(10);
        let hwnd = loop {
            let hwnd = unsafe { FindWindowW(CLASS, TITLE) };
            if !hwnd.is_null() && unsafe { IsWindowVisible(hwnd) != 0 } {
                break hwnd;
            }
            assert!(Instant::now() < deadline, "Önizleme açılamadı");
            thread::sleep(Duration::from_millis(20));
        };
        let area = work_area().expect("Çalışma alanı alınamadı");
        let (rect, cancel_rect, send_rect, content, first_line, last_y, edit_height) = unsafe {
            let edit = GetDlgItem(hwnd, EDIT_ID as i32);
            let cancel = GetDlgItem(hwnd, CANCEL_ID as i32);
            let send = GetDlgItem(hwnd, SEND_ID as i32);
            let mut rect = RECT::default();
            let mut cancel_rect = RECT::default();
            let mut send_rect = RECT::default();
            GetWindowRect(hwnd, &mut rect);
            GetWindowRect(cancel, &mut cancel_rect);
            GetWindowRect(send, &mut send_rect);
            let mut buf = vec![0u16; 2048];
            let len = SendMessageW(edit, WM_GETTEXT, buf.len(), buf.as_mut_ptr() as isize) as usize;
            // EM_SETSEL, EM_SCROLLCARET, EM_LINESCROLL and EM_GETFIRSTVISIBLELINE.
            SendMessageW(edit, 0x00b1, len, len as isize);
            SendMessageW(edit, 0x00b7, 0, 0);
            SendMessageW(edit, 0x00b6, 0, 1000);
            let first = SendMessageW(edit, 0x00ce, 0, 0);
            // EM_POSFROMCHAR reports the position of the final non-newline character.
            let pos = SendMessageW(edit, 0x00d6, len - 3, 0);
            let last_y = ((pos >> 16) as u16) as i16;
            let mut edit_rect = RECT::default();
            GetClientRect(edit, &mut edit_rect);
            PostMessageW(hwnd, WM_COMMAND, CANCEL_ID as usize, 0);
            (
                rect,
                cancel_rect,
                send_rect,
                String::from_utf16_lossy(&buf[..len]),
                first,
                last_y,
                edit_rect.bottom,
            )
        };
        assert_eq!(worker.join().expect("Önizleme işçisi durdu"), Ok(false));
        let inside = |r: RECT| {
            r.left >= area.left
                && r.top >= area.top
                && r.right <= area.right
                && r.bottom <= area.bottom
        };
        assert!(inside(rect) && inside(cancel_rect) && inside(send_rect));
        assert_eq!(content, windows_lines(&text));
        assert!(first_line > 0, "Son satıra kaydırılamadı");
        assert!(
            last_y >= 0 && i32::from(last_y) < edit_height,
            "Son karakter görünür değil"
        );
    }
}
