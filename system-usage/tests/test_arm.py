"""Run the real module.ko under Unicorn with mocked native firmware calls.

This checks ARM instructions/relocations, row parentage, caching and lifecycle;
it is not a firmware UI emulator or device validation.
"""

import os
from pathlib import Path
import struct
import sys
import unittest

from unicorn import Uc, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

from elf_loader import ElfLoader, signed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build import load_ap  # noqa: E402

REGISTERS = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
STOP = 0x20000100
REDRAW = 0x20001000
ROW = 0x20001004


class Machine(ElfLoader):
    def __init__(self, ap, module):
        self.cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.cpu.mem_map(0x20000000, 0x02000000)
        self.cpu.mem_map(0x0C0C0000, 0x01000000)
        self.cpu.mem_write(0x0C0C0000, ap)
        self.heap = 0x20010000
        self.objects = {}
        self.cached = {}
        self.timers = {}
        self.next_timer = 1
        self.fail_timer = False
        self.fail_kind = None
        self.redraws = 0
        self.text_writes = 0
        self.bar_writes = 0
        self.opens = []
        self.fds = {}
        self.closed = []
        self.registration = 0
        self.row_calls = []
        self.flow_dirty = {}
        self.management_start = {}
        self.primary_line_height = 32
        self.subtitle_line_height = 32
        self.subtitle_char_width = 14
        self.files = {
            "/proc/cpuload": b" 37.2%\n",
            "/proc/meminfo": b"100 80 20 Kmem\n8388608 5242880 3145728 Umem\n",
            "/proc/fs/usage": b"/mtd2 16M 1M 15M\n/data 1024M 256M 768M\n",
        }
        self.api = {
            0x0C1D0A28: self.open,
            0x0C1D129C: self.read,
            0x0C1B9E48: self.close,
            0x0C1D2640: self.write,
            0x0C587ED0: self.timer_create,
            0x0C588128: self.timer_delete,
            0x0C588F30: lambda a: self.object(a[0], "label"),
            0x0C589490: self.text,
            0x0C4BF898: lambda a: self.update(a[0], style=a[1]),
            0x0CAC0BB0: self.property,
            0x0C588628: lambda a: self.update(
                a[0], width=signed(a[1]), height=signed(a[2])
            ),
            0x0C589188: lambda a: self.update(
                a[0], align=a[1], x=signed(a[2]), y=signed(a[3])
            ),
            0x0C5891B0: lambda a: self.update(
                a[0], flags=self.objects[a[0]]["flags"] & ~a[1]
            ),
            0x0C588BF8: lambda a: self.update(a[0], long_mode=a[1]),
            0x0C588090: lambda a: 0,
            0x0C588768: self.coords,
            0x0C5880D0: lambda a: self.object(a[0], "bar"),
            0x0C5883D8: lambda a: self.update(a[0], low=a[1], high=a[2]),
            0x0C5890A8: self.bar,
            0x0C588CB8: self.color,
            0x0C588500: lambda a: self.update(a[0], **{f"radius-{a[2]}": a[1]}),
            0x0C5883F0: self.add_event,
            0x0C588210: lambda a: self.u32(a[0] + 8),
            0x0C588310: lambda a: self.u32(a[0] + 12),
            REDRAW: self.redraw,
            ROW: self.row,
        }
        self.cpu.hook_add(UC_HOOK_CODE, self.hook)
        self.symbols = self.load(module, 0x21000000)
        self.descriptor = self.symbols["cube_plugin"]
        self.callbacks = struct.unpack(
            "<5I", self.cpu.mem_read(self.descriptor + 20, 20)
        )
        self.host = self.alloc(struct.pack("<5I", 20, 1, 7, 0, REDRAW | 1))

    def alloc(self, data=None):
        pointer = self.heap
        self.heap += 256 if data is None else max(256, (len(data) + 255) & ~255)
        if data:
            self.cpu.mem_write(pointer, data)
        return pointer

    def string(self, pointer):
        result = bytearray()
        for offset in range(1024):
            byte = self.cpu.mem_read(pointer + offset, 1)[0]
            if not byte:
                return result.decode()
            result.append(byte)
        raise AssertionError("unterminated string")

    def hook(self, cpu, address, size, data):
        if address == STOP:
            self.stopped = True
            cpu.emu_stop()
        elif address in self.api:
            args = [cpu.reg_read(register) for register in REGISTERS]
            result = self.api[address](args)
            cpu.reg_write(UC_ARM_REG_R0, int(result or 0) & 0xFFFFFFFF)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        elif 0x0C0C0000 <= address < 0x0D0C0000:
            raise AssertionError(f"Unexpected firmware call: {address:08x}")

    def call(self, address, *args):
        for register, value in zip(REGISTERS, args):
            self.cpu.reg_write(register, value)
        stack = 0x21FF0000
        self.cpu.reg_write(UC_ARM_REG_SP, stack)
        self.cpu.mem_write(stack - 8192, b"\xa5" * 256)
        self.cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        self.stopped = False
        self.cpu.emu_start(address | 1, 0, count=4_000_000)
        assert self.stopped, "ARM instruction budget exhausted"
        assert bytes(self.cpu.mem_read(stack - 8192, 256)) == b"\xa5" * 256
        return signed(self.cpu.reg_read(UC_ARM_REG_R0))

    def object(self, parent, kind):
        if self.fail_kind == kind:
            self.fail_kind = None
            return 0
        pointer = self.alloc()
        self.objects[pointer] = {"parent": parent, "kind": kind, "flags": 0x12}
        return pointer

    def update(self, pointer, **values):
        assert pointer in self.objects, "use after native object destruction"
        self.objects[pointer].update(values)
        return 0

    def property(self, a):
        self.update(a[0], **{f"property-{a[1]}-{a[3]}": a[2]})

    def dimensions(self, pointer):
        obj = self.objects[pointer]
        width = obj.get("width", 328)
        height = obj.get("height", 112)
        if obj["kind"] == "label" and height == 0x200007D1:
            subtitle = obj.get("style") == 0x2010CEF8
            line_height = (
                self.subtitle_line_height if subtitle else self.primary_line_height
            )
            char_width = self.subtitle_char_width if subtitle else 16
            columns = max(1, width // char_width)
            lines = sum(
                max(1, (len(line) + columns - 1) // columns)
                for line in obj.get("text", "").split("\n")
            )
            height = lines * line_height
        return width, height

    def absolute(self, pointer):
        obj = self.objects[pointer]
        x, y = obj.get("x", 0), obj.get("y", 0)
        if obj["parent"] in self.objects:
            px, py = self.absolute(obj["parent"])
            x += px
            y += py
        return x, y

    def coords(self, a):
        x, y = self.absolute(a[0])
        width, height = self.dimensions(a[0])
        self.cpu.mem_write(
            a[1], struct.pack("<4i", x, y, x + width - 1, y + height - 1)
        )
        return 0

    def text(self, a):
        self.text_writes += 1
        self.update(a[0], text=self.string(a[1]))

    def bar(self, a):
        self.bar_writes += 1
        assert a[2] == 0, "continuous refresh must not queue animations"
        self.update(a[0], value=a[1])

    def color(self, a):
        self.update(a[0], **{f"color-{a[2]}": a[1]})

    def add_event(self, a):
        assert a[2] == 0x24
        self.update(a[0], callback=a[1], tag=a[3], event_code=a[2])
        return self.alloc()

    def open(self, a):
        name = self.string(a[0])
        assert a[1] == (2 if name == "/dev/cube" else 1)
        if name != "/dev/cube":
            self.opens.append(name)
        if name != "/dev/cube" and name not in self.files:
            return -1
        fd = 0
        while fd in self.fds:
            fd += 1
        self.fds[fd] = [name, 0]
        return fd

    def read(self, a):
        name, offset = self.fds[a[0]]
        result = self.files[name][offset : offset + min(a[2], 7)]
        self.cpu.mem_write(a[1], result)
        self.fds[a[0]][1] += len(result)
        return len(result)

    def close(self, a):
        self.closed.append(a[0])
        self.fds.pop(a[0])
        return 0

    def write(self, a):
        assert self.fds[a[0]][0] == "/dev/cube"
        magic, descriptor, _, _ = struct.unpack("<4I", self.cpu.mem_read(a[1], a[2]))
        assert magic == 0x31524243 and descriptor == self.descriptor
        self.registration += 1
        return a[2]

    def timer_create(self, a):
        assert a[1] == 1000
        if self.fail_timer:
            return 0
        pointer = self.next_timer
        self.next_timer += 1
        self.timers[pointer] = a[0]
        return pointer

    def timer_delete(self, a):
        self.timers.pop(a[0])

    def redraw(self, a):
        assert a[0] == 7
        self.redraws += 1

    def row(self, a):
        flags = self.u32(self.cpu.reg_read(UC_ARM_REG_SP))
        marker = self.string(a[1])
        assert flags == 1 and a[2] == 0 and marker in (" ", "  ")
        self.row_calls.append((a[0], a[3]))
        key = (a[0], a[3])
        if a[3] == 0:
            self.flow_dirty[a[0]] = False
        if key not in self.cached:
            self.cached[key] = self.object(a[0], "row")
            self.flow_dirty[a[0]] = True
        row = self.objects[self.cached[key]]
        if row.get("marker") != marker:
            # Cube marks its following rows dirty on a changed native title.
            # Model the native updater resetting the row's default height too.
            row["height"] = 112
            self.flow_dirty[a[0]] = True
        row["marker"] = marker
        if self.flow_dirty[a[0]]:
            previous = self.objects[self.cached[a[0], a[3] - 1]] if a[3] else None
            row["y"] = previous["y"] + previous["height"] + 8 if previous else 8
            row["x"] = 4
        return self.cached[key]

    def render(self, parent):
        ui = self.alloc(struct.pack("<5I", 20, 1, 7, parent, ROW | 1))
        result = self.call(self.callbacks[3], 0, ui)
        if not result and self.flow_dirty.get(parent):
            last = self.objects[self.cached[parent, 2]]
            self.management_start[parent] = last["y"] + last["height"] + 8
        return result

    def tick(self):
        for pointer, callback in list(self.timers.items()):
            self.call(callback, pointer)

    def delete(self, pointer):
        obj = dict(self.objects[pointer])
        if "callback" in obj:
            event = self.alloc(struct.pack("<4I", pointer, pointer, 0x24, obj["tag"]))
            self.call(obj["callback"], event)
        for child in [p for p, o in self.objects.items() if o["parent"] == pointer]:
            self.delete(child)
        self.objects.pop(pointer)
        for key in [key for key, value in self.cached.items() if value == pointer]:
            del self.cached[key]
        return obj


class ArmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        firmware = Path(
            os.environ.get("SYSTEM_USAGE_AP", ROOT.parent / "firmware/vela_ap.bin")
        )
        module = Path(os.environ.get("SYSTEM_USAGE_MODULE", ROOT / "dist/module.ko"))
        if not firmware.is_file() or not module.is_file():
            raise unittest.SkipTest(
                "build the module and provide SYSTEM_USAGE_AP first"
            )
        cls.ap = load_ap(firmware)
        cls.module = module.read_bytes()

    def setUp(self):
        self.m = Machine(self.ap, self.module)

    def activate(self):
        self.assertEqual(self.m.call(self.m.callbacks[0], self.m.host), 0)

    def test_actual_elf_registration_and_descriptor(self):
        self.assertEqual(
            struct.unpack("<3I", self.m.cpu.mem_read(self.m.descriptor, 12)),
            (40, 0x31414243, 1),
        )
        self.assertEqual(
            self.m.string(self.m.u32(self.m.descriptor + 12)), "system-usage"
        )
        self.assertEqual(self.m.u32(self.m.descriptor + 16), 1)
        for _ in range(3):
            self.assertEqual(self.m.call(self.m.symbols["module_main"]), 0)
        self.assertEqual(self.m.registration, 1)

    def test_exactly_three_native_rows_with_in_row_gray_white_bars(self):
        self.activate()
        parent = self.m.object(0, "content")
        self.assertEqual(self.m.render(parent), 0)
        self.assertEqual(self.m.row_calls, [(parent, 0), (parent, 1), (parent, 2)])
        rows = [self.m.cached[parent, i] for i in range(3)]
        for index, row in enumerate(rows):
            self.assertEqual(self.m.objects[row]["width"], 328)
            children = [o for o in self.m.objects.values() if o["parent"] == row]
            self.assertEqual(
                [
                    o["text"]
                    for o in children
                    if o["kind"] == "label" and o["text"].strip()
                ],
                [
                    ["CPU占用", "37.2%"],
                    ["内存占用", "5.0MB/8.0MB\n62.5%"],
                    ["储存占用", "256.0MB/1.0GB\n25.0%"],
                ][index],
            )
            bar = next(o for o in children if o["kind"] == "bar")
            self.assertEqual(
                (bar["color-0"], bar["color-131072"]), (0x676767, 0xFFFFFF)
            )
            self.assertEqual((bar["width"], bar["height"], bar["x"]), (296, 12, 16))
            self.assertLessEqual(bar["x"] + bar["width"], 328)
            self.assertLessEqual(
                bar["y"] + bar["height"] + 16, self.m.objects[row]["height"]
            )
            self.assertEqual(
                (bar["low"], bar["high"], bar["value"]),
                (0, 1000, [372, 625, 250][index]),
            )
        self.assertEqual(len(self.m.opens), 3)
        self.assertFalse(self.m.fds)

    def test_cached_redraws_do_not_duplicate_objects_or_unchanged_writes(self):
        self.activate()
        parent = self.m.object(0, "content")
        self.assertEqual(self.m.render(parent), 0)
        counts = len(self.m.objects), self.m.text_writes, self.m.bar_writes
        for _ in range(30):
            self.assertEqual(self.m.render(parent), 0)
        self.assertEqual(
            (len(self.m.objects), self.m.text_writes, self.m.bar_writes), counts
        )
        self.assertEqual(len(self.m.opens), 3)
        self.m.tick()
        self.assertEqual(len(self.m.opens), 3, "background timer performed I/O")
        self.assertEqual(self.m.render(parent), 0)
        self.assertEqual(len(self.m.opens), 6)
        self.assertEqual(
            (len(self.m.objects), self.m.text_writes, self.m.bar_writes), counts
        )
        self.m.files["/proc/cpuload"] = b"81.9%"
        self.m.tick()
        self.assertEqual(self.m.render(parent), 0)
        self.assertEqual(self.m.text_writes, counts[1] + 1)
        self.assertEqual(self.m.bar_writes, counts[2] + 1)

    def test_enable_disable_cycles_and_late_timer_do_not_leak(self):
        for _ in range(30):
            self.activate()
            self.activate()
            self.assertEqual(len(self.m.timers), 1)
            callback = next(iter(self.m.timers.values()))
            self.assertEqual(self.m.call(self.m.callbacks[1]), 0)
            self.assertEqual(self.m.call(self.m.callbacks[1]), 0)
            self.assertFalse(self.m.timers)
            count = self.m.redraws
            self.m.call(callback, 1)
            self.assertEqual(self.m.redraws, count)

    def test_destroy_recreate_and_stale_delete_keep_new_instance(self):
        self.activate()
        parent = self.m.object(0, "content")
        self.assertEqual(self.m.render(parent), 0)
        old_row = self.m.cached[parent, 0]
        old = self.m.delete(old_row)
        self.assertEqual(self.m.render(parent), 0)
        count = len(self.m.objects)
        late = self.m.alloc(struct.pack("<4I", old_row, old_row, 0x24, old["tag"]))
        self.m.call(old["callback"], late)
        self.assertEqual(self.m.render(parent), 0)
        self.assertEqual(len(self.m.objects), count)
        for _ in range(25):
            self.m.delete(parent)
            parent = self.m.object(0, "content")
            self.assertEqual(self.m.render(parent), 0)
            self.assertEqual(len(self.m.objects), 16)

    def test_all_24_cached_instances_and_capacity_recovery(self):
        self.activate()
        parents = []
        for _ in range(24):
            parent = self.m.object(0, "content")
            parents.append(parent)
            self.assertEqual(self.m.render(parent), 0)
        self.assertEqual(sum(o["kind"] == "bar" for o in self.m.objects.values()), 72)
        extra = self.m.object(0, "content")
        self.assertEqual(self.m.render(extra), -1)
        self.m.delete(parents[0])
        self.assertEqual(self.m.render(extra), 0)
        self.assertEqual(sum(o["kind"] == "bar" for o in self.m.objects.values()), 72)

    def test_read_failure_clears_value_and_recovers(self):
        self.activate()
        parent = self.m.object(0, "content")
        self.assertEqual(self.m.render(parent), 0)
        del self.m.files["/proc/cpuload"]
        self.m.tick()
        self.assertEqual(self.m.render(parent), 0)
        row = self.m.cached[parent, 0]
        children = [o for o in self.m.objects.values() if o["parent"] == row]
        self.assertIn("暂不可用", [o.get("text") for o in children])
        self.assertEqual(next(o["value"] for o in children if o["kind"] == "bar"), 0)
        self.m.files["/proc/cpuload"] = b"0.0%"
        self.m.tick()
        self.assertEqual(self.m.render(parent), 0)
        self.assertIn(
            "0.0%",
            [o.get("text") for o in self.m.objects.values() if o["parent"] == row],
        )

    def test_wrong_firmware_and_timer_allocation_fail_before_activation(self):
        address = 0x0C5880D0
        original = bytes(self.m.cpu.mem_read(address, 1))
        self.m.cpu.mem_write(address, bytes([original[0] ^ 1]))
        self.assertEqual(self.m.call(self.m.callbacks[0], self.m.host), -1)
        self.assertFalse(self.m.timers)
        self.m.cpu.mem_write(address, original)
        self.m.fail_timer = True
        self.assertEqual(self.m.call(self.m.callbacks[0], self.m.host), -1)
        self.assertFalse(self.m.timers)
        self.m.fail_timer = False
        self.activate()

    def test_partial_widget_allocation_can_retry_without_duplicate_children(self):
        self.activate()
        parent = self.m.object(0, "content")
        self.m.fail_kind = "label"
        self.assertEqual(self.m.render(parent), -1)
        self.assertEqual(self.m.render(parent), 0)
        self.assertEqual(len(self.m.objects), 16)

    def assert_blank_line_and_row_flow(self, parent):
        previous = None
        for index in range(3):
            row_id = self.m.cached[parent, index]
            row = self.m.objects[row_id]
            children = [
                (pointer, obj)
                for pointer, obj in self.m.objects.items()
                if obj["parent"] == row_id
            ]
            value_id, value = next(
                (p, o)
                for p, o in children
                if o["kind"] == "label"
                and o.get("style") == 0x2010CEF8
                and o["text"] != " "
            )
            blank_id, blank = next(
                (p, o) for p, o in children if o["kind"] == "label" and o["text"] == " "
            )
            bar = next(o for _, o in children if o["kind"] == "bar")
            value_bottom = value["y"] + self.m.dimensions(value_id)[1]
            blank_height = self.m.dimensions(blank_id)[1]
            self.assertEqual(blank["y"], value_bottom)
            self.assertGreaterEqual(bar["y"] - value_bottom, blank_height)
            self.assertGreaterEqual(row["height"] - bar["y"] - bar["height"], 16)
            if previous:
                self.assertGreaterEqual(
                    row["y"], previous["y"] + previous["height"] + 8
                )
            previous = row
        self.assertGreaterEqual(
            self.m.management_start[parent], previous["y"] + previous["height"] + 8
        )

    def test_capacity_and_percentage_use_two_lines_with_blank_line_before_bar(self):
        self.activate()
        # Even a wide font layout that could fit the whole string on one line
        # must keep the explicit capacity/percentage line break.
        self.m.subtitle_char_width = 8
        parent = self.m.object(0, "content")
        self.assertEqual(self.m.render(parent), 0)
        self.assert_blank_line_and_row_flow(parent)
        row = self.m.cached[parent, 1]
        value = next(
            p
            for p, o in self.m.objects.items()
            if o["parent"] == row and o.get("style") == 0x2010CEF8 and o["text"] != " "
        )
        self.assertEqual(
            self.m.objects[value]["text"].splitlines(), ["5.0MB/8.0MB", "62.5%"]
        )
        self.assertEqual(self.m.dimensions(value)[1], 2 * self.m.subtitle_line_height)

    def test_wrapped_value_shrinks_and_moves_following_rows_and_management(self):
        self.activate()
        self.m.subtitle_char_width = 28
        parent = self.m.object(0, "content")
        self.assertEqual(self.m.render(parent), 0)
        memory = self.m.objects[self.m.cached[parent, 1]]
        height_before = memory["height"]
        storage_y_before = self.m.objects[self.m.cached[parent, 2]]["y"]
        management_before = self.m.management_start[parent]
        self.m.files["/proc/meminfo"] = b"1 0 1 Umem"
        self.m.tick()
        self.assertEqual(self.m.render(parent), 0)
        self.assertLess(memory["height"], height_before)
        self.assertLess(self.m.objects[self.m.cached[parent, 2]]["y"], storage_y_before)
        self.assertLess(self.m.management_start[parent], management_before)
        self.assert_blank_line_and_row_flow(parent)
        self.m.files["/proc/meminfo"] = b"8388608 5242880 3145728 Umem"
        self.m.tick()
        self.assertEqual(self.m.render(parent), 0)
        self.assertEqual(memory["height"], height_before)
        self.assert_blank_line_and_row_flow(parent)

    def test_font_height_change_reflows_without_rewriting_unchanged_values(self):
        self.activate()
        parent = self.m.object(0, "content")
        self.assertEqual(self.m.render(parent), 0)
        writes = self.m.text_writes, self.m.bar_writes
        footer_before = self.m.management_start[parent]
        self.m.primary_line_height = 48
        self.m.subtitle_line_height = 48
        self.m.subtitle_char_width = 24
        self.assertEqual(self.m.render(parent), 0)
        self.assertEqual((self.m.text_writes, self.m.bar_writes), writes)
        self.assertGreater(self.m.management_start[parent], footer_before)
        self.assert_blank_line_and_row_flow(parent)


if __name__ == "__main__":
    unittest.main()
