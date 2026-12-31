#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hanime-server 下载修复：兼容源站 <source data-src="...">。

背景：hanime1.me 把详情页 <source> 标签从 src 改为懒加载 data-src，
后端 video_service.py 的 _extract_stream_urls() 只读 src，导致 stream_urls 为空，
下载报「未找到有效的下载链接」。

用法（容器内）:
    python patch_container.py
可用环境变量 TARGET 覆盖目标文件路径，便于本地测试。

输出:
    PATCHED           已打补丁（退出码 0）
    ALREADY_PATCHED   已是修补后的代码（退出码 0）
    其他 + 非零退出码 未找到目标行/文件，需要手工处理
"""
import os
import re
import shutil
import sys

TARGET = os.environ.get("TARGET", "/app/backend/app/services/video_service.py")

# 已是修补后的代码（兼容引号和空白差异）
ALREADY_RE = re.compile(r"""source_ele\.get\(\s*['"](?:data-src|data-source)['"]""")
# 待替换的原始行，捕获缩进与行尾，兼容 CRLF/LF
OLD_RE = re.compile(
    r"^([ \t]*)source_url = source_ele\.get\('src', ''\)[ \t]*(\r?\n)",
    re.MULTILINE,
)


def main() -> int:
    if not os.path.isfile(TARGET):
        print("TARGET_NOT_FOUND: %s" % TARGET)
        return 2

    with open(TARGET, "r", encoding="utf-8", newline="") as f:
        src = f.read()

    if ALREADY_RE.search(src):
        print("ALREADY_PATCHED")
        return 0

    m = OLD_RE.search(src)
    if not m:
        print("TARGET_LINE_NOT_FOUND: %s" % TARGET)
        # 打印函数附近内容便于手工定位
        idx = src.find("def _extract_stream_urls")
        if idx != -1:
            print("--- context ---")
            print(src[idx:idx + 600])
        return 3

    indent, eol = m.group(1), m.group(2)
    new_block = (
        "%s# 源站 <source> 改为懒加载 data-src，兼容 src/data-src/data-source%s"
        "%ssource_url = source_ele.get('src') or source_ele.get('data-src') "
        "or source_ele.get('data-source') or ''%s"
    ) % (indent, eol, indent, eol)

    patched = src[:m.start()] + new_block + src[m.end():]

    backup = TARGET + ".bak"
    if not os.path.exists(backup):
        shutil.copy2(TARGET, backup)

    with open(TARGET, "w", encoding="utf-8", newline="") as f:
        f.write(patched)

    print("PATCHED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
