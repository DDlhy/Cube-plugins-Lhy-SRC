"""Exercise the production C parser/formatter, not a Python reimplementation."""

import ctypes as c
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Metric(c.Structure):
    _fields_ = [
        ("used", c.c_uint64),
        ("total", c.c_uint64),
        ("tenths", c.c_uint32),
        ("available", c.c_int),
    ]


Open = c.CFUNCTYPE(c.c_int, c.c_char_p)
Read = c.CFUNCTYPE(c.c_int, c.c_int, c.c_void_p, c.c_uint32)
Close = c.CFUNCTYPE(c.c_int, c.c_int)


class IO(c.Structure):
    _fields_ = [("open", Open), ("read", Read), ("close", Close)]


class MetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        shared = Path(cls.temporary.name) / "metrics.so"
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-shared",
                "-fPIC",
                "-O2",
                str(ROOT / "src/metrics.c"),
                "-o",
                str(shared),
            ],
            check=True,
        )
        cls.lib = c.CDLL(str(shared))
        for name in ("cpu", "memory", "storage"):
            function = getattr(cls.lib, "usage_" + name)
            function.argtypes = [c.c_char_p, c.c_size_t, c.POINTER(Metric)]
            function.restype = c.c_int
        cls.lib.usage_format.argtypes = [
            c.POINTER(Metric),
            c.c_int,
            c.c_void_p,
            c.c_size_t,
        ]
        cls.lib.usage_collect.argtypes = [c.POINTER(Metric), c.POINTER(IO)]

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def parse(self, kind, text):
        data = text.encode() if isinstance(text, str) else text
        out = Metric()
        valid = getattr(self.lib, "usage_" + kind)(data, len(data), c.byref(out))
        return bool(valid), out

    def format(self, metric, kind):
        buffer = c.create_string_buffer(80)
        self.lib.usage_format(c.byref(metric), kind, buffer, len(buffer))
        return buffer.value.decode()

    def test_cpu_values_and_decimal_precision(self):
        for value, expected in [
            (" 37.2%", 372),
            ("0.0%\r\n", 0),
            ("100%", 1000),
            ("100.000%", 1000),
            (" 9.99% ", 99),
            ("1%", 10),
        ]:
            with self.subTest(value=value):
                valid, metric = self.parse("cpu", value)
                self.assertTrue(valid)
                self.assertEqual(metric.tenths, expected)
                self.assertEqual(
                    self.format(metric, 0), f"{expected // 10}.{expected % 10}%"
                )

    def test_cpu_rejects_missing_malformed_and_out_of_range(self):
        for value in [
            "",
            "-1%",
            "101%",
            "100.01%",
            "9999999999999%",
            "12",
            "12.%",
            "cpu0: 10%",
            "5% extra",
            "NaN%",
            b"5%\0junk",
        ]:
            with self.subTest(value=value):
                self.assertFalse(self.parse("cpu", value)[0])

    def test_umem_label_position_and_real_allocator(self):
        for value in [
            "8388608 5242880 3145728 1 2 3 Umem",
            "Umem: 8388608 5242880 3145728",
            " 8388608\t5242880\t3145728 Umem\r",
        ]:
            with self.subTest(value=value):
                valid, metric = self.parse("memory", value)
                self.assertTrue(valid)
                self.assertEqual(
                    (metric.total, metric.used, metric.tenths), (8388608, 5242880, 625)
                )
                self.assertEqual(self.format(metric, 1), "5.0MB/8.0MB\n62.5%")

    def test_memory_rejects_other_heaps_and_impossible_values(self):
        for value in [
            "100 40 60 Kmem",
            "100 40 60 NotUmem",
            "100 101 0 Umem",
            "0 0 0 Umem",
            "100 40 Umem",
            "100 40 101 Umem",
            "9999999999999999999999 1 0 Umem",
        ]:
            with self.subTest(value=value):
                self.assertFalse(self.parse("memory", value)[0])

    def test_storage_units_decimal_and_numeric_mount_names(self):
        for value, total, used in [
            ("/data 1024M 256M 768M /data", 1 << 30, 1 << 28),
            ("/data2 3.2G 512M 2.7G /data2", int(32 * (1 << 30) // 10), 512 << 20),
            ("/dev/mtdblock12 1000B 250B 750B /data", 1000, 250),
            ("/data 2t 512g 1t /data", 2 << 40, 512 << 30),
            ("/data 1024KB 512KB 512KB /data", 1 << 20, 1 << 19),
        ]:
            with self.subTest(value=value):
                valid, metric = self.parse("storage", value)
                self.assertTrue(valid)
                self.assertEqual(
                    (metric.total, metric.used, metric.tenths),
                    (total, used, used * 1000 // total),
                )

    def test_storage_rejects_malformed_overflow_and_impossible_values(self):
        for value in [
            "Filesystem Size Used Free",
            "/data 0M 0M 0M",
            "/data 1G 2G 0G",
            "/data 1G -1M 1G",
            "/data 1Z 0B 0B",
            "/data 1G 1G 2G",
            "/data 9999999999999999T 0B 0B",
            "/data 1G 2M",
            "/data 1.G 0G 1G",
        ]:
            with self.subTest(value=value):
                self.assertFalse(self.parse("storage", value)[0])

    def collect(self, files, chunk=128, fail_read=False, fail_close=False):
        opened, closed, handles = [], [], {}

        @Open
        def open_file(path):
            name = path.decode()
            opened.append(name)
            if name not in files:
                return -1
            fd = len(handles)  # Deliberately includes valid descriptor zero.
            handles[fd] = [files[name], 0]
            return fd

        @Read
        def read_file(fd, buffer, capacity):
            if fail_read:
                return -1
            data, offset = handles[fd]
            value = data[offset : offset + min(capacity, chunk)]
            handles[fd][1] += len(value)
            c.memmove(buffer, value, len(value))
            return len(value)

        @Close
        def close_file(fd):
            closed.append(fd)
            return -1 if fail_close else 0

        out = (Metric * 3)()
        self.lib.usage_collect(out, c.byref(IO(open_file, read_file, close_file)))
        self.assertEqual(len(closed), len(handles))
        self.assertEqual(len(opened), 3)
        return out

    def test_partial_reads_crlf_no_final_newline_and_largest_mount(self):
        files = {
            "/proc/cpuload": b" 37.2%\n99.0%",
            "/proc/meminfo": b"total used free\r\n100 90 10 Kmem\r\n8388608 5242880 3145728 Umem",
            "/proc/fs/usage": b"Filesystem Size Used Free\n/mtd2 16M 1M 15M\n/data 1024M 256M 768M\n/other 32M 30M 2M",
        }
        for chunk in [1, 2, 7, 127, 128]:
            with self.subTest(chunk=chunk):
                out = self.collect(files, chunk)
                self.assertEqual([m.tenths for m in out], [372, 625, 250])

    def test_read_open_close_failures_are_not_fake_zero_percent(self):
        files = {
            "/proc/cpuload": b"0.0%",
            "/proc/meminfo": b"100 0 100 Umem",
            "/proc/fs/usage": b"/data 100M 0M 100M",
        }
        self.assertTrue(all(m.available for m in self.collect(files)))
        for options in [
            dict(files={}),
            dict(files=files, fail_read=True),
            dict(files=files, fail_close=True),
        ]:
            out = self.collect(**options)
            self.assertTrue(all(not m.available for m in out))
            self.assertEqual(self.format(out[0], 0), "暂不可用")

    def test_overlong_lines_and_read_budget_fail_closed(self):
        out = self.collect(
            {"/proc/cpuload": b"0" * 257 + b"%", "/proc/meminfo": b"0 0 0 Umem\n" * 900}
        )
        self.assertTrue(all(not m.available for m in out))

    def test_ratios_match_integer_arithmetic_at_extremes(self):
        rng = random.Random(413)
        for total in [1, 100, 1 << 32, 1 << 40, 1 << 50] + [
            rng.randrange(1, 1 << 50) for _ in range(250)
        ]:
            for used in [0, total // 3, total - 1, total]:
                valid, metric = self.parse(
                    "memory", f"{total} {used} {total - used} Umem"
                )
                self.assertTrue(valid)
                self.assertEqual(metric.tenths, used * 1000 // total)

    def test_formatter_keeps_terminator_and_guard_bytes(self):
        valid, metric = self.parse("storage", "/data 2G 1G 1G")
        self.assertTrue(valid)
        for capacity in range(0, 80):
            array = (c.c_ubyte * 84)(*([0xA5] * 84))
            self.lib.usage_format(c.byref(metric), 2, c.byref(array, 2), capacity)
            self.assertEqual(list(array[:2]), [0xA5, 0xA5])
            self.assertTrue(all(n == 0xA5 for n in array[2 + capacity :]))
            if capacity:
                self.assertIn(0, list(array[2 : 2 + capacity]))


if __name__ == "__main__":
    unittest.main()
