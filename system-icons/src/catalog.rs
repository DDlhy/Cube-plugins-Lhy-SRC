// SPDX-License-Identifier: AGPL-3.0-only
use crate::{fw_api as fw, mem::rd8, model::Name};
pub const ROOT: &[u8] = b"/data/cube/system-icons/icon";
pub const MAX_PACKS: usize = 8;
#[derive(Clone, Copy)]
pub struct Pack {
    pub name: Name,
    pub action: u32,
}
const EMPTY: Pack = Pack {
    name: Name::EMPTY,
    action: 0,
};
static mut PACKS: [Pack; MAX_PACKS] = [EMPTY; MAX_PACKS];
static mut TEMP: [Pack; MAX_PACKS] = [EMPTY; MAX_PACKS];
static mut COUNT: usize = 0;
static mut NEXT: u32 = 100;
static mut FOUND: usize = 0;
static mut DIR: u32 = 0;
static mut SCANNING: bool = false;
static mut WALKED: usize = 0;
static mut CURRENT: Name = Name::EMPTY;
static mut DELETING: Name = Name::EMPTY;
pub static mut MESSAGE: &[u8] = b"\0";

pub fn path(name: Name, file: &[u8], out: &mut [u8]) -> bool {
    out.fill(0);
    let n = name.bytes();
    let size = ROOT.len()
        + if n.is_empty() { 0 } else { 1 + n.len() }
        + if file.is_empty() { 0 } else { 1 + file.len() };
    if size >= out.len() {
        return false;
    }
    out[..ROOT.len()].copy_from_slice(ROOT);
    let mut at = ROOT.len();
    for part in [n, file] {
        if part.is_empty() {
            continue;
        }
        out[at] = b'/';
        at += 1;
        out[at..at + part.len()].copy_from_slice(part);
        at += part.len();
    }
    true
}
pub unsafe fn selected_path(file: &[u8], out: &mut [u8]) -> bool {
    path(CURRENT, file, out)
}
pub unsafe fn current() -> Name {
    CURRENT
}
pub unsafe fn set_current(name: Name) {
    CURRENT = name;
}
pub unsafe fn entries() -> &'static [Pack] {
    &PACKS[..COUNT]
}
pub unsafe fn contains(name: Name) -> bool {
    name.empty() || entries().iter().any(|p| p.name == name)
}
pub unsafe fn lookup(action: u32) -> Option<Name> {
    entries()
        .iter()
        .find(|p| p.action == action)
        .map(|p| p.name)
}
pub unsafe fn busy() -> bool {
    SCANNING || !DELETING.empty()
}
pub unsafe fn scanning() -> bool {
    SCANNING
}
pub unsafe fn close_scan() {
    if DIR != 0 {
        fw::closedir(DIR);
        DIR = 0;
    }
    SCANNING = false;
}
pub unsafe fn ensure_root() {
    let mut p = [0; 256];
    path(Name::EMPTY, b"", &mut p);
    fw::mkdir(p.as_ptr(), 0o700);
}
pub unsafe fn request_scan() {
    close_scan();
    FOUND = 0;
    WALKED = 0;
    TEMP = [EMPTY; MAX_PACKS];
    SCANNING = true;
    MESSAGE = "读取图标包…\0".as_bytes();
}
unsafe fn finish_scan() {
    close_scan();
    TEMP[..FOUND].sort_unstable_by(|a, b| a.name.bytes().cmp(b.name.bytes()));
    PACKS = TEMP;
    COUNT = FOUND;
    if MESSAGE != "最多显示 8 个图标包\0".as_bytes() {
        MESSAGE = b"\0";
    }
    crate::redraw();
}
unsafe fn entry_name(entry: u32, out: &mut [u8]) -> Option<usize> {
    for i in 0..out.len() {
        let c = rd8((entry + 1 + i as u32) as *const u8);
        out[i] = c;
        if c == 0 {
            return Some(i);
        }
    }
    None
}
pub unsafe fn scan_step() {
    if !SCANNING {
        return;
    }
    if DIR == 0 {
        let mut p = [0; 256];
        path(Name::EMPTY, b"", &mut p);
        DIR = fw::opendir(p.as_ptr());
        if DIR == 0 {
            finish_scan();
            return;
        }
    }
    let item = fw::readdir(DIR);
    WALKED += 1;
    if item == 0 || WALKED > 1024 {
        finish_scan();
        return;
    }
    // NuttX dirent: d_type byte, then NUL-terminated d_name. Never follow links.
    if rd8(item as *const u8) != 4 {
        return;
    }
    let mut name = [0; 64];
    let Some(n) = entry_name(item, &mut name) else {
        return;
    };
    let Some(name) = Name::new(&name[..n]) else {
        return;
    };
    if FOUND == MAX_PACKS {
        MESSAGE = "最多显示 8 个图标包\0".as_bytes();
        return;
    }
    // Keep action identity across directory reorder and reject stale cached rows.
    let action = entries()
        .iter()
        .find(|p| p.name == name)
        .map(|p| p.action)
        .unwrap_or_else(|| {
            let id = NEXT;
            NEXT = if NEXT == 65535 { 100 } else { NEXT + 1 };
            id
        });
    TEMP[FOUND] = Pack { name, action };
    FOUND += 1;
}
pub unsafe fn delete(name: Name) {
    close_scan();
    DELETING = name;
    WALKED = 0;
    MESSAGE = "正在删除…\0".as_bytes();
}
fn flat_file(name: &[u8]) -> bool {
    name.len() > 4
        && name.ends_with(b".bin")
        && name[..name.len() - 4]
            .iter()
            .all(|c| c.is_ascii_alphanumeric() || *c == b'_')
}
pub unsafe fn delete_step() {
    if DELETING.empty() {
        return;
    }
    let mut p = [0; 256];
    path(DELETING, b"", &mut p);
    let dir = fw::opendir(p.as_ptr());
    if dir == 0 {
        DELETING = Name::EMPTY;
        request_scan();
        return;
    }
    let mut next = None;
    loop {
        let entry = fw::readdir(dir);
        if entry == 0 {
            break;
        }
        let mut name = [0; 65];
        let Some(n) = entry_name(entry, &mut name) else {
            next = Some(Err(()));
            break;
        };
        if &name[..n] == b"." || &name[..n] == b".." {
            continue;
        }
        // Icon packs are flat. Refuse directories, symlinks and unrelated files.
        if rd8(entry as *const u8) != 8 || !flat_file(&name[..n]) {
            next = Some(Err(()));
            break;
        }
        next = Some(Ok((name, n)));
        break;
    }
    fw::closedir(dir);
    WALKED += 1;
    let ok = match next {
        None => fw::remove(p.as_ptr()) == 0,
        Some(Ok((name, n))) => path(DELETING, &name[..n], &mut p) && fw::remove(p.as_ptr()) == 0,
        Some(Err(())) => false,
    };
    if !ok || WALKED > 512 {
        DELETING = Name::EMPTY;
        MESSAGE = "删除失败，请检查目录和文件\0".as_bytes();
        crate::redraw();
    } else if next.is_none() {
        DELETING = Name::EMPTY;
        request_scan();
    }
    // Reopen on the next turn; removing during a live readdir can skip entries.
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn unicode_folder_and_legacy_filenames_keep_the_same_flat_layout() {
        let name = Name::new("极光 A".as_bytes()).unwrap();
        let mut out = [0; 256];
        assert!(path(name, b"activities_anim.bin", &mut out));
        let n = out.iter().position(|b| *b == 0).unwrap();
        assert_eq!(
            core::str::from_utf8(&out[..n]).unwrap(),
            "/data/cube/system-icons/icon/极光 A/activities_anim.bin"
        );
        assert!(flat_file(b"ctrl_dnd.bin"));
        assert!(!flat_file(b"../x.bin"));
    }
}
