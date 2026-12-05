// SPDX-License-Identifier: AGPL-3.0-only
// Unchanged mappings from Chaos-Module b2dcd6b / res_hook.rs.
pub struct Rule {
    /// 源目录前缀, 含结尾 '/'
    pub dir: &'static [u8],
    /// 源文件名(路径最后一段, 含 .bin)
    pub name: &'static [u8],
    /// 包里的素材 stem(与 build_icon_pack.py 出的文件名一致)
    pub stem: &'static [u8],
}

/// 系统 UI 图标映射表。stem 一律 `ctrl_` / `set_` / `cal_` 前缀, 与桌面那 38 个
/// 扁平 stem 隔开 —— 两者放在同一个包目录里, 名字撞了就等于换错图。
///
/// 素材侧的取名规则: CIPK 容器只接受 `^[A-Za-z0-9_]+\.bin$` 的扁平名(投递脚本
/// icon_pack.lua 按这条正则挡路径穿越), 所以这里不能写目录结构。
pub const RULES: [Rule; 106] = [
    // ---- 控制中心(快捷开关) ----
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"flashlight_all.bin",
        stem: b"ctrl_flashlight",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"setting_all.bin",
        stem: b"ctrl_setting",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"battery_all.bin",
        stem: b"ctrl_battery",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"bright_open.bin",
        stem: b"ctrl_bright",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"alarm_all.bin",
        stem: b"ctrl_alarm",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"findphone_all.bin",
        stem: b"ctrl_findphone",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"disturb_open.bin",
        stem: b"ctrl_disturb",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"raise_open.bin",
        stem: b"ctrl_raise",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"game_mode.bin",
        stem: b"ctrl_game",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"phone_conn.bin",
        stem: b"ctrl_phone_conn",
    },
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"phone_disconn.bin",
        stem: b"ctrl_phone_disconn",
    },
    // 勿扰动画与终态共用原尺寸画布，避免切帧时换回系统图。
    Rule {
        dir: b"/resource/app/control_center/icon/",
        name: b"dnd_0.bin",
        stem: b"ctrl_dnd",
    },
    // ---- 设置页(每行左侧的小图) ----
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"notify.bin",
        stem: b"set_notify",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"desktop.bin",
        stem: b"set_desktop",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"display.bin",
        stem: b"set_display",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"disturb.bin",
        stem: b"set_disturb",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"safe.bin",
        stem: b"set_safe",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"battery.bin",
        stem: b"set_battery",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"motion.bin",
        stem: b"set_motion",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"preference.bin",
        stem: b"set_preference",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"my_device.bin",
        stem: b"set_mydevice",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"wrist.bin",
        stem: b"set_wrist",
    },
    Rule {
        dir: b"/resource/app/settings/icon/",
        name: b"hr_broadcast.bin",
        stem: b"set_hr",
    },
    // ---- 日历磁贴底图 ----
    // 换这张**不会**盖掉日期: 星期与日期数字是固件画在图上的两枚文字, 它们照旧画,
    // 只是底图变成我们的。所以这张素材必须挑**浅色底** —— 深色底会让深色日期字糊掉。
    Rule {
        dir: b"/resource/app/perpetual_calendar/",
        name: b"calendar_background_icon.bin",
        stem: b"cal_background",
    },
    // NFC 卡包：保留目录区分，覆盖两组区域卡片；排除六张系统状态图标。
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"access_card_01.bin",
        stem: b"card_access_card_01",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"access_card_02.bin",
        stem: b"card_access_card_02",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"access_card_03.bin",
        stem: b"card_access_card_03",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"access_card_04.bin",
        stem: b"card_access_card_04",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"access_card_sdoor.bin",
        stem: b"card_access_card_sdoor",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"access_card_work.bin",
        stem: b"card_access_card_work",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"bank_card_mastercard.bin",
        stem: b"card_bank_card_mastercard",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"bank_card_visa.bin",
        stem: b"card_bank_card_visa",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"car_card_biyadi.bin",
        stem: b"card_car_card_biyadi",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"car_card_brnd.bin",
        stem: b"card_car_card_brnd",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"car_card_fangchengbao.bin",
        stem: b"card_car_card_fangchengbao",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"car_card_lot1.bin",
        stem: b"card_car_card_lot1",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"car_card_tengshi.bin",
        stem: b"card_car_card_tengshi",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"car_card_xia1.bin",
        stem: b"card_car_card_xia1",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"car_card_yangwang.bin",
        stem: b"card_car_card_yangwang",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"car_card_yu7.bin",
        stem: b"card_car_card_yu7",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"ecc.bin",
        stem: b"card_ecc",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"ecc_student.bin",
        stem: b"card_ecc_student",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsuchangzhou.bin",
        stem: b"card_jiangsu_transit_card_jiangsuchangzhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsuhuaian.bin",
        stem: b"card_jiangsu_transit_card_jiangsuhuaian",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsuhuaihai.bin",
        stem: b"card_jiangsu_transit_card_jiangsuhuaihai",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsujinling.bin",
        stem: b"card_jiangsu_transit_card_jiangsujinling",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsukunshan.bin",
        stem: b"card_jiangsu_transit_card_jiangsukunshan",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsulianyungang.bin",
        stem: b"card_jiangsu_transit_card_jiangsulianyungang",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsunantong.bin",
        stem: b"card_jiangsu_transit_card_jiangsunantong",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsusuqian.bin",
        stem: b"card_jiangsu_transit_card_jiangsusuqian",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsusuzhou.bin",
        stem: b"card_jiangsu_transit_card_jiangsusuzhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsutaizhou.bin",
        stem: b"card_jiangsu_transit_card_jiangsutaizhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsuwuxi.bin",
        stem: b"card_jiangsu_transit_card_jiangsuwuxi",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsuyancheng.bin",
        stem: b"card_jiangsu_transit_card_jiangsuyancheng",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsuyangzhou.bin",
        stem: b"card_jiangsu_transit_card_jiangsuyangzhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/jiangsu/",
        name: b"transit_card_jiangsuzhenjiang.bin",
        stem: b"card_jiangsu_transit_card_jiangsuzhenjiang",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanchaozhou.bin",
        stem: b"card_lingnan_transit_card_lingnanchaozhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanguangfo.bin",
        stem: b"card_lingnan_transit_card_lingnanguangfo",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanheyuanyu.bin",
        stem: b"card_lingnan_transit_card_lingnanheyuanyu",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanhonghai.bin",
        stem: b"card_lingnan_transit_card_lingnanhonghai",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanlingyun.bin",
        stem: b"card_lingnan_transit_card_lingnanlingyun",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanmaocheng.bin",
        stem: b"card_lingnan_transit_card_lingnanmaocheng",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanmojiang.bin",
        stem: b"card_lingnan_transit_card_lingnanmojiang",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanrongjiang.bin",
        stem: b"card_lingnan_transit_card_lingnanrongjiang",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanshaozhou.bin",
        stem: b"card_lingnan_transit_card_lingnanshaozhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanwuyi.bin",
        stem: b"card_lingnan_transit_card_lingnanwuyi",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanyangcheng.bin",
        stem: b"card_lingnan_transit_card_lingnanyangcheng",
    },
    Rule {
        dir: b"/resource/app/nfccard/lingnan/",
        name: b"transit_card_lingnanzhaoqing.bin",
        stem: b"card_lingnan_transit_card_lingnanzhaoqing",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_beijing.bin",
        stem: b"card_transit_card_beijing",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_chongqing.bin",
        stem: b"card_transit_card_chongqing",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_dalian.bin",
        stem: b"card_transit_card_dalian",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_ganzhou.bin",
        stem: b"card_transit_card_ganzhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_guangxi.bin",
        stem: b"card_transit_card_guangxi",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_haerbin.bin",
        stem: b"card_transit_card_haerbin",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_hainan.bin",
        stem: b"card_transit_card_hainan",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_hangzhou.bin",
        stem: b"card_transit_card_hangzhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_hefei.bin",
        stem: b"card_transit_card_hefei",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_hongcheng.bin",
        stem: b"card_transit_card_hongcheng",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_hongshan.bin",
        stem: b"card_transit_card_hongshan",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_jilin.bin",
        stem: b"card_transit_card_jilin",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_jinhua.bin",
        stem: b"card_transit_card_jinhua",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_kunming.bin",
        stem: b"card_transit_card_kunming",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_lanzhou.bin",
        stem: b"card_transit_card_lanzhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_ningbo.bin",
        stem: b"card_transit_card_ningbo",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_qingdao.bin",
        stem: b"card_transit_card_qingdao",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_quancheng.bin",
        stem: b"card_transit_card_quancheng",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_rongcheng.bin",
        stem: b"card_transit_card_rongcheng",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_shanghai.bin",
        stem: b"card_transit_card_shanghai",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_shaoxing.bin",
        stem: b"card_transit_card_shaoxing",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_shengjing.bin",
        stem: b"card_transit_card_shengjing",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_shenzhen.bin",
        stem: b"card_transit_card_shenzhen",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_taizhou.bin",
        stem: b"card_transit_card_taizhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_tianfu.bin",
        stem: b"card_transit_card_tianfu",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_tianjin.bin",
        stem: b"card_transit_card_tianjin",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_tuocheng.bin",
        stem: b"card_transit_card_tuocheng",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_wuhan.bin",
        stem: b"card_transit_card_wuhan",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_xiamen.bin",
        stem: b"card_transit_card_xiamen",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_xian.bin",
        stem: b"card_transit_card_xian",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_xiaoxiang.bin",
        stem: b"card_transit_card_xiaoxiang",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_xizang.bin",
        stem: b"card_transit_card_xizang",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_yanzhao.bin",
        stem: b"card_transit_card_yanzhao",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_yinchuan.bin",
        stem: b"card_transit_card_yinchuan",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_zhengzhou.bin",
        stem: b"card_transit_card_zhengzhou",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"transit_card_zhuhai.bin",
        stem: b"card_transit_card_zhuhai",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"widget22.bin",
        stem: b"card_widget22",
    },
    Rule {
        dir: b"/resource/app/nfccard/",
        name: b"widget_card_bg.bin",
        stem: b"card_widget_card_bg",
    },
];
