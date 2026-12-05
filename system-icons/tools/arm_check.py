#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Run the real ARM plugin with modeled .043 VFS, UI, registry and timers.
Explicit manual feature-package acceptance, outside Cube's platform-only CI.
"""

import argparse
import importlib.util
import json
import struct
from pathlib import Path
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP
from verify_firmware import ROOT, verify

DATA = "/data/cube/system-icons"
ICON = DATA + "/icon"
ROW, NAV, REDRAW = 0x20001001, 0x20001011, 0x20001021
FS_OPEN = 0x1C057C51


def native(size=96):
    return (
        b"\x19\x10\0\0"
        + struct.pack("<HHI", size, size, size * 4)
        + bytes((140, 180, 230, 255)) * size * size
    )


def animation():
    blocks = []
    for value in (0, 1):
        blocks.append(bytes((255, value)) * 72)
    table = 1084
    payload = table + 24
    header = struct.pack("<4s4H4I32s", b"DGF1", 96, 96, 2, 0, 200, 0, table, payload, bytes(32))
    palette = bytes((80, 160, 240, 255, 200, 90, 160, 255)) + bytes(1016)
    records = struct.pack("<III", 100, payload, len(blocks[0])) + struct.pack(
        "<III", 100, payload + len(blocks[0]), len(blocks[1])
    )
    return header + palette + records + b"".join(blocks)


def adapter(cube):
    spec = importlib.util.spec_from_file_location("cube_arm_loader", cube / "tests/arm_smoke.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def machine_type(base):
    class Machine(base.Machine):
        def __init__(self, firmware):
            super().__init__(firmware)
            self.cpu.mem_map(0x2C0C0000, 0x1000000)
            self.cpu.mem_write(0x2C0C0000, firmware)
            self.cpu.mem_write(0x2013FBD2, b"\x02")
            self.cpu.mem_write(0x20103340, b"/")
            self.put32(0x20103344, 4096)
            self.put32(0x2010334C, FS_OPEN)
            self.dirs.update(["/data/cube", DATA, DATA + "/settings", ICON])
            self.files["/dev/cube"] = b""
            self.descriptor = 0
            self.timers = {}
            self.now = 0
            self.in_event = False
            self.rows = []
            self.redraws = []
            self.navigation = []
            self.children = {}
            self.freed = []
            self.frames_published = 0
            self.fail_set = False
            self.fail_malloc = False
            self.short_io = 0
            self.fail_fsync = False
            self.desktop = True
            self.fs_paths = []
            self.registry = {}
            self.originals = {}
            self.icon_ids = {}
            self.icon_objects = {}
            self.dropped = []
            self.api.update(
                {
                    0x0C587ED0: self.make_timer,
                    0x0C16D544: self.period,
                    0x0C588128: self.delete_timer,
                    0x0C201FE0: self.clock,
                    0x0C1D2640: self.write_plugin,
                    0x0C1D129C: self.read_plugin,
                    0x0C1D2A7C: lambda a: -1 if self.fail_fsync else 0,
                    0x0C1F903C: lambda a: 0 if self.fail_malloc else self.alloc(a[0]),
                    0x0C1F06B4: self.strdup,
                    0x0C1F8FF8: lambda a: self.freed.append(a[0]) or 0,
                    0x0C5890D0: lambda a: self.dropped.append(a[0]) or 0,
                    0x0C589050: lambda a: 0x20080000 if self.desktop else 0,
                    0x0C513BC0: self.refresh,
                    0x0C5881D8: lambda a: len(self.children.get(a[0], [])),
                    0x0C5886E0: lambda a: self.children[a[0]][a[1]],
                    0x0C587FA0: self.set_source,
                    0x0C51805C: lambda a: self.icon_ids.get(a[0], 0),
                    0x0CA6A7CC: lambda a: self.top_desc,
                    FS_OPEN & ~1: self.original_fs,
                    ROW & ~1: self.row,
                    NAV & ~1: lambda a: self.navigation.append(tuple(a[:2])) or 0,
                    REDRAW & ~1: lambda a: self.redraws.append(a[0]) or 0,
                }
            )
            self.cpu.hook_add(UC_HOOK_CODE, self.firmware_hook, begin=ROW & ~1, end=REDRAW & ~1)
            self.cpu.hook_add(
                UC_HOOK_CODE, self.firmware_hook, begin=FS_OPEN & ~1, end=FS_OPEN & ~1
            )
            self.top_desc = self.alloc(128)
            self.cpu.mem_write(self.top_desc + 0x16, struct.pack("<H", 16))
            self.cpu.mem_write(0x2013EDE4, struct.pack("<HH", 1, 1))
            root = self.alloc(128)
            grid = self.alloc(0x900)
            self.grid = grid
            self.put32(0x201102F4, root)
            self.put32(0x201102EC, grid)
            self.put32(grid, 0x2CD2024C)
            self.put32(grid + 0x89C, 1)
            self.children[root] = [grid]
            self.children[grid] = []
            head = self.alloc(64)
            self.put32(0x200EB640, head)
            nodes = []
            for stem, appid in [
                ("activities", 100),
                ("alarm", 101),
                ("settings", 102),
                ("perpetual_calendar", 69),
            ]:
                node = self.alloc(80)
                nodes.append(node)
                source = self.text("/resource/app/launcher/" + stem + ".bin")
                self.put32(node + 0x0C, source)
                self.cpu.mem_write(node + 0x10, struct.pack("<H", appid))
                self.registry[appid] = node
                self.originals[appid] = source
                object = self.alloc(160)
                self.icon_objects[appid] = object
                self.icon_ids[object] = appid
                self.put32(object, 0x2CCE61EC)
                self.put32(object + 0x34, source)
                self.cpu.mem_write(object + 0x1C, struct.pack("<4i", 50, 50, 145, 145))
                self.children[grid].append(object)
            self.put32(head + 4, nodes[0])
            for i, node in enumerate(nodes):
                self.put32(node + 4, nodes[i + 1] if i + 1 < len(nodes) else head)

        def text(self, s):
            encoded = s.encode() + b"\0"
            p = self.alloc(len(encoded))
            self.cpu.mem_write(p, encoded)
            return p

        def add_pack(self, name, files):
            self.dirs.add(ICON + "/" + name)
            for file, data in files.items():
                self.files[ICON + "/" + name + "/" + file] = data

        def make_timer(self, a):
            assert not self.in_event
            p = self.alloc(32)
            self.cpu.mem_write(p, struct.pack("<6I", a[1], 0, a[0], a[2], 0xFFFFFFFF, 0))
            self.timers[p] = a[0]
            return p

        def period(self, a):
            assert a[0] in self.timers
            self.put32(a[0], a[1])
            return 0

        def delete_timer(self, a):
            assert a[0] in self.timers
            del self.timers[a[0]]
            self.cpu.mem_write(a[0], bytes(24))
            return 0

        def clock(self, a):
            self.cpu.mem_write(
                a[1], struct.pack("<qii", self.now // 1000, self.now % 1000 * 1000000, 0)
            )
            return 0

        def tick(self, count=1):
            for _ in range(count):
                self.now += 50
                for timer, cb in list(self.timers.items()):
                    if timer in self.timers:
                        self.call(cb, timer)

        def write_plugin(self, a):
            assert not self.in_event, "filesystem mutation during an input callback"
            if self.fds[a[0]][0] == "/dev/cube":
                magic, self.descriptor, z1, z2 = struct.unpack("<4I", self.cpu.mem_read(a[1], 16))
                assert a[2] == 16 and magic == 0x31524243 and z1 == z2 == 0
                assert self.string(self.u32(self.descriptor + 12)) == "system-icons"
                return 16
            if self.short_io:
                a = a[:2] + [min(a[2], self.short_io), a[3]]
            return super().write(a)

        def read_plugin(self, a):
            if self.short_io:
                a = a[:2] + [min(a[2], self.short_io), a[3]]
            return super().read(a)

        def remove(self, a):
            assert not self.in_event, "delete during an input callback"
            return super().remove(a)

        def strdup(self, a):
            return self.text(self.string(a[0]))

        def source(self, appid):
            return self.u32(self.registry[appid] + 0x0C)

        def refresh(self, a):
            assert not self.in_event, "native launcher rebuild in input dispatch"
            if self.desktop and a[0] in self.icon_objects:
                self.set_source([self.icon_objects[a[0]], self.source(a[0])])
            return 0

        def set_source(self, a):
            assert not self.in_event
            if self.fail_set:
                return 0
            source = a[1]
            if bytes(self.cpu.mem_read(source, 1)) == b"\x19":
                self.frames_published += 1
            else:
                source = self.text(self.string(source))  # Native setter owns its path copy.
            self.put32(a[0] + 0x34, source)
            return 0

        def original_fs(self, a):
            path = "/" + self.string(a[1])
            self.fs_paths.append(path)
            return 9 if path in self.files else 0

        def row(self, a):
            flags = self.u32(self.cpu.reg_read(UC_ARM_REG_SP))
            self.rows.append((self.string(a[1]), self.string(a[2]), a[3], flags))
            return len(self.rows)

        def render(self, page):
            self.rows = []
            assert self.call(self.callbacks[3], page, self.ui) == 0
            return self.rows.copy()

        def event(self, page, action):
            self.in_event = True
            try:
                return self.call(self.callbacks[4], page, action)
            finally:
                self.in_event = False

        def choose(self, name):
            row = next(r for r in self.render(1) if r[0] == name)
            return self.event(1, row[2])

        def bind(self, binary, address=0x21000000, owner=0x23FFE10A):
            symbols = self.load(binary, address)
            assert self.call(symbols["module_main"]) == 0
            assert self.descriptor == symbols["cube_plugin"] and self.u32(self.descriptor + 16) == 3
            self.callbacks = [self.u32(self.descriptor + 20 + 4 * i) for i in range(5)]
            self.host, self.ui = self.alloc(), self.alloc()
            self.cpu.mem_write(self.host, struct.pack("<5I", 20, 1, owner, NAV, REDRAW))
            self.cpu.mem_write(self.ui, struct.pack("<5I", 20, 1, owner, self.alloc(), ROW))
            return symbols

    return Machine


def check(cube, firmware, binary):
    Machine = machine_type(adapter(cube))
    m = Machine(firmware)
    a = "极光 A"
    b = "Minimal"
    long = "星" * 20
    m.add_pack(
        a,
        {
            "activities.bin": native(),
            "alarm.bin": native(),
            "activities_anim.bin": animation(),
            "animations.bin": struct.pack("<4s4HQ", b"CIA1", 96, 96, 38, 0, 1),
        },
    )
    m.add_pack(b, {"settings.bin": native(112), "ctrl_setting.bin": native(32)})
    m.add_pack(long, {"alarm.bin": native()})
    m.short_io = 17
    m.bind(binary)
    assert m.call(m.callbacks[0], m.host) == 0 and len(m.timers) == 1
    assert [r[0] for r in m.render(0)] == ["更换图标", "说明"]
    help_rows = m.render(2)
    assert len(help_rows) == 1 and help_rows[0][3] == 32
    assert help_rows[0][0].startswith(
        "将图标包投递到/data/cube/system-icons/icon/<图标包名称>/图标文件"
    )
    m.tick(200)
    assert [r[0] for r in m.render(1)] == ["系统原图标", b, long, a]
    assert m.choose(a) == 0
    m.tick(220)
    assert m.string(m.source(100)) == ICON + "/" + a + "/activities.bin"
    assert m.string(m.source(101)) == ICON + "/" + a + "/alarm.bin"
    assert m.source(102) == m.originals[102]
    assert m.frames_published > 0, "real DGF1 data should be decoded and published"
    source = m.u32(m.icon_objects[100] + 0x34)
    assert m.u32(source) == 0xA19
    published = m.frames_published
    m.cpu.mem_write(0x2013FBD2, b"\0")
    m.tick(5)
    assert m.frames_published == published, "screen off must not decode or publish"
    m.cpu.mem_write(0x2013FBD2, b"\x02")
    m.tick(8)
    assert m.frames_published > published
    published = m.frames_published
    m.put32(m.grid + 0x8AC, 30)
    m.tick(3)
    assert m.frames_published == published, "scrolling must pause frame uploads"
    m.tick(5)
    assert m.frames_published > published
    # A different UI module's derived native grid class remains readable.
    derived = m.alloc(36)
    m.put32(derived, 0x2CD2024C)
    m.put32(m.grid, derived)
    m.tick(5)
    assert m.frames_published > published
    m.put32(m.grid, 0x2CD2024C)
    assert m.choose(b) == 0
    m.tick(220)
    assert m.source(100) == m.originals[100] and m.source(101) == m.originals[101]
    assert m.string(m.source(102)) == ICON + "/" + b + "/settings.bin"
    m.files["/resource/app/control_center/icon/setting_all.bin"] = native(32)
    path = m.text("resource/app/control_center/icon/setting_all.bin")
    assert m.call(m.u32(0x2010334C), 0x20103340, path, 2) > 0
    assert m.fs_paths[-1] == ICON + "/" + b + "/ctrl_setting.bin"
    missing = m.text("resource/app/settings/icon/notify.bin")
    m.call(m.u32(0x2010334C), 0x20103340, missing, 2)
    assert m.fs_paths[-1] == "/resource/app/settings/icon/notify.bin"
    assert m.choose(b) == 0
    assert next(r for r in m.render(1) if r[0] == b)[1] == "再次点击删除"
    assert ICON + "/" + b in m.dirs
    snapshot = dict(m.files)
    assert m.choose(b) == 0
    assert m.files == snapshot
    m.tick(240)
    assert ICON + "/" + b not in m.dirs
    assert m.source(102) == m.originals[102]
    assert all(not r[0] == b for r in m.render(1))
    assert not m.fds and not m.handles, "VFS handles must be closed"
    # Longer Unicode names exercise registry matching beyond the old 95-byte path.
    assert m.choose(long) == 0
    m.tick(220)
    assert m.string(m.source(101)) == ICON + "/" + long + "/alarm.bin"
    assert m.choose("系统原图标") == 0
    m.tick(220)
    assert m.source(101) == m.originals[101]
    assert m.choose(a) == 0
    m.tick(220)
    assert m.call(m.callbacks[1]) == 0 and not m.timers
    assert m.u32(0x2010334C) == FS_OPEN
    assert all(m.source(i) == m.originals[i] for i in m.registry)
    assert not m.fds and not m.handles
    print(
        "PASS ARM: exact home/help, Unicode packs, radios, static fallback, DGF1, screen/scroll gates, resource redirects, triple-click deletion, complete deactivation"
    )
    # Fresh generation with the same data: settings and hook/timer ownership handoff.
    m.bind(binary, 0x21800000, 0x23FFE20B)
    assert m.call(m.callbacks[0], m.host) == 0
    m.tick(240)
    assert next(r for r in m.render(1) if r[0] == a)[3] & 8
    assert m.string(m.source(100)) == ICON + "/" + a + "/activities.bin"
    # Deactivation must fail honestly if the native setter cannot release a frame.
    m.fail_set = True
    assert m.call(m.callbacks[1]) != 0 and len(m.timers) == 1
    m.fail_set = False
    ours = m.u32(0x2010334C)
    m.put32(0x2010334C, 0x20001041)
    assert m.call(m.callbacks[1]) != 0 and len(m.timers) == 1
    m.put32(0x2010334C, ours)
    assert m.call(m.callbacks[1]) == 0 and not m.timers
    print(
        "PASS ARM: settings persist across generation changes; failed unbind/foreign hook prevents false deactivation"
    )
    n = Machine(firmware)
    n.bind(binary)
    sample = json.loads((ROOT / "tools/firmware-samples.json").read_text())["samples"][0]["address"]
    byte = n.cpu.mem_read(sample, 1)[0]
    n.cpu.mem_write(sample, bytes([byte ^ 1]))
    assert n.call(n.callbacks[0], n.host) != 0 and not n.timers and n.u32(0x2010334C) == FS_OPEN
    print("PASS ARM: incorrect firmware rejected before native calls or hooks")
    # Failed persistence cannot silently publish a choice that will disappear
    # after a restart. Malformed/missing assets keep native originals intact.
    q = Machine(firmware)
    q.add_pack("Broken", {"alarm.bin": b"not a native image"})
    q.add_pack("Good", {"activities.bin": native()})
    q.bind(binary)
    assert q.call(q.callbacks[0], q.host) == 0
    q.tick(200)
    q.choose("Broken")
    q.tick(220)
    assert all(q.source(i) == q.originals[i] for i in q.registry)
    q.fail_fsync = True
    q.choose("Good")
    q.tick(5)
    assert q.source(100) == q.originals[100]
    q.fail_fsync = False
    q.tick(220)
    assert q.string(q.source(100)) == ICON + "/Good/activities.bin"
    # Flat-pack deletion cannot recurse into a child directory or touch a sibling.
    q.dirs.add(ICON + "/Good/nested")
    q.files[ICON + "/Good/nested/keep.bin"] = native()
    q.files[DATA + "/settings/keep.bin"] = b"outside sentinel"
    q.choose("Good")
    q.choose("Good")
    q.tick(240)
    assert q.files[ICON + "/Good/nested/keep.bin"] == native()
    assert q.files[DATA + "/settings/keep.bin"] == b"outside sentinel"
    assert ICON + "/Good" in q.dirs and q.source(100) == q.originals[100]
    assert q.call(q.callbacks[1]) == 0 and not q.timers and not q.fds and not q.handles
    print(
        "PASS ARM: malformed files fall back, failed settings retry, deletion remains inside one flat pack"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cube-root", type=Path, required=True)
    p.add_argument("--firmware", type=Path, required=True)
    p.add_argument("--module", type=Path, required=True)
    a = p.parse_args()
    check(a.cube_root.resolve(), verify(a.firmware), a.module.read_bytes())


if __name__ == "__main__":
    main()
