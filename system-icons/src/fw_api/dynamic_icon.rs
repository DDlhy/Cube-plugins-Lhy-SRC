// SPDX-License-Identifier: AGPL-3.0-only
// Read-only launcher discovery from Chaos b2dcd6b; also accepts native subclasses.
use super::*;
use crate::mem::{plausible_ptr, rd16, rd32, safe_ptr};
pub struct Icon {
    pub object: u32,
    pub source: u32,
    pub visible: bool,
}
const GRID: u32 = 0x201102ec;
const ROOT: u32 = 0x201102f4;
const CLASS: u32 = 0x2cd2024c;
const IMAGE_CLASS: u32 = 0x2cce61ec;
static mut SCROLL: i32 = i32::MIN;
static mut SCROLL_AT: u32 = 0;

unsafe fn child(parent: u32, object: u32) -> bool {
    if !safe_ptr(parent) || !safe_ptr(object) {
        return false;
    }
    let count = obj_child_count(parent);
    (0..=136).contains(&count) && (0..count as u32).any(|i| obj_get_child(parent, i) == object)
}
unsafe fn launcher() -> u32 {
    let root = rd32(ROOT as *const u32);
    let grid = rd32(GRID as *const u32);
    if !child(root, grid) {
        return 0;
    }
    let mut class = rd32(grid as *const u32);
    // launcher-layout derives its class from the native class. Read only.
    for _ in 0..8 {
        if class == CLASS {
            return grid;
        }
        if !plausible_ptr(class) {
            break;
        }
        class = rd32(class as *const u32);
    }
    0
}
pub unsafe fn launcher_active() -> bool {
    if !screen_is_on()
        || rd8(0x2010c980 as *const u8) != 0
        || rd8(0x201102d9 as *const u8) != 0
        || rd32(0x201102dc as *const u32) != 0
    {
        return false;
    }
    let manager = 0x2013ede4;
    let count = rd16(manager as *const u16);
    let index = rd16((manager + 2) as *const u16);
    if count == 0 || index == 0 || index > count {
        return false;
    }
    let desc = page_by_index(manager, index as u32 - 1);
    if !safe_ptr(desc) || rd16((desc + 0x16) as *const u16) != 16 {
        return false;
    }
    let grid = launcher();
    if grid == 0 {
        return false;
    }
    let root = rd32(ROOT as *const u32);
    let top = rd32((root + 0x20) as *const u32) as i32;
    matches!(rd32((grid + 0x89c) as *const u32), 1 | 2 | 3)
        && rd32((grid + 0x2c) as *const u32) & 1 == 0
        && top > -480
        && top < 480
}
pub unsafe fn launcher_scrolling() -> bool {
    let grid = launcher();
    if grid == 0 {
        return false;
    }
    let pos = rd32((grid + 0x8ac) as *const u32) as i32;
    if pos != SCROLL {
        SCROLL = pos;
        SCROLL_AT = capture_now_ms();
        return true;
    }
    capture_now_ms().wrapping_sub(SCROLL_AT) < 160
}
pub unsafe fn current(app_id: u32) -> Option<Icon> {
    if app_id == 0 {
        return None;
    }
    let grid = launcher();
    if grid == 0 {
        return None;
    }
    let count = obj_child_count(grid);
    if !(0..=136).contains(&count) {
        return None;
    }
    let lookup: unsafe extern "C" fn(u32) -> u32 = core::mem::transmute(0x0c51805dusize);
    for i in 0..count as u32 {
        let object = obj_get_child(grid, i);
        if !safe_ptr(object)
            || rd32(object as *const u32) != IMAGE_CLASS
            || lookup(object) != app_id
        {
            continue;
        }
        let x1 = rd32((object + 0x1c) as *const u32) as i32;
        let y1 = rd32((object + 0x20) as *const u32) as i32;
        let x2 = rd32((object + 0x24) as *const u32) as i32;
        let y2 = rd32((object + 0x28) as *const u32) as i32;
        return Some(Icon {
            object,
            source: rd32((object + 0x34) as *const u32),
            visible: rd32((object + 0x2c) as *const u32) & 1 == 0
                && rd16((object + 0x30) as *const u16) & 0x60 == 0
                && x1 < 336
                && y1 < 480
                && x2 >= 0
                && y2 >= 0,
        });
    }
    None
}
pub unsafe fn pack_animation_active(active: bool, period: u32) -> bool {
    crate::animation_period(if active { period.clamp(10, 50) } else { 0 });
    true
}
