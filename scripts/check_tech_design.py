#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""techdesign-write 质量门禁校验器

用法:
    python3 check_tech_design.py <文稿路径> [--json] [--quiet]

退出码:
    0 = 全部通过(可含 WARN)
    1 = 存在 FAIL,不得交付
    2 = 输入错误(文件不存在 / 无法解析)
"""

import argparse
import json
import re
import sys
from pathlib import Path

CHAPTERS = [
    (1, "需求理解"),
    (2, "架构设计"),
    (3, "模块划分"),
    (4, "接口设计"),
    (5, "数据设计"),
    (6, "流程"),
    (7, "异常与边界"),
    (8, "决策"),
    (9, "非功能"),
    (10, "测试与验收"),
    (11, "发布"),
    (12, "风险"),
]

PLACEHOLDERS = ["TODO", "TBD", "XXX", "待补充", "<待填>", "???", "FIXME"]
NOT_APPLICABLE = ["本期不涉及", "不适用", "lite 档不展开"]

results = []


def add(code, level, msg):
    results.append({"code": code, "level": level, "msg": msg})


def parse_chapters(text):
    """返回 {num: {"title": t, "body": b}},按出现顺序。"""
    heads = []
    for m in re.finditer(r"(?m)^##\s+(\d{1,2})\s*[\.、]\s*(.+)$", text):
        heads.append((int(m.group(1)), m.group(2).strip(), m.start(), m.end()))
    chapters = {}
    for i, (num, title, _start, end) in enumerate(heads):
        stop = heads[i + 1][2] if i + 1 < len(heads) else len(text)
        # 若下一章是附录,同样截断
        appendix = re.search(r"(?m)^##\s*附录", text[end:])
        if appendix:
            stop = min(stop, end + appendix.start())
        chapters[num] = {"title": title, "body": text[end:stop]}
    return chapters, heads


def section_blocks(body, prefix_re):
    """按 ### 切子节,返回 [(标题行, 正文)]"""
    parts = re.split(r"(?m)^###\s+", body)
    out = []
    for p in parts[1:]:
        first, _, rest = p.partition("\n")
        if re.search(prefix_re, first):
            out.append((first.strip(), rest))
    return out


def check(text):
    text = text.lstrip("\ufeff").replace("\r\n", "\n")

    # ---------- TD01 12 章齐全且顺序正确 ----------
    chapters, heads = parse_chapters(text)
    missing = [f"{n}.{kw}" for n, kw in CHAPTERS if n not in chapters]
    if missing:
        add("TD01", "FAIL", "缺少章节: " + "、".join(missing))
    else:
        nums = [h[0] for h in heads if 1 <= h[0] <= 12]
        if nums != sorted(nums) or nums != list(range(1, 13)):
            add("TD01", "FAIL", f"章节编号未按 1-12 连续顺序出现,实际: {nums}")
        else:
            bad_kw = [
                f"{n}.{kw}"
                for n, kw in CHAPTERS
                if kw not in chapters[n]["title"]
            ]
            if bad_kw:
                add("TD01", "WARN", "章节标题与建议名称不符(可接受,确认非误删): " + "、".join(bad_kw))
            else:
                add("TD01", "PASS", "12 章齐全且顺序正确")

    # ---------- TD02 附录 ----------
    apx_a = re.search(r"(?m)^##\s*附录\s*A", text)
    apx_b = re.search(r"(?m)^##\s*附录\s*B", text)
    if apx_a and apx_b:
        add("TD02", "PASS", "附录 A / B 均存在")
    else:
        add("TD02", "FAIL", f"附录缺失: {'A ' if not apx_a else ''}{'B' if not apx_b else ''}".strip())

    # ---------- TD03 元信息表 ----------
    head_area = text[: heads[0][2]] if heads else text[:2000]
    need = [("PRD", "PRD 来源"), ("深度", "深度档位"), ("待确认", "待确认事项数")]
    miss3 = [label for kw, label in need if kw not in head_area]
    if miss3:
        add("TD03", "FAIL", "文档元信息表缺少字段: " + "、".join(miss3))
    else:
        add("TD03", "PASS", "文档元信息表完整")

    # ---------- TD04 / TD05 功能点 ----------
    features = sorted(set(re.findall(r"\bF-\d{2}\b", text)))
    if not features:
        add("TD04", "FAIL", "未发现任何功能点编号 F-xx,第 1 章功能点清单缺失")
    else:
        ch1 = chapters.get(1, {}).get("body", "")
        ch1_feats = set(re.findall(r"\bF-\d{2}\b", ch1))
        no_ch1 = [f for f in features if f not in ch1_feats]
        if no_ch1:
            add("TD04", "WARN", "以下功能点未出现在第 1 章清单(可能为跨章新增): " + ", ".join(no_ch1))
        # 验收信号:第 1 章功能点表需 ≥5 列
        tbl = re.search(r"(?m)^\|[^\n]*编号[^\n]*\|[^\n]*\n\|[\s:\-|]+\|", ch1)
        if not tbl:
            add("TD04", "FAIL", "第 1 章未发现功能点清单表(需含「编号」表头)")
        else:
            header = tbl.group(0).split("\n")[0]
            if header.count("|") < 6:
                add("TD04", "WARN", "功能点表列数偏少,建议含「验收信号」与「PRD 出处」列")
            else:
                add("TD04", "PASS", f"功能点表存在,共 {len(features)} 个功能点")

    ch10 = chapters.get(10, {}).get("body", "")
    unmapped = [f for f in features if f not in ch10]
    if features:
        if unmapped:
            add("TD05", "FAIL", "以下功能点在第 10 章无用例映射: " + ", ".join(unmapped))
        else:
            add("TD05", "PASS", "全部功能点在第 10 章有用例映射")

    # ---------- TD06 Mermaid ----------
    fences = len(re.findall(r"(?m)^```", text))
    mermaid = len(re.findall(r"(?m)^```\s*mermaid", text))
    if fences % 2 != 0:
        add("TD06", "FAIL", f"代码围栏数为奇数({fences}),存在未闭合的 ``` 块")
    elif mermaid < 2:
        add("TD06", "FAIL", f"仅 {mermaid} 个 Mermaid 图,至少需 2 个(架构图 + 时序/流程/ER 图)")
    else:
        add("TD06", "PASS", f"Mermaid 图 {mermaid} 个,围栏闭合")

    # ---------- TD07 / TD08 决策卡 ----------
    card_heads = list(re.finditer(r"(?m)^#{3,6}\s*(D-\d{2})\b[^\n]*$", text))
    if len(card_heads) < 3:
        add("TD07", "FAIL", f"决策卡仅 {len(card_heads)} 张,至少需 3 张")
    else:
        add("TD07", "PASS", f"决策卡 {len(card_heads)} 张")
    bad_cards, bad_alts = [], []
    for i, m in enumerate(card_heads):
        stop = card_heads[i + 1].start() if i + 1 < len(card_heads) else len(text)
        block = text[m.start():stop]
        kw_miss = [k for k in ("背景", "备选", "选择", "代价", "可逆") if k not in block]
        if kw_miss:
            bad_cards.append(f"{m.group(1)} 缺 {'/'.join(kw_miss)}")
        # 备选方案条数
        lines = block.split("\n")
        alt_idx = next((j for j, ln in enumerate(lines) if "备选" in ln), None)
        if alt_idx is not None:
            cnt = 0
            for ln in lines[alt_idx + 1:]:
                if re.match(r"^-\s+\*\*", ln):
                    break
                if re.match(r"^\s*[-*]\s+\S", ln):
                    cnt += 1
            if cnt < 2:
                bad_alts.append(f"{m.group(1)} 备选仅 {cnt} 条")
    if bad_cards:
        add("TD07", "FAIL", "决策卡五段不全: " + "; ".join(bad_cards))
    if bad_alts:
        add("TD08", "FAIL", "决策卡备选方案不足 2 个: " + "; ".join(bad_alts))
    elif card_heads:
        add("TD08", "PASS", "决策卡备选方案均 ≥2 条")

    # ---------- TD09 / TD11 接口 ----------
    ch4 = chapters.get(4, {}).get("body", "")
    apis = section_blocks(ch4, r"API-\d{2}")
    if not apis and "本期不涉及" not in ch4 and "不适用" not in ch4:
        add("TD09", "FAIL", "第 4 章未发现 API-xx 接口小节,也未声明「本期不涉及」")
    else:
        no_err = [t.split()[0] for t, b in apis if "错误码" not in b]
        if no_err:
            add("TD09", "FAIL", "以下接口未定义错误码: " + ", ".join(no_err))
        elif apis:
            add("TD09", "PASS", f"{len(apis)} 个接口均定义了错误码")

    ch7 = chapters.get(7, {}).get("body", "")
    if "错误码" not in ch7:
        add("TD10", "FAIL", "第 7 章缺少错误码表")
    else:
        rows = [ln for ln in ch7.split("\n") if ln.strip().startswith("|") and "ERR-" in ln]
        if not rows:
            add("TD10", "FAIL", "第 7 章错误码表无数据行")
        else:
            add("TD10", "PASS", f"错误码表 {len(rows)} 行")

    e4 = set(re.findall(r"\bERR-\d{3,5}\b", ch4))
    e7 = set(re.findall(r"\bERR-\d{3,5}\b", ch7))
    only4 = sorted(e4 - e7)
    if e4 and only4:
        add("TD11", "FAIL", "第 4 章出现但第 7 章未定义的错误码: " + ", ".join(only4))
    elif e4:
        add("TD11", "PASS", "接口错误码与第 7 章错误码表闭合")

    # ---------- TD12 待确认表 ----------
    ch12 = chapters.get(12, {}).get("body", "")
    if not ch12:
        add("TD12", "FAIL", "第 12 章为空")
    else:
        header = None
        for ln in ch12.split("\n"):
            if ln.strip().startswith("|") and "编号" in ln and ("假设" in ln or "待确认" in ln):
                header = ln
                break
        if not header:
            add("TD12", "FAIL", "第 12 章未发现待确认事项表(需含「编号 / 待确认事项 / 影响章节 / 当前默认假设」)")
        else:
            cols = [c.strip() for c in header.strip().strip("|").split("|")]
            idx = next((i for i, c in enumerate(cols) if "假设" in c), None)
            data = []
            started = False
            for ln in ch12.split("\n"):
                if ln.strip().startswith("|"):
                    if ln.strip() == header.strip():
                        started = True
                        continue
                    if started and re.match(r"^\|[\s:\-|]+\|?$", ln.strip()):
                        continue
                    if started:
                        data.append([c.strip() for c in ln.strip().strip("|").split("|")])
                elif started and data:
                    break
            if not data:
                add("TD12", "FAIL", "待确认表无数据行")
            else:
                empty = [
                    r[0] if r else "?"
                    for r in data
                    if idx is None or len(r) <= idx or len(r[idx]) <= 2
                ]
                if empty:
                    add("TD12", "FAIL", "以下待确认项未填「当前默认假设」: " + ", ".join(empty))
                else:
                    add("TD12", "PASS", f"待确认表 {len(data)} 行,均含默认假设")

    # ---------- TD13 占位符 ----------
    hits = [p for p in PLACEHOLDERS if p in text]
    if hits:
        add("TD13", "FAIL", "文档残留占位符: " + "、".join(hits))
    else:
        add("TD13", "PASS", "无占位符残留")

    # ---------- TD14 空章节 ----------
    empty = []
    for n in range(1, 13):
        body = chapters.get(n, {}).get("body", "").strip()
        if not body:
            empty.append(f"{n}")
            continue
        if len(body) < 200 and not any(k in body for k in NOT_APPLICABLE):
            empty.append(f"{n}(过短且未声明不适用)")
    if empty:
        add("TD14", "FAIL", "以下章节为空或过短: " + ", ".join(empty))
    else:
        add("TD14", "PASS", "各章均有实质内容或已声明不适用")

    # ---------- TD15 工作量合计 ----------
    if apx_a:
        seg = text[apx_a.end():]
        nxt = re.search(r"(?m)^##\s*附录\s*B", seg)
        seg = seg[: nxt.start()] if nxt else seg
        if "合计" in seg:
            add("TD15", "PASS", "附录 A 含合计行")
        else:
            add("TD15", "WARN", "附录 A 未见「合计」行,请确认人日已汇总")
    # ---------- TD16 表结构 ----------
    ch5 = chapters.get(5, {}).get("body", "")
    tables = section_blocks(ch5, r"T-\d{2}")
    bad_t = [t.split()[0] for t, b in tables if "字段" not in b or "|" not in b]
    if bad_t:
        add("TD16", "FAIL", "以下数据表小节缺字段表: " + ", ".join(bad_t))
    elif tables:
        add("TD16", "PASS", f"{len(tables)} 张表均有字段表")
    return results


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("path")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    p = Path(args.path).expanduser()
    if not p.is_file():
        print(f"[ERROR] 文件不存在: {p}", file=sys.stderr)
        return 2
    text = p.read_text(encoding="utf-8", errors="replace")
    if len(text.strip()) < 500:
        print(f"[ERROR] 文稿过短({len(text)} 字符),疑似非完整文档", file=sys.stderr)
        return 2

    check(text)
    fails = [r for r in results if r["level"] == "FAIL"]
    warns = [r for r in results if r["level"] == "WARN"]

    if args.json:
        print(json.dumps({"path": str(p), "fail": len(fails), "warn": len(warns), "results": results},
                         ensure_ascii=False, indent=2))
    else:
        if not args.quiet:
            print(f"技术设计文稿门禁校验: {p.name}")
            print("-" * 72)
        for r in results:
            if r["level"] == "PASS" and args.quiet:
                continue
            icon = {"PASS": "PASS", "WARN": "WARN", "FAIL": "FAIL"}[r["level"]]
            print(f"[{icon}] {r['code']}  {r['msg']}")
        print("-" * 72)
        print(f"结果: {len(results) - len(fails) - len(warns)} 通过 / {len(warns)} 警告 / {len(fails)} 失败")
        if fails:
            print("存在 FAIL 项,按 SKILL.md P4 要求修复后重跑,不得交付。")

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
