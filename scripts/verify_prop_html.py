#!/usr/bin/env python3
"""静态核对道具全案。退出码 0 通过，1 内容错误，2 参数或读取错误。"""

import argparse
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.parse import unquote
from xml.etree.ElementTree import TreeBuilder


VOID = set("area base br col embed hr img input link meta param source track wbr".split())
CALL = re.compile(r"""(copyText|copyPre)\s*\(\s*(['"])([^'"]+)\2\s*,\s*this\s*\)\s*;?""")


def label(node):
    return " ".join("".join(node.itertext()).split())


def has_class(node, token):
    return token in node.get("class", "").split()


def target(link):
    return unquote(link.get("href", "").strip())


class Sheet(HTMLParser):
    """模板使用显式闭合标签，保留源位置以便回查。"""

    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.tree = TreeBuilder()
        self.stack = []
        self.lines = {}
        self.ids = {}
        self.errors = []
        self.summary = []

    def issue(self, node, message):
        self.errors.append(f"{self.path}:{self.lines[node]}: {message}")

    def handle_starttag(self, tag, attrs):
        if not self.stack and (tag != "html" or self.lines):
            raise ValueError("全案须由一个 <html> 包裹")
        node = self.tree.start(tag, {k: v or "" for k, v in attrs})
        self.lines[node] = self.getpos()[0]
        if len(node.attrib) != len(attrs):
            self.issue(node, f"<{tag}> 存在重复属性")
        if (has_class(node, "prop-no") or has_class(node, "prompt")
                or re.fullmatch(r"[np]\d+", node.get("id", ""))):
            if not any(n.tag == "article" for n in self.stack):
                self.issue(node, "卡号、名称和提示词必须放在所属的 <article> 内")
        if "id" in node.attrib:
            key = node.get("id")
            if not key or re.search(r"\s", key):
                self.issue(node, "id 为空或含空白")
            elif key in self.ids:
                self.issue(node, f"重复 id #{key}，首次出现在第 {self.lines[self.ids[key]]} 行")
            self.ids[key] = node
        if tag in VOID:
            self.tree.end(tag)
        else:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        if tag not in VOID:
            raise ValueError(f"<{tag}> 不能自闭合")
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if not self.stack:
            raise ValueError(f"多余的 </{tag}>")
        node = self.stack.pop()
        if node.tag != tag:
            raise ValueError(f"第 {self.lines[node]} 行的 <{node.tag}> 尚未闭合，遇到 </{tag}>")
        self.tree.end(tag)

    def handle_data(self, data):
        if not self.stack:
            if data.strip():
                raise ValueError("全案外有多余文字")
            return
        self.tree.data(data)
        if not any(n.tag in {"head", "script", "style", "pre", "article", "nav", "table", "footer"}
                   or n.get("id") in {"notes", "sources"} for n in self.stack):
            self.summary.append(data)

    def handle_comment(self, data):
        if data.strip() == "APPEND":
            raise ValueError("残留 APPEND 占位注释")

    def check_card(self, card, i, linked):
        number, name_id, prompt_id = f"P-{i:02d}", f"n{i}", f"p{i}"
        if linked and card.get("id") != f"card-{i}":
            self.issue(card, f"{number} 应使用 id=card-{i}")
        numbers = [label(n) for n in card.iter() if has_class(n, "prop-no")]
        if numbers != [number]:
            self.issue(card, f"卡号应为唯一的 {number}，实际为 {numbers}")
        names = [n for n in card.iter() if re.fullmatch(r"n\d+", n.get("id", ""))]
        name = label(names[0]) if len(names) == 1 else ""
        if not name or names[0].get("id") != name_id:
            self.issue(card, f"{number} 需要唯一、非空的名称 #{name_id}")
        prompts = [n for n in card.iter() if has_class(n, "prompt") or re.fullmatch(r"p\d+", n.get("id", ""))]
        if (len(prompts) != 1 or prompts[0].tag != "pre" or not has_class(prompts[0], "prompt")
                or prompts[0].get("id") != prompt_id or not label(prompts[0])):
            self.issue(card, f"{number} 需要唯一、非空的 pre.prompt#{prompt_id}")

        expected = {"copyText": name_id, "copyPre": prompt_id}
        for btn in card.iter("button"):
            action, text = btn.get("onclick", "").strip(), label(btn)
            if "复制" not in text and not re.search(r"\b(?:copyText|copyPre)\b", action):
                continue
            call = CALL.fullmatch(action)
            if not call or "disabled" in btn.attrib or not text:
                self.issue(btn, f"{number} 复制按钮为空、禁用或调用格式错误")
                continue
            func, _, key = call.groups()
            if expected.pop(func, None) != key or ("名称" in text) != (func == "copyText"):
                self.issue(btn, f"{number} 复制按钮错配或重复，名称应指向 #{name_id}，提示词应指向 #{prompt_id}")
        for key in expected.values():
            self.issue(card, f"{number} 缺少指向 #{key} 的复制按钮")
        return number, name

    def check_views(self, body, articles, summary):
        if not any("data-views" in a.attrib for a in articles):
            return  # 兼容未记录分卡视图数的旧版全案。
        counts = []
        for i, card in enumerate(articles, 1):
            value = card.get("data-views")
            if value is None:
                self.issue(card, f"P-{i:02d} 缺少 data-views，无法汇总全案视图数")
            elif not re.fullmatch(r"[1-9][0-9]*", value):
                self.issue(card, f"P-{i:02d} 的 data-views 应为正整数，实际为 {value!r}")
            else:
                counts.append(int(value))
        if len(counts) == len(articles):
            total = sum(counts)
            declared = re.findall(r"(\d+)\s*个\s*视图", summary)
            if not declared or any(int(n) != total for n in declared):
                self.issue(body, f"请核对页头视图数，各卡合计 {total} 个视图")

    def check_table(self, body, cards):
        # 尺寸依据表与资产总表并存，按表头或编号定位整张表，保留损坏的行。
        tables = []
        assets = self.ids.get("assets")
        for table in (assets if assets is not None else body).iter("table"):
            rows = [row for row in table.iter("tr") if row.find("td") is not None or row.find("th") is None]
            if (any(label(h) in {"编号", "卡号"} for h in table.iter("th"))
                    or any(re.match(r"P-\d+", label(row)) for row in rows)):
                tables.append((table, rows))
        if len(tables) != 1:
            self.issue(body, f"应有一张道具资产表，找到 {len(tables)} 张")
            return
        table, rows = tables[0]
        if len(rows) != len(cards):
            self.issue(table, f"资产表 {len(rows)} 行，实际 {len(cards)} 卡")
        for i, (row, pair) in enumerate(zip(rows, cards), 1):
            cells = [n for n in row if n.tag in {"td", "th"}][:2]
            if tuple(map(label, cells)) != pair:
                self.issue(row, f"资产表第 {i} 行应为 {pair[0]} {pair[1]}")
            for cell in cells:
                for link in cell.iter("a"):
                    if target(link) != f"#card-{i}":
                        self.issue(link, f"资产表 {pair[0]} 应链接到 #card-{i}")

    def check(self, html, expected):
        self.feed(html)
        self.close()
        if self.stack:
            raise ValueError(f"<{self.stack[-1].tag}> 未闭合")
        if not self.lines:
            raise ValueError("全案为空")
        root = self.tree.close()
        if len(root.findall("body")) != 1:
            raise ValueError("全案需要一个 <body>")
        body = root.find("body")
        articles = list(body.iter("article"))
        navs = list(body.iter("nav"))
        linked = bool(navs) or any("id" in a.attrib for a in articles)
        cards = [self.check_card(a, i, linked) for i, a in enumerate(articles, 1)]
        if not cards:
            self.issue(body, "缺少道具卡 <article>")
        summary = "".join(self.summary)
        declared = re.findall(r"本版\s*(\d+)\s*卡", summary)
        if not declared or any(n != str(len(cards)) for n in declared):
            self.issue(body, f"页头应注明「本版 {len(cards)} 卡」")
        self.check_views(body, articles, summary)
        self.check_table(body, cards)
        for link in body.iter("a"):
            href = target(link)
            if not href or (href.startswith("#") and href[1:] not in self.ids):
                self.issue(link, f"空链接或缺失的页内目标 {href!r}")
        if navs:
            links = [a for nav in navs for a in nav.iter("a")
                     if target(a).startswith("#card-") or re.match(r"P-\d+", label(a))]
            if len(links) != len(cards):
                self.issue(navs[0], f"目录有 {len(links)} 个卡片链接，实际 {len(cards)} 卡")
            for i, (link, (number, name)) in enumerate(zip(links, cards), 1):
                if target(link) != f"#card-{i}" or label(link) not in {number, name, f"{number} {name}", number + name}:
                    self.issue(link, f"目录第 {i} 卡应为 {number} {name} → #card-{i}")
        for key, wanted in expected.items():
            node = self.ids.get(key)
            if node is None or node.tag != "pre" or not has_class(node, "prompt"):
                self.issue(body, f"找不到待比对提示词 #{key}")
                continue
            # 浏览器会忽略 <pre> 后的第一个换行。期望文件可多一个文件末换行。
            actual = "".join(node.itertext())
            if actual.startswith("\n"):
                actual = actual[1:]
            if wanted not in (actual, actual + "\n"):
                index = next((i for i, (a, b) in enumerate(zip(actual, wanted)) if a != b),
                             min(len(actual), len(wanted)))
                self.issue(node, f"#{key} 提示词从第 {index + 1} 个字符起与原文不一致")
        return len(cards)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="道具全案 HTML")
    parser.add_argument("--expect", action="append", default=[], metavar="p1=FILE", help="逐字核对提示词，可重复")
    args = parser.parse_args()
    sheet = Sheet(args.file)
    expected = {}
    try:
        for spec in args.expect:
            key, _, path = spec.partition("=")
            if not re.fullmatch(r"p[1-9]\d*", key) or not path or key in expected:
                parser.error("--expect 需指定不重复的 p1=文件路径")
            expected[key] = Path(path).read_text(encoding="utf-8-sig")
        count = sheet.check(args.file.read_text(encoding="utf-8-sig"), expected)
    except (OSError, UnicodeError) as error:
        print(f"读取失败：{error}", file=sys.stderr)
        return 2
    except ValueError as error:
        sheet.errors.append(f"{args.file}:{sheet.getpos()[0]}: {error}")
    if sheet.errors:
        for issue in sheet.errors:
            print(issue, file=sys.stderr)
        return 1
    print(f"PASS  道具全案 {count} 卡，逐字核对 {len(expected)} 条提示词")
    return 0


if __name__ == "__main__":
    sys.exit(main())
