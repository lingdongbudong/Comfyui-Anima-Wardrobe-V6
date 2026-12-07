# -*- coding: utf-8 -*-
"""v6.33.0 · BanG Dream! 角色扩充入库（2026-11-28）

用户口径：「角色库 BanG Dream! 作品扩展增加角色（如附件图）」+「全企划约 70 位，
必须联网核。如果网络不通就先不做等我改网络后再做」。

联网核验见 `tools/bangdream_characters_20261128.json` 的 `_meta.method`
（safebooru.org 枚举 + 作品归属占比过滤 + 定点补录）。

本脚本只做三件事，**不重建库**：
  ① 把规格里**库里还没有**的角色追加进 `presets/anima_v4_characters.json`
     （按 pop 降序插入，保持既有排序约定；稳定排序 → 同 pop 的既有条目不动）；
  ② 更新 `works` 里 bang dream! 的 count / pop，并按 count 降序重排作品表；
  ③ 同步 `tools/manual_characters.json`，这样将来联网重跑 build_characters.py
     也不会把这批角色丢掉（build 的 render() 会合并手工表）。

用法：
    python tools/seed_bangdream.py --check   # 干跑：只校验与统计
    python tools/seed_bangdream.py           # 写盘（自动毫秒备份）
"""
import argparse
import io
import json
import os
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
SPEC = os.path.join(HERE, "bangdream_characters_20261128.json")
CHARS = os.path.join(PLUGIN, "presets", "anima_v4_characters.json")
MANUAL = os.path.join(HERE, "manual_characters.json")

WORK_ID = "bang_dream"
WORK_EN = "bang dream!"
WORK_ZH = "BanG Dream!"


def stamp():
    return time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"


def load(p):
    with io.open(p, encoding="utf-8") as fh:
        return json.load(fh)


def save(p, obj, tag):
    shutil.copy2(p, f"{p}.bak-{tag}-{stamp()}")
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    spec = load(SPEC)
    doc = load(CHARS)
    manual = load(MANUAL)

    have = {c["tag"] for c in doc["characters"]}
    new = [c for c in spec["characters"] if c["tag"] not in have]

    # ── 校验（写盘前必须全过）───────────────────────────────────────
    errs = []
    for c in new:
        for k in ("tag", "name", "work", "trigger", "hair", "eyes", "tags"):
            if not c.get(k):
                errs.append(f"{c['tag']}: 缺字段 {k}")
        if c["work"] != WORK_EN:
            errs.append(f"{c['tag']}: work 应为 {WORK_EN}，实为 {c['work']}")
        if not str(c["trigger"]).endswith(WORK_EN):
            errs.append(f"{c['tag']}: trigger 必须以「, {WORK_EN}」结尾")
        if "1girl" not in c["tags"]:
            errs.append(f"{c['tag']}: tags 缺 1girl")
        if not isinstance(c.get("pop"), int) or c["pop"] < 0:
            errs.append(f"{c['tag']}: pop 非法")
    dup = [c["tag"] for c in spec["characters"] if c["tag"] in have]
    print(f"✓ 规格 {len(spec['characters'])} 位：库里已有 {len(dup)} 位，"
          f"待新增 {len(new)} 位")
    if dup:
        print("  已在库（跳过）：", ", ".join(dup))
    if errs:
        print("✗ 校验未通过：")
        for e in errs:
            print("   -", e)
        raise SystemExit(2)

    if args.check:
        print("\n[干跑] 未写盘。新增后总数：", len(have) + len(new))
        return

    # ── ① 角色：按 pop 降序合并（稳定排序，同 pop 的既有条目不动）────
    before = len(doc["characters"])
    merged = list(doc["characters"]) + new
    merged.sort(key=lambda c: -(c.get("pop") or 0))
    doc["characters"] = merged

    # ── ② 作品：count / pop，并按 count 降序重排 ─────────────────────
    w = next((x for x in doc["works"] if x["id"] == WORK_ID), None)
    if w is None:
        doc["works"].append({"id": WORK_ID, "en": WORK_EN, "zh": WORK_ZH,
                             "count": 0, "pop": 0, "target": False})
        w = doc["works"][-1]
    w["count"] = sum(1 for c in doc["characters"] if c["work"] == WORK_EN)
    w["pop"] = sum(int(c.get("pop") or 0) for c in doc["characters"]
                   if c["work"] == WORK_EN)
    doc["works"].sort(key=lambda x: -int(x.get("count") or 0))

    meta = doc.setdefault("_meta", {})
    counters = meta.setdefault("counters", {})
    counters["total"] = len(doc["characters"])
    counters["works"] = len(doc["works"])
    counters["with_zh"] = sum(1 for c in doc["characters"] if c.get("zh"))
    meta["count"] = len(doc["characters"])

    save(CHARS, doc, "bangdream")
    print(f"✓ characters.json：{before} → {len(doc['characters'])} 条"
          f"（Bang Dream! {w['count']} 位）")

    # ── ③ 手工表同步（防止将来重建丢角色）──────────────────────────
    mhave = {c["tag"] for c in manual["characters"]}
    mnew = [c for c in new if c["tag"] not in mhave]
    manual["characters"].extend(mnew)
    mw = manual.setdefault("_meta", {}).setdefault("works", {})
    mw[WORK_EN] = WORK_ZH
    manual["_meta"]["added_at"] = manual["_meta"].get("added_at") or "2026-11-28"
    save(MANUAL, manual, "bangdream")
    print(f"✓ manual_characters.json：+{len(mnew)} 条（共 {len(manual['characters'])}）")
    print("\n⚠️ 角色库进 `_CACHE` —— 必须重启 ComfyUI 才生效。"
          "缩略图暂缺（面板回落到首字母色块），补图："
          "python tools/fetch_character_thumbs.py")


if __name__ == "__main__":
    main()
