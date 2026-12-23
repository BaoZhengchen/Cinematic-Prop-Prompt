#!/usr/bin/env python3
"""检查 UTF-8 提示词。只执行用户指定的文字或长度约束。"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="提示词 TXT")
    parser.add_argument("--require", action="append", default=[], help="必须出现的原文，可重复")
    parser.add_argument("--exclude", action="append", default=[], help="须排除的原文，可重复")
    parser.add_argument("--max-chars", type=int, help="正整数，含标点与段内空白")
    args = parser.parse_args()
    if args.max_chars is not None and args.max_chars < 1:
        parser.error("--max-chars 必须为正整数")
    if "" in args.require or "" in args.exclude:
        parser.error("逐字检查需要非空的文本")
    try:
        content = args.file.read_text(encoding="utf-8-sig").removesuffix("\n")
    except (OSError, UnicodeError) as error:
        print(f"读取失败：{error}", file=sys.stderr)
        return 2

    errors = []
    if not content.strip():
        errors.append("提示词为空")
    if args.max_chars is not None and len(content) > args.max_chars:
        errors.append(f"正文有 {len(content)} 个字符，超过指定上限 {args.max_chars}")
    for phrase in args.require:
        if phrase not in content:
            errors.append(f"缺少指定文字 {phrase!r}")
    for phrase in args.exclude:
        if phrase in content:
            errors.append(f"发现排除文字 {phrase!r}")
    if errors:
        for message in errors:
            print(f"{args.file}: {message}", file=sys.stderr)
        return 1

    print(f"PASS  {len(content)} 字符，包含项 {len(args.require)}，排除项 {len(args.exclude)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
