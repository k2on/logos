//! The WebAssembly interface: plain exported functions over linear memory,
//! so any host can drive it (browsers, Node, Deno, Bun, wasmtime, …) with
//! no generated glue. `js/glassicon.js` wraps it for JavaScript.
//!
//! 1. `glassicon_alloc(len)` → pointer; copy a path or file's bytes there.
//! 2. `glassicon_add_file(path_ptr, path_len, data_ptr, data_len)` for
//!    `icon.json` and each asset (it frees nothing; the module keeps copies).
//! 3. `glassicon_render(size, appearance, mask)` → 0 on success. appearance:
//!    0 light, 1 dark, 2 tinted. The PNG (or the error text, on failure) is
//!    at `glassicon_output_ptr()`, `glassicon_output_len()` bytes long.
//! 4. `glassicon_free(ptr, len)` for buffers you allocated; `glassicon_reset()`
//!    forgets the files.

use crate::{render_png, Appearance, Bundle, Options};
use std::cell::RefCell;

thread_local! {
    static BUNDLE: RefCell<Bundle> = RefCell::new(Bundle::default());
    static OUTPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
}

#[no_mangle]
pub extern "C" fn glassicon_alloc(len: usize) -> *mut u8 {
    let mut v = Vec::<u8>::with_capacity(len.max(1));
    let p = v.as_mut_ptr();
    std::mem::forget(v);
    p
}

/// # Safety
/// `ptr` and `len` must come from one `glassicon_alloc` call.
#[no_mangle]
pub unsafe extern "C" fn glassicon_free(ptr: *mut u8, len: usize) {
    drop(Vec::from_raw_parts(ptr, 0, len.max(1)));
}

/// # Safety
/// Both ranges must be readable memory of the given lengths.
#[no_mangle]
pub unsafe extern "C" fn glassicon_add_file(path: *const u8, path_len: usize, data: *const u8, data_len: usize) -> i32 {
    let path = String::from_utf8_lossy(std::slice::from_raw_parts(path, path_len)).into_owned();
    let bytes = std::slice::from_raw_parts(data, data_len).to_vec();
    match BUNDLE.with(|b| b.borrow_mut().add(&path, bytes)) {
        Ok(()) => 0,
        Err(e) => {
            OUTPUT.with(|o| *o.borrow_mut() = e.into_bytes());
            1
        }
    }
}

#[no_mangle]
pub extern "C" fn glassicon_reset() {
    BUNDLE.with(|b| *b.borrow_mut() = Bundle::default());
    OUTPUT.with(|o| o.borrow_mut().clear());
}

#[no_mangle]
pub extern "C" fn glassicon_render(size: u32, appearance: u32, mask: u32) -> i32 {
    let opts = Options {
        size: size as usize,
        appearance: match appearance {
            1 => Appearance::Dark,
            2 => Appearance::Tinted,
            _ => Appearance::Light,
        },
        mask: mask != 0,
        ..Options::default()
    };
    let result = BUNDLE.with(|b| render_png(&b.borrow(), &opts));
    let (code, bytes) = match result {
        Ok(png) => (0, png),
        Err(e) => (1, e.into_bytes()),
    };
    OUTPUT.with(|o| *o.borrow_mut() = bytes);
    code
}

#[no_mangle]
pub extern "C" fn glassicon_output_ptr() -> *const u8 {
    OUTPUT.with(|o| o.borrow().as_ptr())
}

#[no_mangle]
pub extern "C" fn glassicon_output_len() -> usize {
    OUTPUT.with(|o| o.borrow().len())
}
