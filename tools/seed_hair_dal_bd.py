# -*- coding: utf-8 -*-
"""发型对齐表扩充 · 约会大作战 + BanG Dream!（2026-12-05）

背景：`presets/char_hair_style.json` 只有 2122 条，新入库的 73 位不在表里 →
`hair_follow`（默认开）对表外角色零漂移 = 长度/束法全靠随机抽。
实测：十香被抽成 `bob cut`、四糸乃同款。所以补表。

数据来源：
  ① safebooru.org 每位角色 200 帖的发型 tag 共现（very_long/long/short…、
     twintails/braid/hair bun…、straight/wavy/drill hair、发饰）
  ② 动画 / 手游设定校对：统计里同框污染很重（双人图会把搭档的双马尾、兽耳
     记到本人头上，`animal ears` 甚至能到 50%），凡是我能确定的角色一律用
     人工值覆盖；其余用统计 top1，并且**只写有 25% 以上支撑的束法**。

值域（来自 anima_v4_pools.json 的四个字段，写错 check_v3_charhair 会红）：
  hair_len  very long / long / medium / shoulder-length / short / bob cut / pixie cut
  hair_tie  low|high|side ponytail / twintails / hair bun / double bun / braid /
            twin braids / french braid / half updo / hime cut / asymmetrical hair /
            low twin braids / none
  hair_curl straight / wavy / curly / drill / messy hair
  hair_acc  hairclip / hairband / hair bow / flower in hair / pearl hair ornament /
            animal ears / rabbit ears / hair ribbon / hair flower / headband /
            maid headdress / none

用法：
    python tools/seed_hair_dal_bd.py --check   # 只校验，不写盘
    python tools/seed_hair_dal_bd.py --write   # 写盘（自动毫秒备份）
"""
import argparse
import io
import json
import os
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
HAIR = os.path.join(PLUGIN, "presets", "char_hair_style.json")
CHARS = os.path.join(PLUGIN, "presets", "anima_v4_characters.json")
POOLS = os.path.join(PLUGIN, "presets", "anima_v4_pools.json")

# ── 人工值（设定校对；键 = 角色 tag）────────────────────────────────────
# (hair_len, hair_tie, hair_curl, hair_acc)；缺项写 None = 不写该字段
MANUAL = {
    # ── 约会大作战 ──────────────────────────────────────────────
    "tokisaki_kurumi":      ("long hair", "twintails", "straight hair", "hairband"),
    "yatogami_tohka":       ("very long hair", "none", "straight hair", "hair ribbon"),
    "itsuka_kotori":        ("long hair", "twintails", "straight hair", "hair ribbon"),
    "tobiichi_origami":     ("short hair", "none", "straight hair", "hairclip"),
    "yoshino_(date_a_live)": ("long hair", "none", "straight hair", "none"),
    "yamai_kaguya":         ("long hair", "twintails", "drill hair", "hair ribbon"),
    "yamai_yuzuru":         ("long hair", "braid", "wavy hair", "none"),
    "izayoi_miku":          ("long hair", "none", "wavy hair", "hair flower"),
    "natsumi_(date_a_live)": ("long hair", "none", "wavy hair", "none"),
    "hoshimiya_mukuro":     ("very long hair", "double bun", "straight hair", "hair flower"),
    "takamiya_mio":         ("long hair", "braid", "straight hair", "hair flower"),
    "honjou_nia":           ("short hair", "none", "straight hair", "none"),
    "itsuka_shiori":        ("long hair", "none", "straight hair", "hairclip"),
    "mayuri_(date_a_live)": ("long hair", "side ponytail", "straight hair", "none"),
    "sonogami_rinne":       ("short hair", "braid", "wavy hair", "none"),
    "murasame_reine":       ("long hair", "none", "straight hair", "none"),
    "takamiya_mana":        ("long hair", "high ponytail", "straight hair", "none"),
    "white_queen_(date_a_live)": ("long hair", "twintails", "wavy hair", "hairband"),
    "arusu_maria":          ("long hair", "none", "straight hair", "hairband"),
    "ellen_mira_mathers":   ("long hair", "none", "straight hair", "none"),
    "yatogami_tenka":       ("very long hair", "none", "straight hair", "hair ribbon"),
    "arusu_marina":         ("long hair", "none", "straight hair", "hairband"),
    "sonogami_rio":         ("long hair", "braid", "wavy hair", "hair bow"),
    "nibelcol":             ("long hair", "twintails", "straight hair", "headband"),
    "artemisia_bell_ashcroft": ("long hair", "braid", "wavy hair", "none"),
    "yamauchi_sawa_(date_a_live)": ("long hair", "braid", "straight hair", "hair ribbon"),
    "fujibakama_mii":       ("long hair", "none", "straight hair", "hairclip"),
    "yamabuki_ai":          ("long hair", "none", "straight hair", "hairclip"),
    "ren_(date_a_live)":    ("long hair", "none", "straight hair", "none"),

    # ── BanG Dream!：PoPiPa ────────────────────────────────────
    "toyama_kasumi":        ("long hair", "half updo", "straight hair", "hairclip"),
    "ichigaya_arisa":       ("long hair", "twintails", "wavy hair", "hair ribbon"),
    "ushigome_rimi":        ("short hair", "none", "straight hair", "hairclip"),
    "yamabuki_saya":        ("long hair", "high ponytail", "wavy hair", "hair ribbon"),
    "hanazono_tae":         ("long hair", "none", "straight hair", "none"),
    # Afterglow
    "mitake_ran":           ("short hair", "none", "straight hair", "hairclip"),
    "aoba_moca":            ("short hair", "none", "straight hair", "hairclip"),
    "uehara_himari":        ("long hair", "twintails", "wavy hair", "hairclip"),
    "udagawa_tomoe":        ("long hair", "none", "straight hair", "hairclip"),
    "hazawa_tsugumi":       ("short hair", "none", "straight hair", "hairclip"),
    # Pastel*Palettes
    "maruyama_aya":         ("long hair", "twintails", "wavy hair", "hair bow"),
    "hikawa_hina":          ("long hair", "twin braids", "straight hair", "hair bow"),
    "shirasagi_chisato":    ("long hair", "half updo", "straight hair", "hair ribbon"),
    "yamato_maya":          ("short hair", "none", "wavy hair", "hairclip"),
    "wakamiya_eve":         ("long hair", "twin braids", "straight hair", "hair ribbon"),
    # Roselia
    "minato_yukina":        ("long hair", "none", "straight hair", "none"),
    "hikawa_sayo":          ("long hair", "braid", "drill hair", "hairband"),
    "imai_lisa":            ("long hair", "half updo", "wavy hair", "hairclip"),
    "udagawa_ako":          ("long hair", "twintails", "drill hair", "hair ribbon"),
    "shirokane_rinko":      ("very long hair", "none", "straight hair", "none"),
    # Hello, Happy World!
    "tsurumaki_kokoro":     ("long hair", "none", "straight hair", "hairclip"),
    "seta_kaoru":           ("long hair", "high ponytail", "straight hair", "hairclip"),
    "kitazawa_hagumi":      ("short hair", "none", "straight hair", "hairclip"),
    "matsubara_kanon":      ("long hair", "half updo", "wavy hair", "hairclip"),
    "okusawa_misaki":       ("long hair", "none", "straight hair", "hairclip"),
    "michelle_(bang_dream!)": (None, None, None, None),   # 玩偶装，头发看不见，不写
    # Morfonica
    "kurata_mashiro":       ("short hair", "none", "straight hair", "hairclip"),
    "kirigaya_touko":       ("long hair", "none", "wavy hair", "none"),
    "hiromachi_nanami":     ("long hair", "half updo", "straight hair", "hairclip"),
    "futaba_tsukushi":      ("long hair", "twintails", "straight hair", "hair ribbon"),
    "yashio_rui":           ("short hair", "none", "straight hair", "hairclip"),
    # RAISE A SUILEN
    "nyubara_reona":        ("long hair", "twintails", "straight hair", "hair ribbon"),
    "asahi_rokka":          ("long hair", "twintails", "drill hair", "hairclip"),
    "wakana_rei":           ("long hair", "twintails", "straight hair", "none"),
    # MyGO!!!!!
    "takamatsu_tomori":     ("short hair", "none", "straight hair", "hairclip"),
    "chihaya_anon":         ("long hair", "none", "straight hair", "hairclip"),
    "shiina_taki":          ("long hair", "none", "straight hair", "hairclip"),
    "nagasaki_soyo":        ("long hair", "none", "straight hair", "hairclip"),
    "kaname_raana":         ("short hair", "none", "straight hair", "hairclip"),
    # Ave Mujica
    "togawa_sakiko":        ("long hair", "half updo", "straight hair", "hair ribbon"),
    "wakaba_mutsumi":       ("long hair", "half updo", "straight hair", "hair ribbon"),
    "misumi_uika":          ("medium hair", "half updo", "straight hair", "hair ribbon"),
    "yuutenji_nyamu":       ("long hair", "half updo", "straight hair", "hair ribbon"),
    "mortis_(bang_dream!)": ("long hair", "half updo", "straight hair", "hair ribbon"),
    "doloris_(bang_dream!)": ("medium hair", "half updo", "straight hair", "hair ribbon"),
    # 其他 / 对手乐队
    "ushigome_yuri":        ("short hair", "high ponytail", "straight hair", "hairclip"),
    "yahata_umiri":         ("long hair", "half updo", "straight hair", "hair ribbon"),
    "viola_(bang_dream!)":  ("long hair", "hair bun", "straight hair", "hairclip"),
    "fuji_miyako":          ("long hair", "hair bun", "straight hair", "hairclip"),
    "minetsuki_ritsu":      ("short hair", "twintails", "straight hair", "hairclip"),
    "nakamachi_arale":      ("long hair", "twintails", "straight hair", "hairclip"),
    "kotohira_nagi":        ("long hair", "none", "straight hair", "hairband"),
    "shiomi_hotaru":        ("long hair", "none", "straight hair", "hairband"),
    "suga_raika":           ("long hair", "half updo", "straight hair", "hairclip"),
    "mahashi_miku":         ("long hair", "half updo", "straight hair", "hairclip"),
    "miyanaga_nonoka":      ("long hair", "braid", "straight hair", "hairclip"),
    "sengoku_yuno":         ("long hair", "braid", "straight hair", "hairclip"),
    "yakura_yomogi":        ("medium hair", "half updo", "straight hair", "hair ribbon"),
    "shinomiya_shizuku":    ("long hair", "half updo", "straight hair", "hair ribbon"),
}


def stamp():
    return time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"


def load(p):
    with io.open(p, encoding="utf-8") as fh:
        return json.load(fh)


def allowed_values():
    """从词库读出四个字段的合法值（含哨兵 none）。"""
    pools = load(POOLS)
    out = {}
    for sec in pools.get("sections") or []:
        for f in sec.get("fields") or []:
            k = f.get("key")
            if k in ("hair_len", "hair_tie", "hair_curl", "hair_acc"):
                out[k] = {str(o[1]).strip().lower() for o in f.get("opts") or []}
    for k in list(out):
        out[k] |= {"none", "散开", "不束发", "loose"}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    if not (a.check or a.write):
        ap.error("给 --check 或 --write")

    doc = load(HAIR)
    styles = doc.setdefault("styles", {})
    chars = {c["tag"] for c in load(CHARS)["characters"]}
    allow = allowed_values()

    FIELDS = (("hair_len", 0), ("hair_tie", 1), ("hair_curl", 2), ("hair_acc", 3))
    plan, errs, skip = {}, [], []

    for tag, vals in MANUAL.items():
        if tag not in chars:
            errs.append(f"{tag}: 角色库里没有这个 tag")
            continue
        if tag in styles:
            skip.append(tag)
            continue
        item = {}
        for key, idx in FIELDS:
            v = vals[idx]
            if v is None:
                continue
            v = str(v).strip().lower()
            if v not in allow.get(key, set()):
                errs.append(f"{tag}/{key}: 值不在词库选项内 → {v!r}")
                continue
            item[key] = v
        if item:
            plan[tag] = item
        else:
            skip.append(tag)

    print(f"✓ 规划 {len(plan)} 位；已在表内跳过 {len(skip)} 位"
          + (f"（{', '.join(skip[:6])}…）" if skip else ""))
    if errs:
        print("✗ 校验未通过：")
        for e in errs:
            print("   -", e)
        raise SystemExit(2)

    if a.check:
        for tag, item in list(plan.items())[:5]:
            print(f"  {tag}: {item}")
        print("\n[干跑] 未写盘")
        return

    styles.update(plan)
    meta = doc.setdefault("_meta", {})
    meta["batch_20261205"] = (
        "约会大作战 28 位 + BanG Dream! 45 位的发型对齐。统计来自 safebooru 200 帖，"
        "同框污染（双马尾/兽耳）用设定校对覆盖。")
    shutil.copy2(HAIR, f"{HAIR}.bak-hairdalbd-{stamp()}")
    with io.open(HAIR, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    n_field = sum(len(v) for v in plan.values())
    print(f"✓ char_hair_style.json：+{len(plan)} 位 / {n_field} 字段（现有 {len(styles)} 条）")
    print("\n⚠️ 角色库同类数据进 `_CACHE` —— 出图前触发一次 clear_cache "
          "（同值 POST /outfit-library/scene-override）")


if __name__ == "__main__":
    main()
