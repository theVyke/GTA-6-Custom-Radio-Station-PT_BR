// SPDX-License-Identifier: GPL-3.0-or-later
//! Private bridge between the VISE radio tick and the game's native Settings app.
//! UI callbacks never touch radio.ini, media, audio, or mutable C++ state.
#![cfg_attr(test, allow(dead_code))]
mod host;
mod native_screen;
mod pause_entries;

use std::cell::UnsafeCell;
use std::collections::VecDeque;
#[cfg(not(test))]
use std::ffi::CString;
use std::ffi::{CStr, c_char};
use std::sync::{
    Mutex,
    atomic::{AtomicBool, AtomicU8, AtomicUsize, Ordering},
};

const UI_LABEL_CAP: usize = 256;
const UI_LABEL_RINGS: usize = 4;

pub(crate) struct UiLabelSlot {
    default: &'static CStr,
    active: AtomicU8,
    bufs: UnsafeCell<[[u8; UI_LABEL_CAP]; UI_LABEL_RINGS]>,
}

// SAFETY: writers serialize under `UI_LABELS_LOCK` and write only into an inactive ring slot
// before publishing `active` with Release ordering; readers only read `active` with Acquire
// ordering (0 = static `default`, 1..=UI_LABEL_RINGS = immutable published ring buffer).
unsafe impl Sync for UiLabelSlot {}

impl UiLabelSlot {
    pub(crate) const fn new(default: &'static CStr) -> Self {
        Self {
            default,
            active: AtomicU8::new(0),
            bufs: UnsafeCell::new([[0u8; UI_LABEL_CAP]; UI_LABEL_RINGS]),
        }
    }

    pub(crate) fn cstr(&'static self) -> &'static CStr {
        let cur = self.active.load(Ordering::Acquire);
        if cur == 0 {
            return self.default;
        }
        let idx = usize::from(cur - 1) % UI_LABEL_RINGS;
        unsafe {
            let ptr = self
                .bufs
                .get()
                .cast::<[u8; UI_LABEL_CAP]>()
                .add(idx)
                .cast::<c_char>();
            CStr::from_ptr(ptr)
        }
    }

    unsafe fn write_locked(&self, bytes: &[u8]) {
        let cur = self.active.load(Ordering::Relaxed);
        let next_idx = if cur == 0 {
            0
        } else {
            usize::from(cur) % UI_LABEL_RINGS
        };
        unsafe {
            let dst = self
                .bufs
                .get()
                .cast::<[u8; UI_LABEL_CAP]>()
                .add(next_idx)
                .cast::<u8>();
            std::ptr::copy_nonoverlapping(bytes.as_ptr(), dst, bytes.len());
            dst.add(bytes.len()).write(0);
        }
        self.active.store((next_idx + 1) as u8, Ordering::Release);
    }

    fn reset_locked(&self) {
        self.active.store(0, Ordering::Release);
    }
}

pub(crate) struct UiLabelSet {
    pub(crate) radio_row: UiLabelSlot,
    pub(crate) screen_title: UiLabelSlot,
    pub(crate) exit_row: UiLabelSlot,
    lock: Mutex<()>,
}

impl UiLabelSet {
    pub(crate) const fn new() -> Self {
        Self {
            radio_row: UiLabelSlot::new(c"Custom Radio Settings"),
            screen_title: UiLabelSlot::new(c"CUSTOM RADIO SETTINGS"),
            exit_row: UiLabelSlot::new(c"Exit Game"),
            lock: Mutex::new(()),
        }
    }

    pub(crate) fn validate_one(bytes: &[u8]) -> Option<&str> {
        if bytes.is_empty() || bytes.len() >= UI_LABEL_CAP {
            return None;
        }
        if bytes.iter().any(|&b| b == 0 || b < 0x20 || b == 0x7F) {
            return None;
        }
        let s = std::str::from_utf8(bytes).ok()?;
        if s.trim().is_empty() {
            return None;
        }
        Some(s)
    }

    pub(crate) fn apply(&self, radio: &[u8], title: &[u8], exit: &[u8]) -> bool {
        let (Some(r), Some(_t), Some(e)) = (
            Self::validate_one(radio),
            Self::validate_one(title),
            Self::validate_one(exit),
        ) else {
            return false;
        };
        if r == e
            || r.eq_ignore_ascii_case(e)
            || r.eq_ignore_ascii_case("Settings")
            || r == "Configurações"
            || r == "CONFIGURAÇÕES"
        {
            return false;
        }
        let _guard = self.lock.lock().unwrap_or_else(|err| err.into_inner());
        unsafe {
            self.radio_row.write_locked(radio);
            self.screen_title.write_locked(title);
            self.exit_row.write_locked(exit);
        }
        true
    }

    pub(crate) fn reset(&self) {
        let _guard = self.lock.lock().unwrap_or_else(|err| err.into_inner());
        self.radio_row.reset_locked();
        self.screen_title.reset_locked();
        self.exit_row.reset_locked();
    }
}

pub(crate) static UI_LABELS: UiLabelSet = UiLabelSet::new();

#[unsafe(no_mangle)]
pub unsafe extern "C" fn cr_set_ui_labels(
    radio_row: *const u8,
    radio_len: usize,
    screen_title: *const u8,
    title_len: usize,
    exit_row: *const u8,
    exit_len: usize,
) -> bool {
    if radio_row.is_null()
        || screen_title.is_null()
        || exit_row.is_null()
        || radio_len == 0
        || title_len == 0
        || exit_len == 0
        || radio_len >= UI_LABEL_CAP
        || title_len >= UI_LABEL_CAP
        || exit_len >= UI_LABEL_CAP
    {
        return false;
    }
    let r = unsafe { std::slice::from_raw_parts(radio_row, radio_len) };
    let t = unsafe { std::slice::from_raw_parts(screen_title, title_len) };
    let e = unsafe { std::slice::from_raw_parts(exit_row, exit_len) };
    UI_LABELS.apply(r, t, e)
}

#[unsafe(no_mangle)]
pub extern "C" fn cr_reset_ui_labels() {
    UI_LABELS.reset();
}

#[cfg(not(test))]
unsafe extern "C" {
    fn cr_log(s: *const c_char);
    fn cr_prepare(target: usize, hook: usize, entry: *const u8, entry_len: usize) -> usize;
}
fn log(s: &str) {
    #[cfg(not(test))]
    if let Ok(t) = CString::new(s) {
        unsafe {
            cr_log(t.as_ptr());
        }
    }
    #[cfg(test)]
    eprintln!("{}", s);
}

#[repr(C)]
pub struct Wire {
    tab: *const c_char,
    section: *const c_char,
    label: *const c_char,
    help: *const c_char,
    kind: u32,
    current: i32,
    max: i32,
    availability: u32, // Wire: 0 locked, 1 enabled, 2 hidden
    token: u32,
    flags: u32,
    minimum: i32,
    step: i32,
}
const _: () = assert!(std::mem::size_of::<Wire>() == 64);
#[derive(Clone, Default, PartialEq, Debug)]
struct Item {
    tab: String,
    section: String,
    label: String,
    help: String,
    kind: u32,
    current: i32,
    max: i32,
    availability: u32,
    token: u32,
    flags: u32,
    minimum: i32,
    step: i32,
}
#[repr(C)]
#[derive(Clone, Copy, Debug)]
pub struct Event {
    kind: u32,
    row: u32,
    value: i32,
    token: u32,
}
static QUEUE: Mutex<VecDeque<Event>> = Mutex::new(VecDeque::new());
static SNAPSHOT: Mutex<Vec<Item>> = Mutex::new(Vec::new());
static CHANGED: AtomicBool = AtomicBool::new(false);
static READY: AtomicBool = AtomicBool::new(false);

fn enqueue(kind: u32, row: u32, value: i32, token: u32) -> bool {
    let mut q = QUEUE.lock().unwrap_or_else(|e| e.into_inner());
    // Only continuous changes to the same slider can be collapsed.
    if kind == 4
        && let Some(last) = q.back_mut()
        && last.kind == 4
        && last.row == row
        && last.token == token
    {
        last.value = value;
        return true;
    }
    if q.len() >= 256 && kind >= 3 {
        return false;
    }
    q.push_back(Event {
        kind,
        row,
        value,
        token,
    });
    true
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn cr_poll(out: *mut Event) -> bool {
    if out.is_null() {
        return false;
    }
    if let Some(e) = QUEUE.lock().unwrap_or_else(|e| e.into_inner()).pop_front() {
        unsafe {
            out.write(e);
        }
        return true;
    }
    false
}

#[unsafe(no_mangle)]
pub unsafe extern "C" fn cr_publish(rows: *const Wire, n: usize) -> bool {
    if rows.is_null() || n == 0 || n > 256 {
        return false;
    }
    let mut next = Vec::with_capacity(n);
    for w in unsafe { std::slice::from_raw_parts(rows, n) } {
        if w.kind > 3
            || w.availability > 2
            || w.current < 0
            || w.max < 1
            || w.step < 1
            || w.step > w.max
            // UIMeter draws from zero, not from a negative lower bound.
            || w.minimum < 0
            || w.minimum.checked_add(w.max).is_none()
            || (w.kind != 1 && (w.minimum != 0 || w.step != 1))
            || w.current > w.max
            || [w.tab, w.section, w.label, w.help]
                .iter()
                .any(|s| s.is_null())
        {
            return false;
        }
        let text = |p| unsafe { CStr::from_ptr(p) }.to_string_lossy().into_owned();
        next.push(Item {
            tab: text(w.tab),
            section: text(w.section),
            label: text(w.label),
            help: text(w.help),
            kind: w.kind,
            current: w.current,
            max: w.max,
            availability: w.availability,
            token: w.token,
            flags: w.flags,
            minimum: w.minimum,
            step: w.step,
        });
    }
    let mut old = SNAPSHOT.lock().unwrap_or_else(|e| e.into_inner());
    // Root IDs are permanent. The optional tail is a single contextual page, never
    // installed until the UI thread can retire the previous native items.
    let root_len = |v: &[Item]| v.iter().take_while(|i| i.flags & 4 == 0).count();
    let roots = root_len(&next);
    if roots == 0
        || next[roots..]
            .iter()
            .any(|x| x.flags & 4 == 0 || x.tab != next[roots].tab)
        || (roots < n && !next[..roots].iter().any(|x| x.tab == next[roots].tab))
        || (!old.is_empty()
            && (root_len(&old) != roots
                || old[..roots].iter().zip(&next[..roots]).any(|(a, b)| {
                    a.kind != b.kind
                        || a.tab != b.tab
                        || a.section != b.section
                        || a.minimum != b.minimum
                        || a.step != b.step
                })))
    {
        return false;
    }
    *old = next;
    CHANGED.store(true, Ordering::Release);
    true
}

#[unsafe(no_mangle)]
pub extern "C" fn cr_active() -> bool {
    native_screen::active()
}

#[cfg(not(test))]
fn prepare(target: usize, entry: &[u8], hook: usize, original: &AtomicUsize) -> Result<(), String> {
    // The entry bytes let the host place a direct jump where its hook library has no room (issue #93).
    let p = unsafe { cr_prepare(target, hook, entry.as_ptr(), entry.len()) };
    if p == 0 {
        return Err("UI callback unavailable".into());
    }
    original.store(p, Ordering::Release);
    Ok(())
}

#[cfg(not(test))]
#[unsafe(no_mangle)]
pub extern "C" fn cr_install(base: usize, have_dictionary: bool, official: bool) -> bool {
    if base == 0
        || SNAPSHOT
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .is_empty()
    {
        return false;
    }
    pause_entries::install(base, have_dictionary, official);
    READY.load(Ordering::Acquire)
}

#[unsafe(no_mangle)]
pub extern "C" fn cr_shutdown() {
    READY.store(false, Ordering::Release);
    native_screen::request(native_screen::SCREEN_NONE);
    host::restore();
}

#[cfg(test)]
fn prepare(_: usize, _: &[u8], _: usize, _: &AtomicUsize) -> Result<(), String> {
    Err("no game in offline tests".into())
}
