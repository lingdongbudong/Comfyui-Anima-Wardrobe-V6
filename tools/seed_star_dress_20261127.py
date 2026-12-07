# -*- coding: utf-8 -*-
"""种入 10 套「星点面料礼服」（用户 2026-11-27）。

需求原话：给服装库加「表面有星点装饰的黑色礼服 + 黑色细高跟鞋」、
「同款开叉礼服 + 紫色星点丝袜 + 黑色细高跟鞋」，以及这两款换色的变体，共 10 套。
落地方案（用户拍板）：
  · 5 + 5 平分：长裙系 5（黑 + 酒红 / 藏蓝 / 墨绿 / 象牙白）、开叉系 5（同色组）；
  · 紫色星点袜用词库原生 `lavender glittery pantyhose`（不加新词条，重导出不会丢）；
  · 全部进 `formal`；鞋一律 `stiletto heels` + tag 里写黑，白裙也留黑鞋做对比。

⚠️ 为什么不用 `tools/build_outfit_library.py` 写盘：
   它的 `OUTFITS` 源表只有 110 套，磁盘 `presets/outfit_library.json` 有 167 套
   （11-14 之后靠 `save_library_outfit()` 追加的 38 套 nsfw + 6 套 ol_l1 丝绸系
   + 3 套旗袍等 57 套不在源表里）。**跑写盘版会静默抹掉那 57 套。**
   本脚本与 `seed_outfit_batch_20261114.py` 同一套路：只 import 源表的 `_level_of`
   复用档位派生，入库走 `save_library_outfit()`。

⚠️ 词库硬约束（校验会拦）：
   `cloth_mat` 没有 sequin、`cloth_state_sfw` 没有「高开叉」——面料星点与开叉
   只能写 tags；fields 只写 evening gown / stiletto heels / cloth_color / socks。

跑法：python tools/seed_star_dress_20261127.py [--check]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(PLUGIN, "tests"))
import _boot

S = _boot.load("anima_v4_store")
_R = _boot.load("anima_v4_rules")
import build_outfit_library as BUILD   # 同目录，复用 _level_of

# 面料星点 / 高开叉只能进 tags（词库无对应选项）
_STAR = "star-shaped sequins"
_SHEEN = "shimmering fabric"
_SLIT = "high slit"


def _tags(color_en, slit=False, socks=False):
    t = ["%s evening gown" % color_en, _STAR, _SHEEN]
    if slit:
        t.append(_SLIT)
    if socks:
        t.append("lavender glittery pantyhose")
    t.append("black stiletto heels")
    if not socks:
        t.append("bare legs")
    return t


def _set(oid, zh, color_en, cloth_color, note, slit=False, socks=False):
    fields = {"outfit": "evening gown", "shoes": "stiletto heels",
              "cloth_color": cloth_color}
    if socks:
        fields["socks"] = "lavender glittery pantyhose"
    return dict(id=oid, zh=zh, cat="formal", verified=True, note=note,
                tags=_tags(color_en, slit=slit, socks=socks), fields=fields)


_LONG_NOTE = "长礼服面料缀星点 + 黑细高跟，裸腿"
_SLIT_NOTE = "长礼服高开叉、面料缀星点 + 薰衣草紫星点连裤 + 黑细高跟"

OUTFITS = [
    # ── 长裙系（星点在礼服面料上，裸腿）────────────────────────────
    _set("fm_starcloth_black", "星点礼服 · 黑", "black", "black", _LONG_NOTE),
    _set("fm_starcloth_wine", "星点礼服 · 酒红", "wine red", "red",
         _LONG_NOTE),
    _set("fm_starcloth_navy", "星点礼服 · 藏蓝", "navy blue", "blue",
         _LONG_NOTE),
    _set("fm_starcloth_green", "星点礼服 · 墨绿", "dark green", "green",
         _LONG_NOTE),
    _set("fm_starcloth_ivory", "星点礼服 · 象牙白", "ivory", "white",
         _LONG_NOTE),

    # ── 开叉系（高开叉 + 紫星点连裤）────────────────────────────────
    _set("fm_starslit_black", "星点开叉 · 黑", "black", "black",
         _SLIT_NOTE, slit=True, socks=True),
    _set("fm_starslit_wine", "星点开叉 · 酒红", "wine red", "red",
         _SLIT_NOTE, slit=True, socks=True),
    _set("fm_starslit_navy", "星点开叉 · 藏蓝", "navy blue", "blue",
         _SLIT_NOTE, slit=True, socks=True),
    _set("fm_starslit_green", "星点开叉 · 墨绿", "dark green", "green",
         _SLIT_NOTE, slit=True, socks=True),
    _set("fm_starslit_ivory", "星点开叉 · 象牙白", "ivory", "white",
         _SLIT_NOTE, slit=True, socks=True),
]


def _opt_ok(key, val):
    _sec, fld = _R.field_by_key(key)
    if not fld:
        return False
    return val in [en for _zh, en in fld.get("opts", [])]


def validate():
    errs = []
    for o in OUTFITS:
        tags = o["tags"]
        if len(tags) < 3:
            errs.append("%s: tags < 3" % o["id"])
        for t in tags:
            if t != t.lower() or "," in t or len(t) > 80:
                errs.append("%s: tag 非法 %r" % (o["id"], t))
        if len(set(tags)) != len(tags):
            errs.append("%s: tags 有重复" % o["id"])
        for k, v in o["fields"].items():
            if not _opt_ok(k, v):
                errs.append("%s: fields.%s=%r 不在词库" % (o["id"], k, v))
    lib = S.library_payload()
    ids = {x["id"] for x in lib["outfits"]}
    dup = [o["id"] for o in OUTFITS if o["id"] in ids]
    if dup:
        errs.append("id 已存在（拒绝覆盖）：%s" % dup)
    if len(OUTFITS) != 10:
        errs.append("本批应为 10 套，实际 %d" % len(OUTFITS))
    return errs


def main(check_only=False):
    errs = validate()
    if errs:
        print("[fail] 校验未过：")
        for e in errs:
            print("  -", e)
        return 1
    lv = [(o["id"], BUILD._level_of(o)) for o in OUTFITS]
    print("[ok] 10 套：tags ≥3 且合法、fields 全在词库、id 不撞")
    print("     派生档位:", json.dumps(dict(lv), ensure_ascii=False))
    if check_only:
        return 0
    for o in OUTFITS:
        rec = dict(o)
        rec["level"] = BUILD._level_of(o)
        S.save_library_outfit(rec, new=False)
    lib = S.library_payload()
    print("[done] 入库后 %d 套 / %d 类；counts=%s"
          % (lib["count"], len(lib["categories"]),
             json.dumps(lib["counts"], ensure_ascii=False)))
    return 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv))
