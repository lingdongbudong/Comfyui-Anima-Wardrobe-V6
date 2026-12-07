# -*- coding: utf-8 -*-
"""修正角色缩略图 slug（v6.34.1）

问题（用户 2026-12-06 01:16 报「有四个角色没有预览图」）：
  那四条记录的 `thumb` 字段直接存了**原始 tag**（`mortis_(bang_dream!)`），
  而 `GET /thumb/{name}` 有路径穿越防护 `[a-z0-9_]{1,120}` —— 括号与感叹号
  直接 400，面板回落成首字母色块（截图里的「莫 / 多 / 米 / 薇」）。

为什么只有这四个：BanG Dream! 那批里有 4 位角色的 tag 带 `_(bang_dream!)` 后缀，
其余 41 位的 tag 本身合法。旧条目（2000+）的 thumb 在建库时已经洗过，是干净的。

修法（三件事，可重复跑）：
  ① 全库扫一遍 thumb，不合法的按统一规则清洗：
        slug = re.sub(r"[^a-z0-9]+", "_", tag.lower()).strip("_")
  ② 磁盘上若已有「旧名.webp」而新名不存在 → 改名（不删任何图）
  ③ 同步 tools/manual_characters.json（否则重建库时又写回脏值）

用法：
    python tools/fix_thumb_slugs.py --check
    python tools/fix_thumb_slugs.py
"""
import argparse
import io
import json
import os
import re
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
CHARS = os.path.join(PLUGIN, "presets", "anima_v4_characters.json")
MANUAL = os.path.join(HERE, "manual_characters.json")
THUMBS = os.path.join(PLUGIN, "presets", "thumbs")
VALID = re.compile(r"[a-z0-9_]{1,120}")


def stamp():
    return time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"


def slugify(tag):
    return re.sub(r"[^a-z0-9]+", "_", str(tag).lower()).strip("_")


def load(p):
    with io.open(p, encoding="utf-8") as fh:
        return json.load(fh)


def save(p, obj, tag):
    shutil.copy2(p, f"{p}.bak-{tag}-{stamp()}")
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def fix(doc, label):
    """返回 (改动列表, 错误列表)；原地修改 doc。"""
    changes, errs = [], []
    seen = {}
    for c in doc.get("characters") or []:
        cur = str(c.get("thumb") or "").strip()
        if cur and VALID.fullmatch(cur):
            continue
        want = slugify(cur or c.get("tag") or "")
        if not want:
            errs.append(f"{c.get('tag')}: 洗不出合法 slug")
            continue
        if want in seen:
            errs.append(f"{c.get('tag')}: slug {want} 与 {seen[want]} 撞名")
            continue
        seen[want] = c.get("tag")
        c["thumb"] = want
        changes.append((label, c.get("tag"), cur, want))
    return changes, errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    doc = load(CHARS)
    changes, errs = fix(doc, "characters")
    manual = load(MANUAL)
    mchanges, merrs = fix(manual, "manual")
    errs += merrs

    print(f"✓ 待修：characters {len(changes)} 条 / manual {len(mchanges)} 条")
    for label, tag, old, new in changes:
        print(f"   {label}: {tag}\n      {old!r} → {new!r}")
    if errs:
        print("✗ 有冲突，停止：")
        for e in errs:
            print("   -", e)
        raise SystemExit(2)

    # 磁盘改名：旧名文件存在、新名不存在时才动（characters 与 manual 会给出同一批，按 (old,new) 去重）
    renames, seen_pair = [], set()
    for _label, _tag, old, new in changes + mchanges:
        if not old or old == new or (old, new) in seen_pair:
            continue
        seen_pair.add((old, new))
        src = os.path.join(THUMBS, f"{old}.webp")
        dst = os.path.join(THUMBS, f"{new}.webp")
        if os.path.isfile(src) and not os.path.exists(dst):
            renames.append((src, dst))
        elif not os.path.isfile(src) and not os.path.exists(dst):
            print(f"   ⚠ 磁盘上既没有 {old}.webp 也没有 {new}.webp（{_tag}）")
    print(f"✓ 需要改名 {len(renames)} 个文件")

    if a.check:
        print("\n[干跑] 未写盘")
        return

    for src, dst in renames:
        os.replace(src, dst)
        print("   rename", os.path.basename(src), "→", os.path.basename(dst))

    save(CHARS, doc, "thumbslug")
    save(MANUAL, manual, "thumbslug")
    print(f"✓ 已写盘（characters + manual）；文件改名 {len(renames)} 个")
    print("\n⚠️ 角色库进 `_CACHE` —— 出图 / 开面板前触发一次 clear_cache：")
    print("   POST /anima-wardrobe-v6/outfit-library/scene-override {\"enabled\": false}")


if __name__ == "__main__":
    main()
