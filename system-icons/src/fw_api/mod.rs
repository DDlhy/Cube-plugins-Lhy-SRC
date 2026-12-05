// SPDX-License-Identifier: AGPL-3.0-only
// Exact p67/.043 ABI adapted from Chaos b2dcd6b; see PROVENANCE.md.
pub mod dynamic_icon;
mod signatures;
use crate::mem::{rd32, rd8, safe_ptr};
use core::mem::transmute;

macro_rules! call {
    ($name:ident,$address:expr,($($arg:ident:$ty:ty),*)->$ret:ty) => {
        pub unsafe fn $name($($arg:$ty),*) -> $ret {
            let f: unsafe extern "C" fn($($ty),*) -> $ret = transmute($address as usize);
            f($($arg),*)
        }
    }
}
call!(timer_create,0x0c587ed1,(cb:u32,period:u32,data:u32)->u32);
call!(timer_set_period,0x0c16d545,(timer:u32,period:u32)->());
call!(timer_delete,0x0c588129,(timer:u32)->());
call!(open,0x0c1d0a29,(path:*const u8,flags:u32,mode:u32)->i32);
call!(read,0x0c1d129d,(fd:i32,out:*mut u8,count:u32)->i32);
call!(write,0x0c1d2641,(fd:i32,data:*const u8,count:u32)->i32);
call!(close,0x0c1b9e49,(fd:i32)->i32);
call!(fsync,0x0c1d2a7d,(fd:i32)->i32);
call!(rename,0x0c1d12e9,(from:*const u8,to:*const u8)->i32);
call!(remove,0x0c1eabe1,(path:*const u8)->i32);
call!(mkdir,0x0c1d05e9,(path:*const u8,mode:u32)->i32);
call!(opendir,0x0c1e4529,(path:*const u8)->u32);
call!(readdir,0x0c1e4591,(dir:u32)->u32);
call!(closedir,0x0c1e4565,(dir:u32)->i32);
call!(lseek,0x0c1d0525,(fd:i32,offset:i64,origin:u32)->i64);
call!(heap_malloc,0x0c1f903d,(bytes:u32)->u32);
call!(fw_str_dup,0x0c1f06b5,(text:*const u8)->u32);
call!(fw_free,0x0c1f8ff9,(address:u32)->());
call!(fw_img_free_by_path,0x0c5890d1,(source:u32)->());
call!(launcher_refresh_app,0x0c513bc1,(id:u32)->());
call!(fw_list_head,0x0c589051,(list:u32)->u32);
call!(obj_child_count,0x0c5881d9,(object:u32)->i32);
call!(obj_get_child,0x0c5886e1,(object:u32,index:u32)->u32);
call!(background_image_set_source,0x0c587fa1,(object:u32,source:u32)->());
call!(page_by_index,0x0ca6a7cd,(manager:u32,index:u32)->u32);

pub mod oflag {
    pub const RDONLY: u32 = 1;
}
pub mod seek {
    pub const SET: u32 = 0;
    pub const END: u32 = 2;
}
pub const APP_REGISTRY: u32 = 0x200eb640;
pub const APPN_ICON: u32 = 0x0c;
pub const APPN_ID: u32 = 0x10;
pub const LAUNCHER_DESKTOP_LIST: u32 = 0x200d0cbc;

pub unsafe fn identity_matches() -> bool {
    signatures::SIGNATURES.iter().all(|(address, bytes)| {
        bytes
            .iter()
            .enumerate()
            .all(|(i, expected)| rd8((*address + i as u32) as *const u8) == *expected)
    })
}
pub unsafe fn timer_owned(timer: u32, callback: u32) -> bool {
    safe_ptr(timer) && rd32((timer + 8) as *const u32) == callback
}
pub unsafe fn screen_is_on() -> bool {
    rd8(0x2013fbd2 as *const u8) == 2
}
pub unsafe fn read_all(fd: i32, out: &mut [u8]) -> bool {
    let mut done = 0;
    while done < out.len() {
        let n = read(fd, out.as_mut_ptr().add(done), (out.len() - done) as u32);
        if n <= 0 || n as usize > out.len() - done {
            return false;
        }
        done += n as usize;
    }
    true
}
pub fn capture_now_ms() -> u32 {
    #[repr(C, align(8))]
    struct Timespec {
        sec: i64,
        nsec: i32,
        pad: i32,
    }
    let mut value = Timespec {
        sec: 0,
        nsec: 0,
        pad: 0,
    };
    unsafe {
        let f: unsafe extern "C" fn(i32, *mut Timespec) -> i32 = transmute(0x0c201fe1usize);
        if f(1, &mut value) != 0 {
            return 0;
        }
    }
    (value.sec as u32)
        .wrapping_mul(1000)
        .wrapping_add(value.nsec as u32 / 1_000_000)
}
