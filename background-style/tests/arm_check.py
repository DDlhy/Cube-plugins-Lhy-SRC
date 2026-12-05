# SPDX-License-Identifier: AGPL-3.0-only
"""Execute the actual feature ELF; native firmware/VFS/GPU leaves are models.

This is not a device test. The real compiled radio, persistence, lifecycle,
four-surface hooks, pixel filters and opacity ledger run on a Thumb CPU.
"""

import importlib.util
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build import firmware  # noqa: E402

ROW, REDRAW, OPEN_PAGE, WALK_RETURN = 0x20001001, 0x20001011, 0x20001021, 0x20001100
SETTINGS = "/data/cube/background-style/settings/"


def record(mode, generation):
    body = struct.pack("<3I", 0x31534742, generation, mode)
    return body + struct.pack("<I", zlib.crc32(body))


def driver(cube):
    spec = importlib.util.spec_from_file_location(
        "cube_target_driver", cube / "targets/band10pro-3.101.043/tests/driver.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def machine_type(base):
    class PackageMachine(base.Machine):
        def __init__(self, ap, binary):
            super().__init__(ap)
            self.cpu.mem_map(0x2C0C0000, 0x01000000)
            self.cpu.mem_write(0x2C0C0000, ap)
            self.cpu.mem_map(0x3C200000, 0x02000000)
            self.cpu.mem_map(0x00200000, 0x00100000)
            self.heap = 0x3C300000  # Real .043 native heap range, including timers.
            self.nodes = {}
            self.node_events = {}
            self.display_events = {}
            self.timers = {}
            self.rows = []
            self.walk_stack = []
            self.images = {}
            self.freed_images = []
            self.heap_blocks = {}
            self.property_writes = []
            self.redraws = []
            self.now = 1000
            self.short_io = 0
            self.fail_sync = False
            self.fail_timer = False
            self.fail_read = False
            self.capture_count = 0
            self.gradient = False
            self.descriptor = 0
            self.files["/dev/cube"] = b""
            self.files["/data/cube/background-style/resources/transparent.bin"] = (
                ROOT / "resources/transparent.bin"
            ).read_bytes()
            self.dirs.add(SETTINGS.rstrip("/"))
            self.cpu.mem_write(0x2013FBD2, b"\x02")
            self.display = self.alloc(800)
            self.put32(0x2010318C, self.display)
            self.put32(0x2010317C, 792)
            self.put32(0x20103180, self.display)
            self.put32(0x20103184, self.display)
            self.put32(self.display + 608, 1)
            self.api.update(
                {
                    0x0C587ED0: self.make_timer,
                    0x0C16D544: self.set_timer,
                    0x0C588128: self.delete_timer,
                    0x0C1D2640: self.write_feature,
                    0x0C1D129C: self.read_feature,
                    0x0C1D2A7C: lambda a: -1 if self.fail_sync else 0,
                    0x0C13C690: self.walk,
                    0x002BF7D4: lambda a: len(self.node_events.get(a[0], [])),
                    0x002BF7E8: lambda a: self.node_events[a[0]][a[1]],
                    0x002BF810: self.remove_event,
                    0x0C5883F0: self.add_event_record,
                    0x0C589578: lambda a: self.nodes[a[0]]["parent"],
                    0x0C5881C0: lambda a: self.nodes[a[0]]["hidden"] & a[1],
                    0x0C588960: self.hide,
                    0x0C5891B0: self.show,
                    0x0C1068A8: self.get_property,
                    0x0C5883F8: self.set_opacity,
                    0x0CAC0BB0: self.set_generic_property,
                    0x0C10CBB4: lambda a: 0,
                    0x0C105164: self.invalidate,
                    0x0C13CD54: lambda a: 336,
                    0x0C13CD74: lambda a: 480,
                    0x0C201FE0: self.clock,
                    0x1C07AB48: lambda a: len(self.display_events.get(a[0], [])),
                    0x1C07A4B0: lambda a: self.display_events[a[0]][a[1]],
                    0x1C07A3E8: self.add_display_event,
                    0x1C07A6F8: self.remove_display_event,
                    0x1C036358: self.image_info,
                    0x0C587F38: self.make_image,
                    0x0CAC0DB8: self.free_image,
                    0x0CAC0878: self.snapshot,
                    0x0C1A78F0: lambda a: 0,
                    0x0C1A79B4: lambda a: 0,
                    0x0C187BB0: lambda a: 0,
                    0x0C588F88: lambda a: 0,
                    0x0C588448: lambda a: 0,
                    0x0C5890D0: lambda a: 0,
                    0x0C1F903C: self.heap_allocate,
                    0x0C1F8FF8: self.heap_release,
                    0x0C587FA0: self.set_image_source,
                    ROW & ~1: self.public_row,
                    REDRAW & ~1: lambda a: self.redraws.append(a[0]) or 0,
                    OPEN_PAGE & ~1: lambda a: 0,
                }
            )
            for start, end in [
                (0x00200000, 0x002FFFFF),
                (0x1C000000, 0x1C0FFFFF),
                (ROW & ~1, OPEN_PAGE & ~1),
            ]:
                self.cpu.hook_add(
                    UC_HOOK_CODE, self.firmware_hook, begin=start, end=end
                )
            self.cpu.hook_add(
                UC_HOOK_CODE, self.walk_return, begin=WALK_RETURN, end=WALK_RETURN
            )
            self.setup_home()
            self.symbols = self.load(binary, 0x21000000)
            assert self.call(self.symbols["module_main"]) == 0
            assert self.descriptor == self.symbols["cube_plugin"]
            self.callbacks = [self.u32(self.descriptor + 20 + i * 4) for i in range(5)]
            self.host, self.ui = self.alloc(), self.alloc()
            self.cpu.mem_write(
                self.host, struct.pack("<5I", 20, 1, 0x23FFE10A, OPEN_PAGE, REDRAW)
            )
            self.cpu.mem_write(
                self.ui, struct.pack("<5I", 20, 1, 0x23FFE10A, self.alloc(), ROW)
            )

        def make_node(self, parent=0, cls=0x2CCE0308, opacity=255):
            p = self.alloc(256)
            self.nodes[p] = {
                "parent": parent,
                "hidden": 0,
                "props": {29: opacity, 12: 24, 40: 0, 41: 255},
            }
            self.put32(p, cls)
            self.put32(p + 4, parent)
            self.cpu.mem_write(p + 28, struct.pack("<4i", 0, 0, 335, 479))
            return p

        def setup_home(self):
            owner = self.make_node(opacity=0)
            page = self.make_node(owner, opacity=0)
            foreground = self.make_node(page, 0x2CDBA8B4, opacity=255)
            self.launcher_background = foreground
            self.launcher = self.make_node(foreground, 0x2CD2024C)
            self.put32(0x201102F4, foreground)
            self.put32(0x201102EC, self.launcher)
            self.native_record(owner, 0x0C517D9D, page)
            self.owners = [owner]
            self.roots = [self.launcher]
            self.pages = [page]
            for slot, callback in [
                (0x2010FE50, 0x0C5036C5),
                (0x20110EF4, 0x0C527BBD),
                (0x201100E0, 0x0C50ABB5),
            ]:
                owner = self.make_node(opacity=0)
                page = self.make_node(owner, opacity=0)
                root = self.make_node(page, 0x2CDBA8B4)
                self.put32(slot, root)
                self.native_record(owner, callback, page)
                self.owners.append(owner)
                self.roots.append(root)
                self.pages.append(page)
            self.control = self.roots[1]
            self.button = self.make_node(self.control, 0x2CDB9D6C)
            self.button_child = self.make_node(self.button, 0x2CCE61EC, opacity=211)
            self.cpu.mem_write(self.button + 28, struct.pack("<4i", 0, 20, 155, 147))
            self.widget_card = self.make_node(self.roots[3])
            self.nodes[self.widget_card]["props"][40] = 0x12345678
            self.watchface = self.make_node(opacity=0)
            self.put32(0x20119778, self.watchface)
            self.put32(0x20119770, 17)
            self.put32(self.display + 696, self.watchface)

        def native_record(self, object, callback, data, filter=0):
            d = self.alloc(16)
            self.cpu.mem_write(d, struct.pack("<4I", callback, data, filter, 0))
            self.node_events.setdefault(object, []).append(d)
            return d

        def add_event_record(self, a):
            return self.native_record(a[0], a[1], a[3], a[2])

        def remove_event(self, a):
            entries = self.node_events.get(a[0], [])
            new = [d for d in entries if self.u32(d) != a[1]]
            self.node_events[a[0]] = new
            return len(entries) - len(new)

        def add_display_event(self, a):
            d = self.alloc(16)
            self.cpu.mem_write(d, struct.pack("<4I", a[1], a[3], a[2], 0))
            self.display_events.setdefault(a[0], []).append(d)
            return d

        def remove_display_event(self, a):
            self.display_events[a[0]].pop(a[1])
            return 1

        def walk(self, a):
            if a[1] == self.symbols["p67_find_live"]:
                wanted = self.u32(a[2])
                self.put32(a[2] + 4, wanted if wanted in self.nodes else 0)
                self.put32(a[2] + 8, len(self.nodes))
                return 0

            def beneath(object):
                if not a[0]:
                    return True
                for _ in range(32):
                    if object == a[0]:
                        return True
                    object = self.nodes.get(object, {}).get("parent", 0)
                    if not object:
                        break
                return False

            objects = [p for p in self.nodes if beneath(p)]
            if not objects:
                return 0
            self.walk_stack.append(
                [objects, 0, a[1], a[2], self.cpu.reg_read(UC_ARM_REG_LR)]
            )
            self.next_walk()
            return None

        def next_walk(self):
            objects, index, callback, cookie, original = self.walk_stack[-1]
            if index == len(objects):
                self.walk_stack.pop()
                self.cpu.reg_write(UC_ARM_REG_R0, 0)
                self.cpu.reg_write(UC_ARM_REG_PC, original)
                return
            self.cpu.reg_write(UC_ARM_REG_R0, objects[index])
            self.cpu.reg_write(UC_ARM_REG_R1, cookie)
            self.cpu.reg_write(UC_ARM_REG_LR, WALK_RETURN | 1)
            self.cpu.reg_write(UC_ARM_REG_PC, callback | 1)

        def walk_return(self, cpu, address, size, data):
            state = self.walk_stack[-1]
            state[1] = (
                len(state[0]) if self.cpu.reg_read(UC_ARM_REG_R0) == 2 else state[1] + 1
            )
            self.next_walk()

        def get_property(self, a):
            return self.nodes[a[0]]["props"].get(a[2], 0)

        def set_opacity(self, a):
            self.property_writes.append((a[0], 29, a[1]))
            self.nodes[a[0]]["props"][29] = a[1]
            return 0

        def set_generic_property(self, a):
            self.property_writes.append((a[0], a[1], a[2]))
            self.nodes[a[0]]["props"][a[1]] = a[2]
            return 0

        def hide(self, a):
            self.nodes[a[0]]["hidden"] |= a[1]
            return 0

        def show(self, a):
            self.nodes[a[0]]["hidden"] &= ~a[1]
            return 0

        def invalidate(self, a):
            self.put32(self.display + 604, 1)
            self.cpu.mem_write(self.display + 60, struct.pack("<4i", 0, 0, 335, 479))
            return 0

        def make_timer(self, a):
            if self.fail_timer:
                return 0
            t = self.alloc(32)
            self.cpu.mem_write(
                t, struct.pack("<6I", a[1], 0, a[0], a[2], 0xFFFFFFFF, 0)
            )
            self.timers[t] = a[0]
            return t

        def set_timer(self, a):
            assert a[0] in self.timers
            self.put32(a[0], a[1])
            return 0

        def delete_timer(self, a):
            assert a[0] in self.timers
            del self.timers[a[0]]
            return 0

        def clock(self, a):
            self.cpu.mem_write(
                a[1],
                struct.pack("<qii", self.now // 1000, self.now % 1000 * 1_000_000, 0),
            )
            return 0

        def heap_allocate(self, a):
            p = self.alloc(a[0])
            self.heap_blocks[p] = a[0]
            return p

        def heap_release(self, a):
            assert a[0] in self.heap_blocks, "double-free / foreign allocation"
            for node in self.nodes:
                assert self.u32(node + 0x34) != a[0], "freed a live image source"
            del self.heap_blocks[a[0]]
            return 0

        def set_image_source(self, a):
            assert a[0] in self.nodes
            source = a[1]
            if self.cpu.mem_read(source, 1) == b"/":
                value = self.string(source).encode() + b"\0"
                source = self.alloc(len(value))
                self.cpu.mem_write(source, value)
            self.put32(a[0] + 0x34, source)
            return 0

        def write_feature(self, a):
            path, _ = self.fds[a[0]]
            if path == "/dev/cube":
                frame = bytes(self.cpu.mem_read(a[1], a[2]))
                assert len(frame) == 16 and frame[:4] == b"CBR1"
                self.descriptor = struct.unpack_from("<I", frame, 4)[0]
                return 16
            if self.short_io:
                a = [a[0], a[1], min(a[2], self.short_io), a[3]]
            return super().write(a)

        def read_feature(self, a):
            if self.fail_read:
                return -1
            if self.short_io:
                a = [a[0], a[1], min(a[2], self.short_io), a[3]]
            return super().read(a)

        def public_row(self, a):
            flags = self.u32(self.cpu.reg_read(UC_ARM_REG_SP))
            self.rows.append((self.string(a[1]), self.string(a[2]), a[3], flags))
            return self.alloc()

        def image_info(self, a):
            path = self.string(a[0])
            if path not in self.files:
                return 0
            self.cpu.mem_write(a[1], self.files[path][:12])
            return 1

        def make_image(self, a):
            w, h, format = a[:3]
            pixel_size = 4 if format == 16 else 3 if format == 15 else 2
            stride = (w * pixel_size + 3) & ~3
            size = stride * h
            d = self.alloc(28)
            allocation = self.alloc(size + 64)
            pixels = (allocation + 63) & ~63
            self.cpu.mem_write(
                d,
                struct.pack(
                    "<7I",
                    25 | format << 8,
                    w | h << 16,
                    stride,
                    size,
                    pixels,
                    allocation,
                    0x20103244,
                ),
            )
            self.images[d] = (pixels, size)
            return d

        def free_image(self, a):
            assert a[0] in self.images, "double-free / foreign image"
            self.freed_images.append(a[0])
            del self.images[a[0]]
            return 0

        def snapshot(self, a):
            assert a[0] == self.watchface and a[1] == 15
            pixels, size = self.images[a[2]]
            if self.gradient:
                data = bytes(
                    (y // 2 + x // 3 + c * 40) % 256
                    for y in range(480)
                    for x in range(336)
                    for c in range(3)
                )
                self.cpu.mem_write(pixels, data)
            else:
                self.cpu.mem_write(
                    pixels, (bytes((40, 120, 220)) * ((size + 2) // 3))[:size]
                )
            self.capture_count += 1
            return 1

        def tick(self, count=1, frames=True):
            for _ in range(count):
                self.now += 400
                for t, cb in list(self.timers.items()):
                    if t in self.timers:
                        self.call(cb, t)
                if frames:
                    self.frame(52)
                    self.frame(53)

        def frame(self, code):
            for record in list(self.display_events.get(self.display + 736, [])):
                event = self.alloc(20)
                self.cpu.mem_write(
                    event,
                    struct.pack(
                        "<5I", self.display, self.display, code, self.u32(record + 4), 0
                    ),
                )
                self.call(self.u32(record), event)

        def activate(self):
            return self.call(self.callbacks[0], self.host)

        def choose(self, action):
            return self.call(self.callbacks[4], 0, action)

        def render(self):
            self.rows.clear()
            assert self.call(self.callbacks[3], 0, self.ui) == 0
            assert [r[0] for r in self.rows] == ["背景模糊", "背景全透", "系统背景"]
            assert [r[2] for r in self.rows] == [1, 2, 3]
            assert all(not r[1] and r[3] & 16 for r in self.rows)
            checked = [i for i, r in enumerate(self.rows) if r[3] & 8]
            assert len(checked) == 1
            return checked[0]

        def deactivate(self):
            return self.call(self.callbacks[1])

        def mode(self):
            return self.call(self.symbols["style_engine_mode"])

        def assert_stock(self):
            assert self.nodes[self.launcher_background]["props"][29] == 255
            for root in self.roots:
                assert self.nodes[root]["props"][29] == 255
            assert self.nodes[self.button]["props"][29] == 255
            assert self.nodes[self.widget_card]["props"][41] == 255
            callbacks = [0x0C517D9D, 0x0C5036C5, 0x0C527BBD, 0x0C50ABB5]
            for owner, callback in zip(self.owners, callbacks):
                assert [self.u32(d) for d in self.node_events[owner]] == [callback]
            assert not any(self.display_events.values())
            assert not self.images

    return PackageMachine


def check(cube, firmware_path, module, notification_resource=None):
    ap = firmware(firmware_path)
    Machine = machine_type(driver(cube))
    binary = module.read_bytes()
    results = []

    def passed(name):
        print("ARM", name, "passed", flush=True)
        results.append({"test": name, "status": "passed"})

    m = Machine(ap, binary)
    assert m.activate() == 0 and len(m.timers) == 1
    assert m.render() == 2 and m.mode() == 2
    m.tick()
    m.assert_stock()
    assert m.choose(0) < 0 and m.choose(4) < 0
    assert m.call(m.callbacks[4], 1, 1) < 0
    passed(
        "default system background; exactly three exclusive radios; reject unknown actions/pages"
    )

    assert m.choose(1) == 0 and m.render() == 0
    assert m.mode() == 2  # Radio dispatch only enqueues; no native hooks yet.
    m.tick(3)
    assert m.mode() == 0 and m.capture_count > 0
    for owner in m.owners:
        assert len(m.node_events[owner]) == 2
        assert m.u32(m.node_events[owner][0]) not in [
            0x0C517D9D,
            0x0C5036C5,
            0x0C527BBD,
            0x0C50ABB5,
        ]
    assert m.nodes[m.button]["props"][29] < 255
    assert m.u32(m.symbols["p67_blur_source"]) in m.images
    passed(
        "real ARM blur capture/filter/publication; four native page bindings and control-center button glass"
    )

    assert m.choose(2) == 0 and m.render() == 1
    m.tick(6)
    assert m.mode() == 1
    assert all(m.nodes[root]["props"][29] == 0 for root in m.roots)
    assert m.nodes[m.launcher_background]["props"][29] == 0
    assert m.nodes[m.button]["props"][29] == 255
    assert m.nodes[m.button_child]["props"][29] == 211
    assert m.nodes[m.widget_card]["props"][41] == 0
    assert not m.images and not any(m.display_events.values())
    passed(
        "clear reaches opaque launcher outer root; control-center button and foreground children retain native styles"
    )

    late = m.make_node(m.control)
    m.tick(2)
    assert m.nodes[late]["props"][29] == 0
    old_record = next(
        d for d in m.node_events[late] if m.u32(d) == m.symbols["clear_event"]
    )
    stale = m.alloc(20)
    m.cpu.mem_write(stale, struct.pack("<5I", late, late, 36, m.u32(old_record + 4), 0))
    m.call(m.symbols["clear_event"], stale)
    del m.nodes[late]
    m.node_events[late] = []
    # Reuse the same address with a different original style. A stale DELETE
    # must not invalidate the replacement generation's restoration ledger.
    m.nodes[late] = {
        "parent": m.control,
        "hidden": 0,
        "props": {29: 123, 40: 0, 41: 255, 68: 211},
    }
    m.tick(2)
    assert m.nodes[late]["props"][29] == 0
    m.call(m.symbols["clear_event"], stale)
    external = m.make_node(m.control)
    m.tick(2)
    # External changes win on restore, and foreground image properties stay untouched.
    m.nodes[external]["props"][29] = 77
    assert m.choose(3) == 0
    m.tick(4)
    assert m.render() == 2 and m.mode() == 2
    m.assert_stock()
    assert m.nodes[external]["props"][29] == 77
    assert m.nodes[late]["props"][29] == 123 and m.nodes[late]["props"][68] == 211
    assert all(prop in [29, 41] for _, prop, _ in m.property_writes)
    passed(
        "late-created controls and stale DELETE/address reuse; restore owned backgrounds and preserve foreground/external edits"
    )

    assert m.deactivate() == 0 and not m.timers
    assert m.deactivate() == 0
    assert m.activate() == 0 and len(m.timers) == 1
    assert m.render() == 2
    passed(
        "disable/re-enable is idempotent; no duplicate timers or retained native hooks"
    )

    m.short_io = 2
    assert m.choose(2) == 0
    m.tick(4)
    assert m.mode() == 1
    assert m.deactivate() == 0
    assert m.activate() == 0 and m.render() == 1
    m.tick(2)
    assert m.mode() == 1
    passed("CRC-protected settings survive re-enable with short VFS reads/writes")

    good = {p: b for p, b in m.files.items() if p.startswith(SETTINGS)}
    assert m.choose(3) == 0
    m.fail_sync = True
    m.tick(2)
    assert {p: b for p, b in m.files.items() if p.startswith(SETTINGS)} == good
    m.fail_sync = False
    m.tick(12)
    assert m.deactivate() == 0
    assert m.activate() == 0 and m.render() == 2
    passed(
        "failed fsync preserves previous complete setting; bounded persistence retry succeeds"
    )

    # Busy renderer and sleep defer all new ownership changes.
    assert m.choose(1) == 0
    m.cpu.mem_write(m.display + 58, b"\x02")
    m.tick(2, frames=False)
    assert m.mode() == 2
    m.cpu.mem_write(m.display + 58, b"\0")
    m.cpu.mem_write(0x2013FBD2, b"\0")
    m.tick(2, frames=False)
    assert m.mode() == 2
    m.cpu.mem_write(0x2013FBD2, b"\x02")
    m.tick(3)
    assert m.mode() == 0
    # A live blurred texture cannot be freed inside the disable call.
    assert m.deactivate() < 0 and m.timers
    m.tick(4)
    assert m.deactivate() == 0 and not m.timers
    m.assert_stock()
    passed(
        "renderer busy/sleep gates; deferred render-START cleanup before successful disable"
    )

    assert m.activate() == 0
    assert m.choose(2) == 0
    m.tick(3)
    assert m.mode() == 1
    m.put32(m.display + 696, 0)
    assert m.choose(3) == 0
    m.tick(2)
    assert m.mode() == 2 and m.deactivate() < 0
    m.put32(m.display + 696, m.watchface)
    m.tick(2)
    assert m.deactivate() == 0 and not m.timers
    m.assert_stock()
    passed(
        "temporarily missing active screen preserves pending redraw and completes cleanup after recovery"
    )

    m.files[SETTINGS + "style-0.bin"] = record(1, 10)
    m.files[SETTINGS + "style-1.bin"] = record(0, 11)[:-1] + b"\xff"
    assert m.activate() == 0 and m.render() == 1
    assert m.choose(3) == 0
    m.tick(2)
    assert m.deactivate() == 0
    m.files[SETTINGS + "style-0.bin"] = b"truncated"
    m.files[SETTINGS + "style-1.bin"] = record(42, 11)
    assert m.activate() == 0 and m.render() == 2
    assert m.deactivate() == 0
    passed(
        "corrupt newest setting falls back to valid older slot; invalid/truncated modes fall back to system"
    )

    sample = json.loads((ROOT / "tools/firmware-samples.json").read_text())["samples"][
        0
    ]
    address = sample["address"]
    old = bytes(m.cpu.mem_read(address, 1))
    m.cpu.mem_write(address, bytes([old[0] ^ 1]))
    calls = len(m.api_calls)
    assert m.activate() < 0 and not m.timers
    assert len(m.api_calls) == calls
    m.cpu.mem_write(address, old)
    m.fail_timer = True
    assert m.activate() < 0 and not m.timers
    m.fail_timer = False
    assert m.activate() == 0 and m.deactivate() == 0
    passed(
        "firmware mismatch rejects before native calls; timer allocation failure leaves activation clean"
    )
    regressions(Machine, ap, binary, passed)
    if notification_resource:
        actual_resource(Machine, ap, binary, notification_resource.read_bytes(), passed)
    return results


def actual_resource(Machine, ap, binary, raw, passed):
    assert (
        len(raw) == 10252
        and hashlib.sha256(raw).hexdigest()
        == "5c7a938ab677293e148412b27355c2efe6465553927933d9cde23801cafa0949"
    )
    m = Machine(ap, binary)
    path = "/resource/app/notifications/no_message.bin"
    m.files[path] = raw
    image = m.make_node(m.roots[2], 0x2CCE61EC, opacity=0)
    text = m.alloc(len(path) + 1)
    m.cpu.mem_write(text, path.encode() + b"\0")
    m.put32(image + 0x34, text)
    assert m.activate() == 0 and m.choose(1) == 0
    m.tick(6)
    source = m.u32(image + 0x34)
    assert source == m.u32(m.symbols["notice_source"]) and source != text
    result = bytes(m.cpu.mem_read(m.u32(source + 16), 10240))
    expected = bytearray(raw[12:])
    removed = 0
    for i in range(256):
        if not any(expected[i * 4 : i * 4 + 3]):
            removed += expected[i * 4 + 3] != 0
            expected[i * 4 + 3] = 0
    assert removed == 1 and result == expected
    assert m.choose(3) == 0
    m.tick(8)
    assert m.string(m.u32(image + 0x34)) == path and not m.heap_blocks
    assert m.deactivate() == 0
    passed(
        "actual hash-pinned .043 ROMFS no_message resource: only opaque pure-black palette alpha changes; exact restoration and buffer retirement"
    )


def regressions(Machine, ap, binary, passed):
    m = Machine(ap, binary)
    palette = bytearray(
        (value for i in range(256) for value in (i, i ^ 85, i ^ 170, 255))
    )
    palette[:4] = bytes((0, 0, 0, 255))
    palette[4:8] = bytes((0, 0, 0, 17))
    palette[8:12] = bytes((1, 1, 1, 255))
    indices = bytes(range(256)) * 36
    raw = bytes((25, 10, 0, 0, 96, 0, 96, 0, 96, 0, 0, 0)) + palette + indices
    path = "/resource/app/notifications/no_message.bin"
    m.files[path] = raw
    image = m.make_node(m.roots[2], 0x2CCE61EC, opacity=0)
    path_pointer = m.alloc(len(path) + 1)
    m.cpu.mem_write(path_pointer, path.encode() + b"\0")
    m.put32(image + 0x34, path_pointer)
    m.nodes[image]["props"][68] = 211
    assert m.activate() == 0
    m.short_io = 2
    for mode in [1, 2]:
        assert m.choose(mode) == 0
        m.tick(8)
        source = m.u32(image + 0x34)
        assert source == m.u32(m.symbols["notice_source"]) and source != path_pointer
        assert m.u32(source) == 0xA19 and m.u32(source + 12) == 10240
        pixels = m.u32(source + 16)
        adjusted = bytes(m.cpu.mem_read(pixels, 10240))
        expected = bytearray(palette)
        expected[3] = expected[7] = 0
        assert adjusted == expected + indices
        assert m.nodes[image]["props"][68] == 211
        assert m.choose(3) == 0
        m.tick(8)
        assert m.string(m.u32(image + 0x34)) == path
        assert not m.heap_blocks and not m.u32(m.symbols["notice_source"])
        assert not m.node_events.get(image)
    passed(
        "empty-notification black palette becomes transparent in blur and clear; artwork/indices/foreground opacity preserved; short reads and stock restore"
    )

    # Native creation can temporarily fail or return a corrupt resource.
    m.files[path] = raw[:7] + b"\xff" + raw[8:]
    assert m.choose(2) == 0
    m.tick(12)
    assert m.string(m.u32(image + 0x34)) == path and not m.heap_blocks
    m.files[path] = raw
    m.tick(15)
    assert m.u32(image + 0x34) == m.u32(m.symbols["notice_source"])
    passed(
        "invalid notification resource leaves stock icon intact; resource recovery retries successfully"
    )

    old_record = next(
        d for d in m.node_events[image] if m.u32(d) == m.symbols["notice_event"]
    )
    event = m.alloc(20)
    m.cpu.mem_write(
        event, struct.pack("<5I", image, image, 36, m.u32(old_record + 4), 0)
    )
    m.call(m.symbols["notice_event"], event)
    m.node_events[image] = []
    m.put32(image + 0x34, path_pointer)
    m.tick(4)
    new_record = next(
        d for d in m.node_events[image] if m.u32(d) == m.symbols["notice_event"]
    )
    assert m.u32(new_record + 4) != m.u32(old_record + 4)
    m.call(m.symbols["notice_event"], event)
    assert m.choose(3) == 0
    m.tick(8)
    assert m.string(m.u32(image + 0x34)) == path and not m.heap_blocks
    assert m.deactivate() == 0
    passed(
        "notification DELETE/address reuse and stale events retain correct source ownership and complete cleanup"
    )

    m = Machine(ap, binary)
    m.gradient = True
    assert m.activate() == 0 and m.choose(1) == 0
    m.tick(3)
    b = m.symbols["cc_buttons"]
    assert m.u32(b) == m.button
    initial_images = set(m.images)
    initial_captures = m.capture_count
    for i in range(1, 121):
        m.now += 16
        top = 20 + i
        m.cpu.mem_write(m.button + 28, struct.pack("<4i", 0, top, 155, top + 127))
        front, back = m.u32(b + 12), m.u32(b + 64)
        front_pixels, front_size = m.images[front]
        old_pixels = bytes(m.cpu.mem_read(front_pixels, front_size))
        m.frame(52)
        assert m.u32(b + 12) == back and m.u32(b + 64) == front
        assert bytes(m.cpu.mem_read(front_pixels, front_size)) == old_pixels
        assert m.u32(b + 60) == top
        active_pixels = m.u32(back + 16)
        stride = m.u32(back + 8) & 0xFFFF
        actual = bytes(m.cpu.mem_read(active_pixels + 32 * stride + 39 * 4, 4))
        x, y = 78, top + 64
        atlas = m.symbols["cc_atlas"]
        colors = [m.u32(atlas + ((y // 2 + dy) * 168 + x // 2) * 4) for dy in range(2)]
        expected = (
            bytes(
                (
                    ((colors[0] >> (c * 8)) & 255) * (2 - y % 2)
                    + ((colors[1] >> (c * 8)) & 255) * (y % 2)
                    + 1
                )
                // 2
                for c in range(3)
            )
            + b"\xff"
        )
        assert actual == expected
        assert set(m.images) == initial_images
    assert m.capture_count == initial_captures
    assert m.deactivate() < 0
    m.tick(6)
    assert m.deactivate() == 0
    m.assert_stock()
    passed(
        "real ARM 120-frame one-pixel scrolling follows current coordinates during gestures; correct fractional samples and immutable front/back buffers; no capture/allocation bursts"
    )
