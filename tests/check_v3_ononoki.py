# -*- coding: utf-8 -*-
"""斧乃木余接内置人物卡与可选 worn/tail_add 运行时基线。

钉死六件事：
  ① 两套官方服装的固定特征/发型/别名/缩略图完整，且 manual 源表与合并结果一致
  ② 旧自定义 tag、旧短别名与旧完整角色串仍解析到新内置 trigger（兼容旧工作流）
  ③ char_feat_runtime 只在真实衣帽字段命中时叠帽顶；场景散文不误触发
  ④ 经典造型与街头造型经过真实 draw 后，造型关键词和全身构图均正确落盘
  ⑤ 街头造型的橙色布偶确实从发顶替换为帽顶的单一第二层，而不是只存在数据里
  ⑥ 不命中 worn/tail_add 的既有角色原样返回（零漂移）

跑法：python tests/check_v3_ononoki.py
"""
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import _boot  # noqa: E402

R = _boot.load("anima_v4_rules")
_boot.isolate_outfit_library(R)

FAILS = []
TAG = "ononoki_yotsugi"
ROLE = "ononoki yotsugi, monogatari (series)"
OLDS = [
    TAG,
    "user_ononoki_yotsugi",
    "user_ononoki_yotsugi_nade",
    "ononoki yotsugi, nademonogatari, monogatari (series)",
    ROLE,
]
HEAD_ON_HEAD = "(coral orange cloth head ornament on top of head:1.4)"
HEAD_ON_HAT = "(single coral orange cloth head ornament on top of hat:1.4)"
TAIL = ["(headroom:1.35)", "(negative space:1.3)", "(uncropped:1.3)",
        "full body", "standing", "looking at viewer"]


def ck(name, cond, note=""):
    if cond:
        print(f"  [OK] {name}")
    else:
        print(f"  [X ] {name}  {note}")
        FAILS.append(name)


def load(rel):
    with io.open(os.path.join(PLUGIN, rel), encoding="utf-8") as fh:
        return json.load(fh)


def draw(role, seed=47):
    return R.draw(level="sfw", seed=seed, force_role=role,
                  hair_follow=True, appearance_follow=True, scene_pick=False)


def main():
    chars = load("presets/anima_v4_characters.json")
    manual = load("tools/manual_characters.json")
    feats = load("presets/char_feat.json")
    outfits = load("presets/character_outfits.json")
    hair = load("presets/char_hair_style.json")
    aliases = load("presets/char_aliases.json")["aliases"]

    print("── ① 数据完整性 ──")
    got = [c for c in chars["characters"] if c.get("tag") == TAG]
    ck("内置角色仅一条 canonical 记录", len(got) == 1, str(len(got)))
    char = got[0] if got else {}
    ck("角色基础字段正确",
       char.get("trigger") == ROLE and char.get("zh") == "斧乃木余接"
       and char.get("hair") == "aqua" and char.get("eyes") == "green"
       and char.get("src") == "manual" and char.get("thumb") == TAG,
       str(char))
    ck("manual 源表与合并结果一致",
       any(c == char for c in manual["characters"]), "manual 缺同记录")
    mong = next((w for w in chars["works"] if w.get("en") == "monogatari (series)"), {})
    real_count = sum(1 for c in chars["characters"] if c.get("work") == "monogatari (series)")
    ck("作品计数与实际条数一致", mong.get("count") == real_count, f"{mong.get('count')} != {real_count}")
    thumb = os.path.join(PLUGIN, "presets", "thumbs", TAG + ".webp")
    ck("内置缩略图存在且为 WEBP", os.path.isfile(thumb)
       and open(thumb, "rb").read(12)[:4] == b"RIFF", thumb)
    rec = feats["feats"].get(TAG) or {}
    ck("特征表条目存在且走 body 通道", rec.get("body") is True)
    ck("特征表保留官方布偶、尖耳、短眉等固定特征",
       rec.get("extras") == [
           HEAD_ON_HEAD,
           "two googly eyes on head ornament",
           "two upright rabbit-ear cloth flaps on head ornament",
           "thick eyebrows", "hikimayu", "pointy ears", "short eyebrows", "petite"],
       str(rec.get("extras")))
    ck("特征表保留四项戴帽替换与六项尾词",
       sorted((rec.get("worn") or {}).keys()) == ["beanie", "beret", "cap", "hat"]
       and all((v.get("replace") or {}).get(HEAD_ON_HEAD) == HEAD_ON_HAT
               for v in (rec.get("worn") or {}).values())
       and rec.get("tail_add") == TAIL, str(rec.get("worn") or list(rec)))
    slot = outfits["outfits"].get(TAG) or {}
    olist = slot.get("list") or []
    byid = {x.get("id"): x for x in olist}
    ck("两套官方服装、默认不锁定", slot.get("enabled") == ""
       and set(byid) == {"classic_dress", "nademonogatari_street"}, str(list(byid)))
    ck("两套均为 official + verified", all(x.get("official") is True and x.get("verified") is True
                                            for x in olist))
    ck("经典 9 项服装锚点保留", byid.get("classic_dress", {}).get("tags") == [
        "white collar", "star (symbol)", "orange dress", "frilled dress", "petticoat",
        "puffy short sleeves", "striped thighhighs", "aqua thighhighs", "yellow boots"])
    ck("街头 26 项服装锚点保留（含独立黄帽与素白 T）",
       byid.get("nademonogatari_street", {}).get("tags") == [
           "(short hair:1.3)", "short bob cut", "spiky hair ends", "messy hair", "hair_down",
           "choppy bangs", "hair between eyes", "yellow beanie", "ribbed knit beanie",
           "letterman jacket", "aqua jacket", "cream sleeves",
           "(single small yellow star patch on left chest:1.2)", "brown ribbed trim", "striped trim",
           "(plain solid white t-shirt:1.3)", "(blank white shirt:1.15)", "salmon pink pants",
           "loose pants", "yellow boots", "full body", "standing", "looking at viewer",
           "quiet autumn city sidewalk", "warm morning sunlight", "soft bokeh"])
    ck("默认发型为经典齐肩双马尾", hair["styles"].get(TAG) == {
        "hair_len": "shoulder-length hair", "hair_tie": "twintails",
        "hair_curl": "straight hair", "hair_acc": "none"})

    print("── ② 新 tag 与旧引用解析 ──")
    for old in OLDS:
        ck(f"expand_roles({old!r}) → 新 trigger", R.expand_roles([old]) == [ROLE],
           str(R.expand_roles([old])))
    ck("旧自定义 tag、旧短别名与旧完整串均指向 canonical",
       all(aliases.get(k) == TAG for k in OLDS[1:4]), str({k: aliases.get(k) for k in OLDS[1:4]}))
    ck("char_by_trigger 命中内置记录", (R.char_by_trigger().get(ROLE) or {}).get("tag") == TAG)

    print("── ③ worn / tail_add 单元行为 ──")
    base = list(R.char_feat_for(ROLE, 47)[0])
    plain = R.char_feat_runtime(ROLE, base, {})
    ck("无帽：保留发顶词并追加完整 tail_add", plain == base + TAIL, str(plain))
    moved = R.char_feat_runtime(ROLE, base, {"_outfit_tags": "yellow beanie, mint jacket"})
    ck("beanie：发顶短语替换为单只帽顶短语", HEAD_ON_HAT in moved and HEAD_ON_HEAD not in moved
       and moved.count(HEAD_ON_HAT) == 1, str(moved))
    ck("四类帽子 token（beanie/hat/beret/cap）都可触发",
       all(R.char_feat_runtime(ROLE, base, {"accessory": t}) == moved
           for t in ("beanie", "hat", "beret", "cap")))
    ck("只看衣帽字段：自由场景/散文不误触发",
       R.char_feat_runtime(ROLE, base, {"_scene_nl": "a hat shop that smells of berries",
                                        "n_scene": "hat scene"}) == plain)
    ck("整词边界：that / escape 不触发 hat / cap",
       R.char_feat_runtime(ROLE, base, {"_outfit_tags": "that dress, escape path"}) == plain)
    ck("重复调用幂等、不重复叠加", R.char_feat_runtime(ROLE, moved, {"_outfit_tags": "yellow beanie"}) == moved)
    unknown = ["just a tag"]
    ck("不命中角色时原样返回（零漂移）",
       R.char_feat_runtime("saber, fate (series)", unknown, {"_outfit_tags": "hat"}) == unknown)
    ck("命中角色时保留其它特征的原始顺序，只替换指定短语并补 tail",
       R.char_feat_runtime(ROLE, unknown, {"_outfit_tags": "hat"}) == unknown + TAIL)
    ck("extras 为空时也能独立追加 tail（不影响其他角色）",
       R.char_feat_runtime("saber, fate (series)", [], {"_outfit_tags": "hat"}) == [])

    print("── ④ 经典造型真实 draw ──")
    # 默认不锁定服装；仅在临时副本中显式启用经典，验证该预设本身的完整提示词。
    unlocked = draw(TAG, 47)
    ck("默认不锁定：实际抽卡不强制套用经典服装",
       "orange dress" not in unlocked["text"] and "classic_dress" not in unlocked["text"],
       unlocked["text"])
    orig_path = R._OUTFIT_PATH
    fd, tmp_path = tempfile.mkstemp(prefix="ononoki-classic-", suffix=".json")
    os.close(fd)
    try:
        data = load("presets/character_outfits.json")
        data["outfits"][TAG]["enabled"] = "classic_dress"
        with io.open(tmp_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False)
        R._OUTFIT_PATH = tmp_path
        R.clear_cache()
        classic = draw(TAG, 47)
    finally:
        R._OUTFIT_PATH = orig_path
        R.clear_cache()
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    txt = classic["text"]
    ck("经典：全身、双高马尾、单人经典橙裙及橙头饰均落盘",
       classic["state"].get("role") == ROLE
       and all(k in txt for k in [
           "ononoki yotsugi", "aqua hair", "green eyes", "shoulder-length hair", "twintails",
           "parted bangs", "expressionless", "white collar", "star (symbol)", "orange dress",
           "yellow boots", HEAD_ON_HEAD, "full body", "standing", "looking at viewer"]), txt)
    ck("经典：未戴帽时不出现帽顶替换、针织帽或黑贝雷",
       HEAD_ON_HAT not in txt and "yellow beanie" not in txt and "black beret" not in txt, txt)
    ck("经典：tail_add 只追加一次", all(txt.count(t) == 1 for t in TAIL), txt)

    print("── ⑤ 街头造型真实 draw（临时副本切换，不改库）──")
    orig_path = R._OUTFIT_PATH
    fd, tmp_path = tempfile.mkstemp(prefix="ononoki-street-", suffix=".json")
    os.close(fd)
    try:
        data = load("presets/character_outfits.json")
        data["outfits"][TAG]["enabled"] = "nademonogatari_street"
        with io.open(tmp_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False)
        R._OUTFIT_PATH = tmp_path
        R.clear_cache()
        street = draw(TAG, 47)
        st = street["text"]
        # force_role 在清缓存后依然接受旧 tag，检查别名与真实 draw 一起生效。
        street_old = draw("user_ononoki_yotsugi_nade", 47)
    finally:
        R._OUTFIT_PATH = orig_path
        R.clear_cache()
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    ck("街头：短发 bob、芥末黄罗纹帽、薄荷夹克奶油袖、素白 T、鲑鱼粉裤、黄靴",
       all(k in st for k in [
           "short hair", "short bob cut", "spiky hair ends", "messy hair", "yellow beanie",
           "ribbed knit beanie", "letterman jacket", "aqua jacket", "cream sleeves",
           "(plain solid white t-shirt:1.3)", "(blank white shirt:1.15)", "salmon pink pants",
           "yellow boots", "quiet autumn city sidewalk", "warm morning sunlight"]), st)
    ck("街头：橙布偶作为独立第二层位于帽顶（单只，不在发顶）",
       st.count(HEAD_ON_HAT) == 1 and HEAD_ON_HEAD not in st
       and "two googly eyes on head ornament" in st
       and "two upright rabbit-ear cloth flaps on head ornament" in st, st)
    ck("街头：不再输出经典双马尾或独立黑贝雷",
       "twintails" not in st and "black beret" not in st, st)
    ck("街头：仍是全身构图，tail_add 不重复", all(st.count(t) == 1 for t in TAIL), st)
    ck("旧短别名真实 draw 同样生效且正文一致",
       street_old["state"].get("role") == ROLE and street_old["text"] == st)

    print("── ⑥ 关闭外貌对齐时不会叠加本卡特征 ──")
    off = R.draw(level="sfw", seed=47, force_role=TAG, hair_follow=False,
                 appearance_follow=False, scene_pick=False)
    ck("appearance_follow=False：不注入 _char_feat / 头部布偶", "_char_feat" not in off["state"]
       and "coral orange cloth head ornament" not in off["text"], off["text"])

    print()
    if FAILS:
        print(f"[check_v3_ononoki] 失败 {len(FAILS)} 项：{FAILS}")
        return 1
    print("[check_v3_ononoki] 通过：数据 / 别名 / worn 运行时 / 两套 draw / 零漂移全部符合预期")
    return 0


if __name__ == "__main__":
    sys.exit(main())
