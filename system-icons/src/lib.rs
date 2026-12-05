// SPDX-License-Identifier: AGPL-3.0-only
#![cfg_attr(not(test), no_std)]
#![allow(static_mut_refs)]
#[macro_use]
mod mem;
mod animation;
mod catalog;
#[allow(dead_code)]
mod frames;
mod fw_api;
mod icons;
mod model;
mod res_hook;
mod rules;
mod settings;
mod stems;
use core::{mem::size_of, ptr};
use cube_sdk::{
    HostV1, PluginV1, UiV1, ABI_V1, DESCRIPTOR_MAGIC, ROW_CHECKED, ROW_LINK, ROW_RADIO, ROW_TEXT,
    ROW_WRAP,
};
use model::{Action, Name, Selection};

static mut HOST: *const HostV1 = ptr::null();
static mut ACTIVE: bool = false;
static mut TIMER: u32 = 0;
static mut REGISTERED: bool = false;
static mut CHOICE: Selection = Selection::new();
static mut PERSIST: bool = false;
static mut PENDING: Option<Name> = None;
static mut DELETE: Option<Name> = None;
static mut ARMED_AT: u32 = 0;
static mut NAV_AT: Option<u32> = None;
static mut MAINT_AT: u32 = 0;
static mut ANIMATION_PERIOD: u32 = 0;

pub(crate) unsafe fn redraw() {
    if ACTIVE && !HOST.is_null() {
        ((*HOST).redraw)((*HOST).owner);
    }
}
pub(crate) unsafe fn animation_period(period: u32) {
    ANIMATION_PERIOD = period;
}
unsafe fn message(text: &'static [u8]) {
    if catalog::MESSAGE != text {
        catalog::MESSAGE = text;
        redraw();
    }
}
unsafe extern "C" fn activate(host: *const HostV1) -> i32 {
    if host.is_null() || (*host).size != size_of::<HostV1>() as u32 || (*host).abi != ABI_V1 {
        return -1;
    }
    if ACTIVE {
        return if HOST == host { 0 } else { -1 };
    }
    if !fw_api::identity_matches() {
        return -2;
    }
    if !res_hook::install() {
        return -3;
    }
    let timer = fw_api::timer_create(poll as *const () as u32, 50, 0);
    if timer == 0 || !fw_api::timer_owned(timer, poll as *const () as u32) {
        res_hook::uninstall();
        return -4;
    }
    TIMER = timer;
    HOST = host;
    ACTIVE = true;
    CHOICE = Selection {
        desired: settings::load(),
        armed: Name::EMPTY,
    };
    PERSIST = false;
    PENDING = Some(CHOICE.desired);
    DELETE = None;
    NAV_AT = None;
    MAINT_AT = fw_api::capture_now_ms().wrapping_sub(50);
    ANIMATION_PERIOD = 0;
    catalog::ensure_root();
    catalog::request_scan();
    0
}
unsafe extern "C" fn deactivate() -> i32 {
    if !ACTIVE {
        return 0;
    }
    if !fw_api::timer_owned(TIMER, poll as *const () as u32) {
        return -1;
    }
    if !settings::save(CHOICE.desired) {
        return -2;
    }
    // Stop timers only after every currently bound animation source is released.
    let mut stopped = false;
    for _ in 0..3 {
        if animation::shutdown() {
            stopped = true;
            break;
        }
    }
    if !stopped {
        return -3;
    }
    if !res_hook::uninstall() {
        return -4;
    }
    if !icons::shutdown() {
        res_hook::install();
        PENDING = Some(CHOICE.desired);
        return -5;
    }
    catalog::close_scan();
    catalog::set_current(Name::EMPTY);
    fw_api::timer_delete(TIMER);
    TIMER = 0;
    ACTIVE = false;
    HOST = ptr::null();
    PENDING = None;
    DELETE = None;
    PERSIST = false;
    ANIMATION_PERIOD = 0;
    0
}
unsafe extern "C" fn title(page: u32) -> *const u8 {
    match page {
        0 => "系统图标\0".as_ptr(),
        1 => "更换图标\0".as_ptr(),
        2 => "说明\0".as_ptr(),
        _ => b"\0".as_ptr(),
    }
}
const HELP:&str=concat!(
    "将图标包投递到/data/cube/system-icons/icon/<图标包名称>/图标文件\n\n",
    "每个图标包使用一个独立目录，目录名就是列表中的图标包名称。投递完成后，重新进入“更换图标”即可读取。最多显示8个图标包。\n\n",
    "图标格式与Chaos相同，保留原来的文件名。例如activities.bin、alarm.bin、settings.bin。只替换包中提供的图标，其余使用系统原图标。\n\n",
    "动态图标同时放入对应的_anim.bin和animations.bin，保留96×96静态封面。控制中心、设置页等素材保留原尺寸。\n\n",
    "点击图标包即可选中；再点已选包会提示“再次点击删除”，继续点击才删除。选择“系统原图标”可恢复；停用本功能也会恢复。\n\n",
    "切换需要数秒，请等待完成后返回桌面查看。系统页面退出重进后生效。覆盖当前图标包前，先切回系统原图标，投递完成后再重新选择。\n\n",
    "请先在Chaos中恢复系统原图标，并关闭其资源图标钩子，避免两个功能同时控制相同图标。仅适配小米手环10 Pro / 3.101.043。\0"
);
unsafe fn row(ui: &UiV1, text: *const u8, subtitle: *const u8, action: u32, flags: u32) -> bool {
    (ui.row)(ui.parent, text, subtitle, action, flags) != 0
}
unsafe extern "C" fn render(page: u32, ui: *const UiV1) -> i32 {
    if !ACTIVE
        || HOST.is_null()
        || ui.is_null()
        || (*ui).size != size_of::<UiV1>() as u32
        || (*ui).abi != ABI_V1
        || (*ui).owner != (*HOST).owner
    {
        return -1;
    }
    let ui = &*ui;
    let mut ok = true;
    match page {
        0 => {
            ok &= row(ui, "更换图标\0".as_ptr(), ptr::null(), 10, ROW_LINK);
            ok &= row(ui, "说明\0".as_ptr(), ptr::null(), 11, ROW_LINK);
        }
        1 => {
            ok &= row(
                ui,
                "系统原图标\0".as_ptr(),
                catalog::MESSAGE.as_ptr(),
                1,
                ROW_RADIO
                    | if CHOICE.desired.empty() {
                        ROW_CHECKED
                    } else {
                        0
                    },
            );
            for pack in catalog::entries() {
                let subtitle = if CHOICE.armed == pack.name {
                    "再次点击删除\0".as_ptr()
                } else if CHOICE.desired == pack.name {
                    if PENDING.is_some() || icons::busy() {
                        "正在应用…\0".as_ptr()
                    } else {
                        ptr::null()
                    }
                } else {
                    ptr::null()
                };
                ok &= row(
                    ui,
                    pack.name.0.as_ptr(),
                    subtitle,
                    pack.action,
                    ROW_RADIO
                        | ROW_WRAP
                        | if CHOICE.desired == pack.name {
                            ROW_CHECKED
                        } else {
                            0
                        },
                );
            }
        }
        2 => {
            ok &= row(ui, HELP.as_ptr(), ptr::null(), 0, ROW_TEXT);
        }
        _ => return -1,
    }
    if ok {
        0
    } else {
        -2
    }
}
unsafe extern "C" fn event(page: u32, action: u32) -> i32 {
    if !ACTIVE || HOST.is_null() {
        return -1;
    }
    if page == 0 && (action == 10 || action == 11) {
        CHOICE.armed = Name::EMPTY;
        if action == 10 && !catalog::busy() {
            catalog::request_scan();
        }
        NAV_AT = Some(fw_api::capture_now_ms());
        return ((*HOST).open_page)((*HOST).owner, if action == 10 { 1 } else { 2 });
    }
    if page != 1 {
        return -1;
    }
    if icons::busy() || PENDING.is_some() || catalog::busy() || DELETE.is_some() {
        return 0;
    }
    let name = if action == 1 {
        Name::EMPTY
    } else {
        let Some(name) = catalog::lookup(action) else {
            return -1;
        };
        name
    };
    match CHOICE.click(name) {
        Action::Arm => {
            ARMED_AT = fw_api::capture_now_ms();
        }
        Action::Select(name) => {
            PENDING = Some(name);
            PERSIST = true;
        }
        Action::Delete(name) => {
            PENDING = Some(Name::EMPTY);
            PERSIST = true;
            DELETE = Some(name);
        }
    }
    redraw();
    0
}
unsafe extern "C" fn poll(_timer: u32) {
    if !ACTIVE {
        return;
    }
    let now = fw_api::capture_now_ms();
    if !CHOICE.armed.empty() && now.wrapping_sub(ARMED_AT) >= 5000 {
        CHOICE.armed = Name::EMPTY;
        redraw();
    }
    if fw_api::screen_is_on()
        && now.wrapping_sub(MAINT_AT) >= 50
        && NAV_AT.is_none_or(|at| now.wrapping_sub(at) >= 400)
    {
        MAINT_AT = now;
        if PERSIST {
            if !settings::save(CHOICE.desired) {
                message("选择保存失败，请检查存储空间\0".as_bytes());
                return;
            }
            PERSIST = false;
            message(b"\0");
        }
        let was_scanning = catalog::scanning();
        catalog::scan_step();
        if was_scanning && !catalog::scanning() && !catalog::contains(CHOICE.desired) {
            CHOICE.desired = Name::EMPTY;
            CHOICE.armed = Name::EMPTY;
            PENDING = Some(Name::EMPTY);
            PERSIST = true;
            redraw();
            return;
        }
        if let Some(name) = PENDING {
            if !icons::busy() && animation::shutdown() {
                catalog::set_current(name);
                icons::begin();
                PENDING = None;
                redraw();
            }
        }
        let busy = icons::busy();
        icons::tick();
        res_hook::cache_step();
        if busy && !icons::busy() {
            redraw();
        }
        if PENDING.is_none() && !icons::busy() && !res_hook::pending() {
            if let Some(name) = DELETE.take() {
                catalog::delete(name);
            }
            catalog::delete_step();
        }
    }
    // A queued switch must finish unbinding old frames. Recruiting players
    // again between shutdown passes would prevent the switch from completing.
    if PENDING.is_none() {
        animation::tick();
    }
    if fw_api::timer_owned(TIMER, poll as *const () as u32) {
        let period = if ANIMATION_PERIOD == 0 {
            50
        } else {
            ANIMATION_PERIOD.min(50)
        };
        if mem::rd32(TIMER as *const u32) != period {
            fw_api::timer_set_period(TIMER, period);
        }
    }
}
#[export_name = "cube_plugin"]
static DESCRIPTOR: PluginV1 = PluginV1 {
    size: size_of::<PluginV1>() as u32,
    magic: DESCRIPTOR_MAGIC,
    abi: ABI_V1,
    id: b"system-icons\0".as_ptr(),
    page_count: 3,
    activate: Some(activate),
    deactivate: Some(deactivate),
    title: Some(title),
    render: Some(render),
    event: Some(event),
};
#[no_mangle]
pub unsafe extern "C" fn cube_module_ctor() {
    #[cfg(target_arch = "arm")]
    if !REGISTERED && cube_sdk::register_043(&DESCRIPTOR) == 0 {
        REGISTERED = true;
    }
}
#[used]
#[link_section = ".init_array"]
static CTOR: unsafe extern "C" fn() = cube_module_ctor;
#[no_mangle]
pub unsafe extern "C" fn module_main() -> i32 {
    cube_module_ctor();
    if REGISTERED {
        0
    } else {
        -1
    }
}
#[cfg(not(test))]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {
        core::hint::spin_loop();
    }
}
