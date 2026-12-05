// SPDX-License-Identifier: AGPL-3.0-only
// LVGL '/' open redirection and cache retirement adapted from Chaos b2dcd6b.
use crate::{
    catalog, fw_api as fw, icons,
    mem::{plausible_ptr, rd32, rd8},
    rules::RULES,
};
use core::{mem::transmute, ptr::write_volatile};
const DRIVER: u32 = 0x20103340;
const SLOT: u32 = DRIVER + 0x0c;
const CAL: &[u8] = b"cal_background";
static mut ORIGINAL: u32 = 0;
static mut INSTALLED: bool = false;
static mut CACHE: usize = usize::MAX;
static mut FRAME: u32 = 0;
static mut TARGET: [u8; 256] = [0; 256];

fn match_rule(path: &[u8]) -> Option<usize> {
    RULES.iter().position(|r| {
        let Some(name) = path.strip_prefix(r.dir) else {
            return false;
        };
        if name == r.name {
            return true;
        }
        if r.stem != b"ctrl_dnd" {
            return false;
        }
        let Some(n) = name
            .strip_prefix(b"dnd_")
            .and_then(|n| n.strip_suffix(b".bin"))
        else {
            return false;
        };
        (n.len() == 1 || n.len() == 2 && n[0] != b'0')
            && n.iter().all(u8::is_ascii_digit)
            && n.iter().fold(0u32, |v, c| v * 10 + (c - b'0') as u32) <= 62
    })
}
pub unsafe fn install() -> bool {
    if INSTALLED {
        return true;
    }
    if rd8(DRIVER as *const u8) != b'/' || rd32((DRIVER + 4) as *const u32) != 4096 {
        return false;
    }
    let old = rd32(SLOT as *const u32);
    if !plausible_ptr(old) || old == redirect as *const () as u32 {
        return false;
    }
    ORIGINAL = old;
    write_volatile(SLOT as *mut u32, redirect as *const () as u32);
    INSTALLED = rd32(SLOT as *const u32) == redirect as *const () as u32;
    INSTALLED
}
pub unsafe fn uninstall() -> bool {
    if !INSTALLED {
        return true;
    }
    // A later module may retain our callback. Never cut its chain or report
    // successful deactivation while a firmware callback is still registered.
    if rd32(SLOT as *const u32) != redirect as *const () as u32 {
        return false;
    }
    write_volatile(SLOT as *mut u32, ORIGINAL);
    if rd32(SLOT as *const u32) != ORIGINAL {
        return false;
    }
    INSTALLED = false;
    true
}
unsafe extern "C" fn redirect(driver: u32, path: u32, mode: u32) -> i32 {
    if ORIGINAL == 0 {
        return -1;
    }
    let open: unsafe extern "C" fn(u32, u32, u32) -> i32 = transmute(ORIGINAL as usize);
    if driver != DRIVER || mode != 2 || path == 0 || catalog::current().empty() {
        return open(driver, path, mode);
    }
    let mut absolute = [0u8; 256];
    absolute[0] = b'/';
    let mut n = 0;
    while n < 254 {
        let c = rd8((path + n as u32) as *const u8);
        if c == 0 {
            break;
        }
        absolute[n + 1] = c;
        n += 1;
    }
    if n == 254 {
        return open(driver, path, mode);
    }
    let Some(index) = match_rule(&absolute[..n + 1]) else {
        return open(driver, path, mode);
    };
    let stem = RULES[index].stem;
    if stem == CAL && !icons::calendar_available() {
        return open(driver, path, mode);
    }
    let mut file = [0; 80];
    file[..stem.len()].copy_from_slice(stem);
    file[stem.len()..stem.len() + 4].copy_from_slice(b".bin");
    if !catalog::selected_path(&file[..stem.len() + 4], &mut TARGET) {
        return open(driver, path, mode);
    }
    let got = open(driver, TARGET.as_ptr().add(1) as u32, mode);
    if got > 0 {
        got
    } else {
        open(driver, path, mode)
    }
}
pub unsafe fn refresh_cache() {
    CACHE = 0;
    FRAME = 0;
}
pub unsafe fn pending() -> bool {
    CACHE != usize::MAX
}
pub unsafe fn cache_step() {
    if !pending() {
        return;
    }
    if !plausible_ptr(rd32(0x2010329c as *const u32))
        || !plausible_ptr(rd32(0x201032a0 as *const u32))
    {
        CACHE = usize::MAX;
        return;
    }
    while CACHE < RULES.len() {
        let rule = &RULES[CACHE];
        if rule.stem == b"ctrl_phone_conn" || rule.stem == b"ctrl_phone_disconn" || rule.stem == CAL
        {
            CACHE += 1;
            continue;
        }
        let mut p = [0; 256];
        let mut n = rule.dir.len();
        p[..n].copy_from_slice(rule.dir);
        if rule.stem == b"ctrl_dnd" {
            p[n..n + 4].copy_from_slice(b"dnd_");
            n += 4;
            if FRAME >= 10 {
                p[n] = b'0' + (FRAME / 10) as u8;
                n += 1;
            }
            p[n] = b'0' + (FRAME % 10) as u8;
            n += 1;
            p[n..n + 4].copy_from_slice(b".bin");
            if FRAME < 62 {
                FRAME += 1;
            } else {
                FRAME = 0;
                CACHE += 1;
            }
        } else {
            p[n..n + rule.name.len()].copy_from_slice(rule.name);
            CACHE += 1;
        }
        fw::fw_img_free_by_path(p.as_ptr() as u32);
        return;
    }
    CACHE = usize::MAX;
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_directory_matching_and_all_dnd_frames() {
        assert!(match_rule(b"/resource/app/control_center/icon/setting_all.bin").is_some());
        assert!(match_rule(b"/other/setting_all.bin").is_none());
        for name in [b"dnd_0.bin".as_slice(), b"dnd_9.bin", b"dnd_62.bin"] {
            let mut p = b"/resource/app/control_center/icon/".to_vec();
            p.extend(name);
            assert!(match_rule(&p).is_some());
        }
        assert!(match_rule(b"/resource/app/control_center/icon/dnd_63.bin").is_none());
        assert!(match_rule(b"/resource/app/control_center/icon/dnd_01.bin").is_none());
    }
}
