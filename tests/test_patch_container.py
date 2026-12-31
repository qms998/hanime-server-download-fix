#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_container.py 的单元测试，不依赖上游项目代码。

运行（项目根目录）:
    python -m unittest discover -s tests -p "test_*.py" -v
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PATCHER = os.path.join(HERE, "..", "scripts", "patch_container.py")

SAMPLE = (
    "class VideoService:\n"
    "    def _extract_stream_urls(self, video_elem):\n"
    "        stream_urls_list = []\n"
    "        source_elements = video_elem.find_all('source') if video_elem else []\n"
    "        for source_ele in source_elements:\n"
    "            source_url = source_ele.get('src', '')\n"
    "            if not source_url:\n"
    "                continue\n"
    "        return stream_urls_list\n"
)


def run_patcher(target):
    env = dict(os.environ, TARGET=target, PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, PATCHER],
        capture_output=True,
        text=True,
        env=env,
    )


class PatchContainerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="hanime-fix-test-")
        self.target = os.path.join(self.tmp, "video_service.py")

    def tearDown(self):
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, text, newline=""):
        with open(self.target, "w", encoding="utf-8", newline=newline) as f:
            f.write(text)

    def read(self):
        with open(self.target, "r", encoding="utf-8", newline="") as f:
            return f.read()

    def test_patch_creates_backup_and_is_idempotent(self):
        self.write(SAMPLE)
        r = run_patcher(self.target)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PATCHED", r.stdout)
        patched = self.read()
        self.assertIn("data-src", patched)
        self.assertIn("data-source", patched)
        self.assertEqual(self.read() + "", patched)
        with open(self.target + ".bak", encoding="utf-8", newline="") as f:
            self.assertEqual(f.read(), SAMPLE)

        r2 = run_patcher(self.target)
        self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
        self.assertIn("ALREADY_PATCHED", r2.stdout)
        self.assertEqual(self.read(), patched)

    def test_crlf_is_preserved(self):
        self.write(SAMPLE.replace("\n", "\r\n"))
        r = run_patcher(self.target)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        patched = self.read()
        self.assertIn("data-src", patched)
        self.assertGreater(patched.count("\r\n"), 0)
        self.assertEqual(patched.count("\n"), patched.count("\r\n"))

    def test_patched_code_compiles(self):
        self.write(SAMPLE)
        r = run_patcher(self.target)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        compile(self.read(), self.target, "exec")

    def test_missing_target(self):
        r = run_patcher(os.path.join(self.tmp, "nope.py"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("TARGET_NOT_FOUND", r.stdout)

    def test_target_line_not_found(self):
        self.write("def _extract_stream_urls():\n    pass\n")
        r = run_patcher(self.target)
        self.assertEqual(r.returncode, 3)
        self.assertIn("TARGET_LINE_NOT_FOUND", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
