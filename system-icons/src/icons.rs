// SPDX-License-Identifier: AGPL-3.0-only
// Registry lifecycle adapted from Chaos-Module b2dcd6b / icon_apply.rs.
pub use crate::stems::STEMS as ICON_STEMS;
use crate::{
    fw_api,
    mem::{plausible_ptr, rd16, rd32, rd8, safe_ptr},
    res_hook,
};
use core::ptr::write_volatile;
const IC_STEM_N: usize = 38;
const IC_CAL_SLOT: usize = 20;
const CAL_APP_ID: u32 = 69;
const IC_WALK_MAX: u32 = 512;
static mut ICON_FILES: [[u8; 256]; 38] = [[0; 256]; 38];
static mut IC_PACK: u32 = 0;
static mut IC_STATE: u32 = 0;
static mut IC_CURSOR: u32 = 0;
static mut IC_N: u32 = 0;
static mut IC_PLAN: [u32; 38] = [0; 38];
static mut IC_PLAN_ID: [u32; 38] = [0; 38];
static mut IC_PLAN_RESTORE: [bool; 38] = [false; 38];
static mut IC_SAVED: [u32; 38] = [0; 38];
static mut IC_ANIM_IDS: [u32; 38] = [0; 38];
static mut IC_ANIM_EPOCH: u32 = 0;
static mut IC_CAL_PACK: u32 = 0;
static mut IC_RB_IDS: [u32; 38] = [0; 38];
static mut IC_RB_DIRTY: [bool; 38] = [false; 38];
static mut IC_RB_N: u32 = 0;
static mut IC_CALT: u32 = 0;

pub unsafe fn animation_state() -> (u32, u32, bool) {
    (IC_PACK, IC_ANIM_EPOCH, IC_STATE == 1)
}
pub unsafe fn animation_target(slot: usize) -> u32 {
    IC_ANIM_IDS.get(slot).copied().unwrap_or(0)
}
pub unsafe fn registered_icon_source(id: u32) -> u32 {
    let node = cal_find_by_id(id);
    if node == 0 {
        0
    } else {
        rd32((node + fw_api::APPN_ICON) as *const u32)
    }
}
pub unsafe fn calendar_available() -> bool {
    IC_PACK != 0 && IC_CAL_PACK == IC_PACK
}
pub unsafe fn busy() -> bool {
    matches!(IC_STATE, 2 | 3)
}
pub unsafe fn begin() {
    IC_PACK = if crate::catalog::current().empty() {
        0
    } else {
        1
    };
    if IC_PACK == 0 {
        plan_restore();
    } else {
        plan_apply();
    }
}
unsafe fn desktop_live() -> bool {
    fw_api::fw_list_head(fw_api::LAUNCHER_DESKTOP_LIST) != 0
}
unsafe fn icon_paths_build() {
    for k in 0..38 {
        let stem = ICON_STEMS[k];
        let mut file = [0; 80];
        file[..stem.len()].copy_from_slice(stem);
        file[stem.len()..stem.len() + 4].copy_from_slice(b".bin");
        crate::catalog::selected_path(&file[..stem.len() + 4], &mut ICON_FILES[k]);
    }
}
unsafe fn icon_path_is_ours(path: u32, slot: usize) -> bool {
    if !plausible_ptr(path) {
        return false;
    }
    for i in 0..256 {
        let c = rd8((path + i) as *const u8);
        let e = ICON_FILES[slot][i as usize];
        if c != e {
            return false;
        }
        if c == 0 {
            return true;
        }
    }
    false
}
unsafe fn icon_path_is_any_ours(path: u32) -> bool {
    if !plausible_ptr(path) {
        return false;
    }
    for (i, b) in crate::catalog::ROOT.iter().enumerate() {
        if rd8((path + i as u32) as *const u8) != *b {
            return false;
        }
    }
    rd8((path + crate::catalog::ROOT.len() as u32) as *const u8) == b'/'
}
unsafe fn icon_file_ok(slot: usize) -> bool {
    let fd = fw_api::open(ICON_FILES[slot].as_ptr(), 1, 0);
    if fd < 0 {
        return false;
    }
    let mut h = [0; 12];
    let size = fw_api::lseek(fd, 0, 2);
    let mut ok = size > 12
        && size <= 512 * 1024
        && fw_api::lseek(fd, 0, 0) == 0
        && fw_api::read_all(fd, &mut h)
        && h[0] == 0x19;
    if ok {
        let w = u16::from_le_bytes([h[4], h[5]]) as usize;
        let ht = u16::from_le_bytes([h[6], h[7]]) as usize;
        let stride = u32::from_le_bytes(h[8..12].try_into().unwrap()) as usize;
        ok = (1..=512).contains(&w) && (1..=512).contains(&ht);
        if matches!(h[1], 10 | 15 | 16) {
            let bpp = match h[1] {
                10 => 1,
                15 => 3,
                _ => 4,
            };
            ok = ok
                && stride >= w * bpp
                && stride <= w * bpp + 64
                && size as usize == 12 + if h[1] == 10 { 1024 } else { 0 } + stride * ht;
        }
    }
    fw_api::close(fd);
    ok
}
unsafe fn icon_stem_eq(path: *const u8, slot: usize) -> bool {
    let want = ICON_STEMS[slot];
    let mut buf = [0u8; 256];
    let mut n = 0usize;
    while n < 255 {
        let c = rd8((path as u32 + n as u32) as *const u8);
        if c == 0 {
            break;
        }
        if c < 0x20 || c == 0x7f {
            return false;
        }
        buf[n] = c;
        n += 1;
    }
    if n == 0 {
        return false;
    }
    // 逐段切 '/'，取"最后一段"(去 .bin)与"倒数第二段"比较
    let mut seg1_len = 0usize; // 最后一段长度
    let mut seg1_off = 0usize;
    let mut seg2_off = 0usize; // 倒数第二段
    let mut seg2_len = 0usize;
    let mut start = 0usize;
    let mut i = 0usize;
    while i <= n {
        if i == n || buf[i] == b'/' {
            if i > start {
                seg2_off = seg1_off;
                seg2_len = seg1_len;
                seg1_off = start;
                seg1_len = i - start;
            }
            start = i + 1;
        }
        i += 1;
    }
    if seg1_len > 4
        && buf[seg1_off + seg1_len - 4] == b'.'
        && buf[seg1_off + seg1_len - 3] == b'b'
        && buf[seg1_off + seg1_len - 2] == b'i'
        && buf[seg1_off + seg1_len - 1] == b'n'
    {
        seg1_len -= 4;
    }
    (seg1_len == want.len() && icon_seg_is(buf.as_ptr(), seg1_off, seg1_len, want))
        || (seg2_len == want.len() && icon_seg_is(buf.as_ptr(), seg2_off, seg2_len, want))
}

fn icon_seg_is(buf: *const u8, off: usize, len: usize, want: &[u8]) -> bool {
    let mut i = 0usize;
    while i < len {
        if unsafe { *buf.add(off + i) } != want[i] {
            return false;
        }
        i += 1;
    }
    true
}

/// 遍历注册表找第 slot 个 stem 对应的节点，返回 (节点, app_id, 当前路径指针)。
/// 每次从头走，不缓存节点地址(文件头约束 C)。
unsafe fn icon_find(slot: usize) -> (u32, u32, u32) {
    // 日历字段也可能是图像描述符，查找不能依赖路径形态。
    if slot == IC_CAL_SLOT {
        let node = cal_find_by_id(CAL_APP_ID);
        if node == 0 {
            return (0, 0, 0);
        }
        return (
            node,
            CAL_APP_ID,
            rd32((node + fw_api::APPN_ICON) as *const u32),
        );
    }
    let head = rd32(fw_api::APP_REGISTRY as *const u32);
    if !safe_ptr(head) {
        return (0, 0, 0);
    }
    let mut node = rd32((head + 4) as *const u32);
    let mut guard = 0u32;
    while safe_ptr(node) && node != head && guard < IC_WALK_MAX {
        guard += 1;
        let path = rd32((node + fw_api::APPN_ICON) as *const u32);
        if safe_ptr(path) && icon_stem_eq(path as *const u8, slot) {
            let id = rd16((node + fw_api::APPN_ID) as *const u16) as u32;
            return (node, id, path);
        }
        node = rd32((node + 4) as *const u32);
    }
    (0, 0, 0)
}

/// 按 app_id 找注册表节点(与 app_lookup 0x0CA69934 同一条链、同一个判据:
/// 节点 +0x10 的 u16 == id)。日历格专用 —— 它的 +0x0C 是固件写的图像描述符
/// 指针, 按 stem 找不到(见 ICON_STEMS 槽 20 的说明)。
/// 返回节点地址, 0 = 没找到。同样不缓存节点指针(文件头约束 C)。
unsafe fn cal_find_by_id(id: u32) -> u32 {
    let head = rd32(fw_api::APP_REGISTRY as *const u32);
    if !safe_ptr(head) {
        return 0;
    }
    let mut node = rd32((head + 4) as *const u32);
    let mut guard = 0u32;
    while safe_ptr(node) && node != head && guard < IC_WALK_MAX {
        guard += 1;
        if rd16((node + fw_api::APPN_ID) as *const u16) as u32 == id {
            return node;
        }
        node = rd32((node + 4) as *const u32);
    }
    0
}

unsafe fn plan_apply() {
    st_wr!(IC_ANIM_EPOCH, st_rd!(IC_ANIM_EPOCH).wrapping_add(1));
    st_wr!(IC_ANIM_IDS, [0; IC_STEM_N]);
    res_hook::refresh_cache();
    st_wr!(IC_CAL_PACK, 0);
    if st_rd!(IC_PACK) == 0 {
        st_wr!(IC_STATE, 0);
        return;
    }
    icon_paths_build();
    st_wr!(IC_N, 0);
    st_wr!(IC_CURSOR, 0);
    let mut k = 0usize;
    let mut n = 0usize;
    while k < ICON_STEMS.len() {
        let present = icon_file_ok(k);
        if k == IC_CAL_SLOT && present {
            st_wr!(IC_CAL_PACK, st_rd!(IC_PACK));
        }
        let (node, id, _) = icon_find(k);
        if present && node != 0 {
            st_wr!(IC_ANIM_IDS[k], id);
        }
        let saved = st_rd!(IC_SAVED[k]);
        // 有素材才应用，缺件且以前替换过则逐拍恢复系统原值。
        if node != 0 && (present || saved != 0) {
            st_wr!(IC_PLAN[n], k as u32);
            st_wr!(IC_PLAN_ID[n], id);
            st_wr!(IC_PLAN_RESTORE[n], !present);
            n += 1;
        }
        // 2026-11-19: 节点这一刻不在链上(node==0)**不能**清 IC_SAVED。
        // 这就是"原路径"的唯一记录, 而节点缺失往往只是暂时的: 深度隐藏把应用移出
        // apps.json 后固件不建节点、注册表重建期间也会短暂缺失。原先在这里清零,
        // 等节点回来时 point_to_ours_node 会走 "saved==0 && 指着我们的目录 → return false"
        // 分支, 从此既重记不了原路径也写不回去 —— 界面选"系统原图标"永远不生效,
        // 只能重启(记录在 RAM)。step_restore 对同一情形是**保留**记录的, 两处口径统一。
        // 记录本身只是一个指针值, 不清不会泄漏; 真卸载时下次 plan_restore 自然不会排队。
        k += 1;
    }
    st_wr!(IC_N, n as u32);
    // 没有应用或恢复任务时保持原图标状态。
    st_wr!(IC_STATE, 2);
    // 这里不再重建本页: 勾选态在 click_entry 里已经原地写过了, 跑批期间界面不需要动
    // (重建式渲染会顺手把整页的字体样式重抄一遍, 那一下整页字体会跳变)。
}

unsafe fn step_apply() {
    let c = st_rd!(IC_CURSOR) as usize;
    if c >= st_rd!(IC_N) as usize {
        if res_hook::pending() {
            return;
        }
        st_wr!(IC_STATE, 1);
        return;
    }
    st_wr!(IC_CURSOR, (c + 1) as u32);
    let slot = st_rd!(IC_PLAN[c]) as usize;
    let (node, id, path) = icon_find(slot);
    // 二次核对：节点还在、app_id 还是计划里那个(路径可信性交给 point_to_ours 现查)
    if node == 0 || id != st_rd!(IC_PLAN_ID[c]) {
        return;
    }
    if st_rd!(IC_PLAN_RESTORE[c]) {
        restore_node(slot, node, id, path);
    } else {
        point_to_ours(slot);
    }
}

/// 桌面已有记录时先刷新，再允许调用方回收旧路径；无记录时登记补刷。
unsafe fn refresh_icon(slot: usize, id: u32) {
    if desktop_live() {
        fw_api::launcher_refresh_app(id);
        if st_rd!(IC_RB_DIRTY[slot]) {
            st_wr!(IC_RB_DIRTY[slot], false);
            st_wr!(IC_RB_N, st_rd!(IC_RB_N) - 1);
        }
    } else {
        if !st_rd!(IC_RB_DIRTY[slot]) {
            st_wr!(IC_RB_N, st_rd!(IC_RB_N) + 1);
        }
        st_wr!(IC_RB_IDS[slot], id);
        st_wr!(IC_RB_DIRTY[slot], true);
    }
}

/// 桌面回位后每拍只刷新一个应用，应用态与恢复态都能消费补刷。
unsafe fn refresh_pending() -> bool {
    if st_rd!(IC_RB_N) == 0 || !desktop_live() {
        return false;
    }
    let mut k = 0usize;
    while k < IC_STEM_N {
        if st_rd!(IC_RB_DIRTY[k]) {
            refresh_icon(k, st_rd!(IC_RB_IDS[k]));
            return true;
        }
        k += 1;
    }
    false
}

/// 把第 slot 个 stem 的注册表节点指向我们这一包的素材文件, 并让桌面立刻重读。
/// 幂等: 已经指向我们这一份就什么都不做(也不 strdup, 否则每次点都慢性漏一块堆)。
/// 返回 true = 这一次真换了指针。
unsafe fn point_to_ours(slot: usize) -> bool {
    let (node, id, _path) = icon_find(slot);
    if node == 0 {
        return false;
    }
    point_to_ours_node(slot, node, id)
}

/// 同上, 但节点由调用方给(日历格按 id 找, 见 cal_find_by_id)。
/// 日历的节点 +0x0C 平时是固件写的**图像描述符指针**而不是路径串, 所以这里
/// 有三处与普通格不同的门:
///   * path == 0 时等待固件生成原图标，保留可逆的恢复依据;
///   * 约束 B 的"先释放旧路径缓存"只对**真路径**(首字节 '/')做 —— 描述符指针
///     不是路径, 拿它查图像缓存没有意义, 更不能交给固件当字符串读;
///   * IC_SAVED 记下描述符指针时, 恢复按原值写回即可: 那块缓冲归固件的
///     0x2010F05C 持有, 生命周期与磁贴一致, 不归我们管。
unsafe fn point_to_ours_node(slot: usize, node: u32, id: u32) -> bool {
    // 计划与维护共用写入门，文件缺失时不能发布打不开的路径。
    if !icon_file_ok(slot) {
        return false;
    }
    let path = rd32((node + fw_api::APPN_ICON) as *const u32);
    if path == 0 {
        return false;
    }
    if path != 0 {
        if !plausible_ptr(path) {
            return false;
        }
        if icon_path_is_ours(path, slot) {
            return false;
        } // 已是这一包(幂等)
    }
    let saved = st_rd!(IC_SAVED[slot]);
    let old_ours = path != 0 && icon_path_is_any_ours(path);
    if saved == 0 {
        // 节点指着我们的目录、却没有原路径记录 => 状态不可信(改回原路径也没得改)。
        // 正常流程不可能走到这里: 换指针时一定同时记下原路径。
        if old_ours {
            return false;
        }
        if path != 0 {
            st_wr!(IC_SAVED[slot], path);
        } // 原路径只在第一次记(约束 D)
    }
    let ours = core::ptr::addr_of!(ICON_FILES[slot]) as u32;
    let newp = fw_api::fw_str_dup(ours as *const u8);
    if newp == 0 || !plausible_ptr(newp) {
        if saved == 0 {
            st_wr!(IC_SAVED[slot], 0);
        }
        return false;
    }
    // 约束 B：先释放旧路径缓存。**只对真路径做**: 日历节点上的描述符指针不是
    // 路径(首字节是 magic 0x19, 不可能是 '/'), 交给固件当路径查缓存没有意义。
    if path != 0 && rd8(path as *const u8) == b'/' {
        fw_api::fw_img_free_by_path(path);
    }
    write_volatile((node + fw_api::APPN_ICON) as *mut u32, newp);
    if rd32((node + fw_api::APPN_ICON) as *const u32) != newp {
        fw_api::fw_free(newp);
        if saved == 0 {
            st_wr!(IC_SAVED[slot], 0);
        }
        return false;
    }
    // 桌面记录不在位时不假装刷新成功: 指针已经换了(下次进桌面会重建记录读到新路径),
    // 只是当前界面不会变 —— 这就是"有时候点了没反应"的成因。
    refresh_icon(slot, id);
    // 回收上一包留下的堆串: 顺序必须在 refresh **之后** —— 在那之前桌面记录
    // (+0x0C)还引用着它(与 step_restore 同一条顺序)。
    if old_ours && path != st_rd!(IC_SAVED[slot]) {
        fw_api::fw_free(path);
    }
    true
}

unsafe fn plan_restore() {
    st_wr!(IC_ANIM_EPOCH, st_rd!(IC_ANIM_EPOCH).wrapping_add(1));
    st_wr!(IC_ANIM_IDS, [0; IC_STEM_N]);
    res_hook::refresh_cache();
    st_wr!(IC_CAL_PACK, 0);
    st_wr!(IC_N, 0);
    st_wr!(IC_CURSOR, 0);
    let mut k = 0usize;
    let mut n = 0usize;
    while k < ICON_STEMS.len() {
        if st_rd!(IC_SAVED[k]) != 0 {
            let (node, id, _) = icon_find(k);
            if node != 0 {
                st_wr!(IC_PLAN[n], k as u32);
                st_wr!(IC_PLAN_ID[n], id);
                n += 1;
            }
        }
        k += 1;
    }
    st_wr!(IC_N, n as u32);
    st_wr!(IC_STATE, 3);
}

unsafe fn step_restore() {
    let c = st_rd!(IC_CURSOR) as usize;
    if c >= st_rd!(IC_N) as usize {
        if res_hook::pending() {
            return;
        }
        st_wr!(IC_STATE, 0);
        return;
    }
    st_wr!(IC_CURSOR, (c + 1) as u32);
    let slot = st_rd!(IC_PLAN[c]) as usize;
    let (node, id, path) = icon_find(slot);
    if node == 0 || id != st_rd!(IC_PLAN_ID[c]) {
        return;
    }
    restore_node(slot, node, id, path);
}

/// 缺件回退与恢复系统图标共用同一条写回、刷新和回收顺序。
unsafe fn restore_node(slot: usize, node: u32, id: u32, path: u32) {
    let old = st_rd!(IC_SAVED[slot]);
    if old == 0 {
        return;
    }
    // A different owner may have replaced the source while our module was active.
    // Do not overwrite that owner or release its pointer.
    if path != old && !icon_path_is_any_ours(path) {
        st_wr!(IC_SAVED[slot], 0);
        return;
    }
    write_volatile((node + fw_api::APPN_ICON) as *mut u32, old);
    if rd32((node + fw_api::APPN_ICON) as *const u32) != old {
        return;
    }
    st_wr!(IC_SAVED[slot], 0);
    refresh_icon(slot, id);
    // 桌面有记录时已刷新；无记录时下次进入会从注册表重建。
    // 判定用**前缀**而不是"等于当前包的路径": 恢复时 IC_PACK 已经被置 0, 路径槽是空的,
    // 按当前包比会把上一包的堆串判成"不是我们的" => 每次恢复都漏 38 块堆。
    if path != 0 && path != old && plausible_ptr(path) && icon_path_is_any_ours(path) {
        fw_api::fw_img_free_by_path(path);
        fw_api::fw_free(path);
    }
}

pub unsafe fn tick() {
    if !fw_api::screen_is_on() {
        return;
    }
    if refresh_pending() {
        return;
    }
    match IC_STATE {
        2 => step_apply(),
        3 => step_restore(),
        _ => {}
    }
    IC_CALT = IC_CALT.wrapping_add(1);
    if IC_CALT >= 40 {
        IC_CALT = 0;
        if IC_STATE == 1 && calendar_available() {
            let node = cal_find_by_id(CAL_APP_ID);
            if node != 0 {
                point_to_ours_node(IC_CAL_SLOT, node, CAL_APP_ID);
            }
        }
    }
}
pub unsafe fn shutdown() -> bool {
    IC_PACK = 0;
    plan_restore();
    // Deactivation is already serialized on Cube's UI owner. No timer survives it.
    for _ in 0..512 {
        res_hook::cache_step();
        step_restore();
        if IC_STATE == 0 {
            break;
        }
    }
    IC_STATE == 0
        && (0..IC_STEM_N).all(|slot| {
            let (node, _, path) = icon_find(slot);
            node == 0 || !icon_path_is_any_ours(path)
        })
}
