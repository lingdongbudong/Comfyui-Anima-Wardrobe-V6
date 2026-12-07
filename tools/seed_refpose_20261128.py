# -*- coding: utf-8 -*-
"""v6.33.0 · 给姿势库追加 3 条「参考图姿势」（2026-11-28）

用户口径：「姿势库增加人物参考图姿势分类，其内容为人物站立全身照双手自然
放在身体两侧。一共分 3 个选择，分别为人物正面朝向镜头，侧面朝向镜头，
背面朝向镜头。同时选择这个姿势时背景为纯白色背景，各种道具也屏蔽。
目的是画面中只有人物特征与服装。」

落地方式：
  · 只**追加** 3 条到 `presets/anima_v4_scenes.json`（group=pose，
    theme=「姿势·参考图」，manual_only=True → 不进随机池）；
  · 每条带 `white_bg: true` —— 套用即强制纯白背景 + 清空全部环境字段
    （执行点在 anima_v4_rules.apply_white_bg）；
  · 画幅映射写进 `presets/anima_v4_scene_aspects.json`（portrait），
    面板套用时自动联动工作流比例（syncAspectFor）。
  · **不跑 `tools/build_scenes.py`**：那是重建脚本，会重算全库 level 与
    counters，可能碰到既有 782 条（房规：追加一律新写 seed 脚本）。

用法：
    python tools/seed_refpose_20261128.py --check   # 干跑：只校验，不写盘
    python tools/seed_refpose_20261128.py           # 写盘（自动毫秒备份）
"""
import argparse
import io
import json
import os
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
SCENES = os.path.join(PLUGIN, "presets", "anima_v4_scenes.json")
ASPECTS = os.path.join(PLUGIN, "presets", "anima_v4_scene_aspects.json")
POOLS = os.path.join(PLUGIN, "presets", "anima_v4_pools.json")

# ── 3 条参考图姿势 ────────────────────────────────────────────────
# ⚠️ `scene_nl` 里**不能有逗号** —— `collect()` 会把 tail_extra 按逗号切成
#    标签堆，场景句会碎成一串伪标签（全库 782 条 scene_nl 零逗号）。
# ⚠️ `tags` 的每个值必须是该字段真实存在的选项原文（下面 validate() 逐条查）。
NEW = [
    {
        "id": "sc_pose_ref_front",
        "zh": "🧍 参考图 · 正面全身",
        "group": "pose",
        "theme": "姿势·参考图",
        "desc": "全身站立，双手自然垂在身体两侧，正面朝向镜头，纯白背景无道具",
        "tags": {
            "pose_base": "standing",
            "shot_size": "full body",
            "eye_gaze": "looking at viewer",
        },
        "extra": "white background, simple background, arms at sides",
        "manual_only": True,
        "role_ok": True,
        "level": 0,
        "count_lock": "1girl, solo",
        "white_bg": True,
        "drop_fields": ["place", "prop", "weather", "comp", "texture_fx",
                        "light_fx", "device", "action", "arms_hands"],
        "ban_tags": [],
        "scene_nl": "she stands straight facing the viewer at full height. "
                    "her arms hang loose at her sides and her feet rest flat "
                    "on the floor.",
    },
    {
        "id": "sc_pose_ref_side",
        "zh": "🧍 参考图 · 侧面全身",
        "group": "pose",
        "theme": "姿势·参考图",
        "desc": "全身站立，双手自然垂在身体两侧，侧身朝向镜头，纯白背景无道具",
        "tags": {
            "pose_base": "standing",
            "shot_size": "full body",
            "viewpoint": "from side",
        },
        "extra": "white background, simple background, profile, arms at sides",
        "manual_only": True,
        "role_ok": True,
        "level": 0,
        "count_lock": "1girl, solo",
        "white_bg": True,
        "drop_fields": ["place", "prop", "weather", "comp", "texture_fx",
                        "light_fx", "device", "action", "arms_hands"],
        "ban_tags": [],
        "scene_nl": "she stands in profile with her body turned to the side. "
                    "her arms hang straight down at her sides.",
    },
    {
        "id": "sc_pose_ref_back",
        "zh": "🧍 参考图 · 背面全身",
        "group": "pose",
        "theme": "姿势·参考图",
        "desc": "全身站立，双手自然垂在身体两侧，背对镜头，纯白背景无道具",
        "tags": {
            "pose_base": "standing",
            "shot_size": "full body",
            "viewpoint": "from behind",
        },
        "extra": "white background, simple background, arms at sides",
        "manual_only": True,
        "role_ok": True,
        "level": 0,
        "count_lock": "1girl, solo",
        "white_bg": True,
        "drop_fields": ["place", "prop", "weather", "comp", "texture_fx",
                        "light_fx", "device", "action", "arms_hands"],
        "ban_tags": [],
        "scene_nl": "she stands with her back turned to the viewer at full height. "
                    "her arms hang straight down at her sides.",
    },
]

ASPECT_NOTE = "全身参考图 → 竖幅构图"


def stamp():
    return time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"


def load(p):
    with io.open(p, encoding="utf-8") as fh:
        return json.load(fh)


def save(p, obj):
    shutil.copy2(p, f"{p}.bak-refpose-{stamp()}")
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def option_index():
    """{field_key: set(en)} —— 逐字段的合法选项表。"""
    pools = load(POOLS)
    out = {}
    for sec in pools.get("sections") or []:
        for f in sec.get("fields") or []:
            out[f["key"]] = {str(o[1]) for o in (f.get("opts") or [])}
    return out


def validate(doc):
    """返回错误列表（空 = 通过）。"""
    errs = []
    have = {s["id"] for s in doc["scenes"]}
    idx = option_index()
    for sc in NEW:
        if sc["id"] in have:
            errs.append(f"id 已存在：{sc['id']}")
        for k, v in (sc.get("tags") or {}).items():
            if k not in idx:
                errs.append(f"{sc['id']}: 未知字段 {k}")
            elif str(v) not in idx[k]:
                errs.append(f"{sc['id']}: 字段 {k} 没有选项「{v}」")
        if "," in str(sc.get("scene_nl") or ""):
            errs.append(f"{sc['id']}: scene_nl 含逗号")
        for t in str(sc.get("extra") or "").split(","):
            if not t.strip():
                continue
            if not t.strip().replace(" ", "").replace("-", "").isalpha():
                errs.append(f"{sc['id']}: extra 里有非英文标签「{t.strip()}」")
        if not sc.get("white_bg"):
            errs.append(f"{sc['id']}: 缺 white_bg 标记")
        if not sc.get("manual_only"):
            errs.append(f"{sc['id']}: 参考图姿势必须 manual_only（不进随机池）")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    doc = load(SCENES)
    asp = load(ASPECTS)
    errs = validate(doc)
    if errs:
        print("✗ 校验未通过：")
        for e in errs:
            print("   -", e)
        raise SystemExit(2)
    print(f"✓ 校验通过（现有 {len(doc['scenes'])} 条 → 追加 {len(NEW)} 条）")
    for sc in NEW:
        print(f"   + {sc['id']:22s} {sc['zh']}")

    if args.check:
        print("\n[干跑] 未写盘。")
        return

    before = doc["_meta"]["counters"]["scenes"]
    doc["scenes"].extend(NEW)
    cnt = doc["_meta"]["counters"]
    cnt["scenes"] = len(doc["scenes"])
    cnt["by_group"]["pose"] = cnt["by_group"].get("pose", 0) + len(NEW)
    for sc in NEW:
        k = str(int(sc.get("level", 0)))
        cnt["by_level"][k] = cnt["by_level"].get(k, 0) + 1
    save(SCENES, doc)
    print(f"\n✓ scenes.json：{before} → {cnt['scenes']}（pose {cnt['by_group']['pose']}）")

    asp_before = asp["_meta"].get("count")
    for sc in NEW:
        asp["aspects"][sc["id"]] = {"a": "portrait", "why": ASPECT_NOTE}
    asp["_meta"]["count"] = len(asp["aspects"])
    save(ASPECTS, asp)
    print(f"✓ aspects：{asp_before} → {asp['_meta']['count']}（3 条 portrait）")
    print("\n⚠️ 数据进的是 `_CACHE` —— 必须重启 ComfyUI 才生效。")


if __name__ == "__main__":
    main()
