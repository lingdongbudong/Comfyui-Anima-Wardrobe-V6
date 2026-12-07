# -*- coding: utf-8 -*-
"""v6.33.0 · 地点锁 + 强制纯白背景 基线（用户 2026-11-28）

钉死这些事：
  ① 关闭态零漂移：`force_white_bg=False` 且没有地点锁时，正文与 v6.32.0 一致
     （同一 seed 抽两次逐字节相同；且不带任何白背景 / 地点残留）
  ② 白背景：六个环境字段全清、场景补充标签清空、场景句被换成白棚描述、
     成品里出现 `white background` 与 `simple background`
  ③ 白背景优先级最高：即便 place / prop 被权重顶到 3.0（必现），也照样被清掉，
     并在 state 里记账（`_white_bg_overrode`）
  ④ 地点锁：`options.place` 只有一个 3.0 时，`pinned_place()` 认它；
     其余地点权重 0 → 成品里不会出现别的地点
  ⑤ 地点锁 × 随机场景池：锁 street 后候选池里不再有 beach / classroom 之类
  ⑥ 地点锁 × 显式场景：显式套用的 manual 条目**不被收窄**（显式 > 收窄）
  ⑦ 参考图姿势：3 条存在、manual_only、white_bg、主题为「姿势·参考图」，
     套用后自动纯白背景 + 服装/人物字段仍在（没把人物一起清掉）
  ⑧ 节点契约：`force_white_bg` 在 optional 末尾（老工作流不带这个键也不能炸）

跑法：python tests/check_v3_whitebg_place.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import _boot  # noqa: E402

R = _boot.load("anima_v4_rules")
_boot.isolate_outfit_library(R)

FAILS = []


def ck(cond, msg, detail=""):
    if not cond:
        FAILS.append(msg + ((" | " + str(detail)) if detail else ""))


def draw(**kw):
    kw.setdefault("level", "sfw")
    kw.setdefault("seed", 12345)
    return R.draw(**kw)


def weights_with_options(**opts):
    w = R.empty_weights()
    w["options"] = opts
    return w


def pin_weights(place, others_zero=True):
    """模拟面板选地点：该地点 3.0，其余地点 0。"""
    bag = {}
    for zh, en in R.place_options():
        bag[str(en).strip().lower()] = 0.0
    bag[str(place).strip().lower()] = 3.0
    w = R.empty_weights()
    w["options"]["place"] = bag
    return w


REF_IDS = ["sc_pose_ref_front", "sc_pose_ref_side", "sc_pose_ref_back"]


def main():
    # ── ① 关闭态零漂移 ────────────────────────────────────────────
    a = draw()
    b = draw(force_white_bg=False)
    ck(a["text"] == b["text"], "① 关闭态应与不传参逐字节一致")
    ck("white background" not in a["text"], "① 关闭态不该出现 white background")
    ck(not a["state"].get("_white_bg"), "① 关闭态不该打白背景标记")

    # ── ② 白背景：环境全清 + 白棚句 + 两个标签 ──────────────────────
    # 先随机抽一条 SFW 场景（用显式场景，才有 place/prop/场景句可清）
    sfw_scene = next(s["id"] for s in R.scenes_data()["scenes"]
                     if s.get("group") == "sfw" and not s.get("manual_only")
                     and (s.get("tags") or {}).get("place")
                     and (s.get("tags") or {}).get("prop"))
    w = R.empty_weights()
    w["fields"]["n_canon"] = 3.0
    w["options"]["n_canon"] = {sfw_scene: 3.0}
    base = draw(weights=w)
    ck(bool(base["state"].get("place")), "② 前提：默认应带上场景的 place",
       base["state"].get("place"))

    wb = draw(weights=w, force_white_bg=True)
    st = wb["state"]
    ck(st.get("_white_bg") is True, "② 白背景标记没打上")
    for k in R.ENV_FIELD_KEYS:
        ck(not st.get(k), f"② 白背景应清空环境字段 {k}", st.get(k))
    ck(not st.get("n_extra"), "② 白背景应清空场景补充标签 n_extra", st.get("n_extra"))
    ck(st.get("_scene_nl") == R.WHITE_BG_NL, "② 场景句应换成白棚描述",
       str(st.get("_scene_nl"))[:60])
    ck("white background" in wb["text"], "② 成品缺 white background")
    ck("simple background" in wb["text"], "② 成品缺 simple background")
    # 人物与服装不能被一起清掉
    ck(bool(st.get("role")), "② 白背景不该清掉角色")
    ck(bool(st.get("outfit") or st.get("top")), "② 白背景不该清掉服装")

    # ── ③ 优先级最高：权重 3.0 的地点/道具照样让路 ──────────────────
    w3 = R.empty_weights()
    place_en = R.place_options()[0][1]
    w3["options"]["place"] = {str(place_en).lower(): 3.0}
    w3["fields"]["place"] = 3.0
    w3["options"]["n_canon"] = {sfw_scene: 3.0}
    w3["fields"]["n_canon"] = 3.0
    r3 = draw(weights=w3, force_white_bg=True)
    ck(not r3["state"].get("place"), "③ 权重 3.0 的地点也应被白背景清掉",
       r3["state"].get("place"))
    ck(bool(r3["state"].get("_white_bg_overrode")),
       "③ 被白背景作废的必现项应记账（报告要能说清）")

    # ── ④ 地点锁：pinned_place + 成品只有一个地点 ────────────────────
    w4 = pin_weights("street")
    ck(R.pinned_place(w4) == "street", "④ pinned_place 应认出唯一 3.0",
       R.pinned_place(w4))
    r4 = draw(weights=w4, scene_pick=True)
    ck(str(r4["state"].get("place") or "") == "street",
       "④ 锁了 street 就该出 street", r4["state"].get("place"))
    # 锁 hotel room 这类不会与 street 混淆的地点，验证别的地点一个都不出现
    for other in ("beach", "classroom", "ruins"):
        ck(other not in r4["text"], f"④ 正文不该出现其它地点 {other}")
    # 两个 3.0 = 无效（宁可不干预，也不猜）
    w4b = R.empty_weights()
    w4b["options"]["place"] = {"street": 3.0, "beach": 3.0}
    ck(R.pinned_place(w4b) == "", "④ 多个 3.0 应视为无效地点锁")

    # ── ⑤ 随机场景池按地点收窄 ──────────────────────────────────────
    pool = [(s.get("zh") or s["id"], s["id"], int(s.get("level", 0)))
            for s in R.scenes_data()["scenes"]
            if int(s.get("level", 0)) <= 0 and not s.get("manual_only")]
    wide = R._canon_pool_for_draw(pool, 0, R.empty_weights())
    narrow = R._canon_pool_for_draw(pool, 0, pin_weights("street"))
    ck(len(wide) > len(narrow), "⑤ 锁地点后候选池应收窄",
       f"{len(wide)} → {len(narrow)}")
    bad = [it for it in narrow
           if (R.scene_place(it[1]) or "") not in ("", "street")]
    ck(not bad, "⑤ 收窄后不该残留别的地点场景", bad[:3])
    ck(narrow, "⑤ 收窄后不该筛成空池")

    # ── ⑥ 显式场景不被收窄（显式 > 收窄）────────────────────────────
    other = next(s["id"] for s in R.scenes_data()["scenes"]
                 if s.get("group") == "sfw" and not s.get("manual_only")
                 and R.scene_place(s["id"]) not in ("", "street"))
    w6 = pin_weights("street")
    w6["options"]["n_canon"] = {other: 3.0}
    w6["fields"]["n_canon"] = 3.0
    explicit = R._canon_pool_for_draw(pool, 0, w6)
    ck(any(it[1] == other for it in explicit),
       "⑥ 显式套用的场景必须留在候选池（哪怕地点不同）")
    ck(not any(it[1] == other
               for it in R._canon_pool_for_draw(pool, 0, pin_weights("street"))),
       "⑥ 非显式的异地点场景仍应被收窄掉")

    # ── ⑦ 参考图姿势 3 条 ───────────────────────────────────────────
    idx = R.scene_index()
    for sid in REF_IDS:
        sc = idx.get(sid)
        ck(sc is not None, f"⑦ 缺场景 {sid}")
        if not sc:
            continue
        ck(sc.get("white_bg") is True, f"⑦ {sid} 应带 white_bg")
        ck(sc.get("manual_only") is True, f"⑦ {sid} 必须 manual_only（不进随机池）")
        ck(sc.get("theme") == "姿势·参考图", f"⑦ {sid} 主题不对", sc.get("theme"))
        ck(int(sc.get("level", 9)) == 0, f"⑦ {sid} 应为 L0")
        ck(R.scene_aspect(sid) == "portrait", f"⑦ {sid} 应联动 3:4 竖幅",
           R.scene_aspect(sid))
        ck(R.scene_place(sid) == "", f"⑦ {sid} 不该写死地点")
    # 套用正面那条 → 自动白背景，人物/服装仍在
    w7 = R.empty_weights()
    w7["fields"]["n_canon"] = 3.0
    w7["options"]["n_canon"] = {"sc_pose_ref_front": 3.0}
    r7 = draw(weights=w7)
    s7 = r7["state"]
    ck(s7.get("_white_bg") is True, "⑦ 套用参考图姿势应自动白背景")
    ck(s7.get("n_canon") == "sc_pose_ref_front", "⑦ 场景没套上")
    ck(not s7.get("place") and not s7.get("prop"), "⑦ 参考图姿势不该有地点/道具")
    ck("white background" in r7["text"], "⑦ 正文缺 white background")
    ck(bool(s7.get("pose_base")) and s7.get("pose_base") == "standing",
       "⑦ 姿势应为站立", s7.get("pose_base"))
    # 作者手写的 extra 里的**体式**标签必须留下（白背景只剔环境词）
    ck("arms at sides" in str(s7.get("n_extra") or ""),
       "⑦ 白底不该把 extra 里的体式标签一起清掉", s7.get("n_extra"))
    ck("white background" in str(s7.get("n_extra") or ""),
       "⑦ 作者写的 white background 应留在 n_extra 里（或由 tail 补齐）",
       s7.get("n_extra"))
    # 侧面那条要留下 profile
    w7b = R.empty_weights()
    w7b["fields"]["n_canon"] = 3.0
    w7b["options"]["n_canon"] = {"sc_pose_ref_side": 3.0}
    r7b = draw(weights=w7b)
    ck("profile" in str(r7b["state"].get("n_extra") or ""),
       "⑦ 侧面那条的 profile 不该被清掉", r7b["state"].get("n_extra"))
    ck(str(r7b["state"].get("viewpoint") or "") == "from side",
       "⑦ 侧面那条应写 from side", r7b["state"].get("viewpoint"))

    # ── ⑧ 节点契约：控件在 optional 末尾 ────────────────────────────
    import io
    nodes_src = io.open(os.path.join(_boot.PLUGIN_DIR, "nodes.py"),
                        encoding="utf-8").read()
    ck('"force_white_bg": ("BOOLEAN", {"default": False})' in nodes_src,
       "⑧ 缺 force_white_bg 控件")
    i1 = nodes_src.find('"pick_pool_ids": ("STRING"')
    i2 = nodes_src.find('"force_white_bg": ("BOOLEAN"')
    ck(i1 > 0 and i2 > i1, "⑧ force_white_bg 必须追加在 pick_pool_ids 之后")
    if i1 > 0 and i2 > i1:
        seg = nodes_src[i1:i2]
        ck(seg.count('": (') <= 1, "⑧ 两者之间不该再夹别的控件",
           seg.count('": ('))
    ck("wbg:" in nodes_src, "⑧ IS_CHANGED 指纹缺 wbg")

    # ── ⑨ APPEAR 覆写表（v6.33.0 真机抓到的事）──────────────────────
    # 源 HTML 的 APPEAR 表里 `toyama kasumi` 是 black hair / red eyes（错），
    # 优先级高于角色库 → 出图黑发红瞳。覆写表必须压过它。
    ovr = R.appear_overrides()
    ck(ovr, "⑨ 覆写表没加载")
    a1 = R.appearance_for("toyama kasumi, bang dream!")
    ck(a1.get("hair") == "brown hair" and a1.get("eyes") == "violet eyes",
       "⑨ 户山香澄应被覆写成棕发紫瞳（APPEAR 原值是错的）", a1)
    a2 = R.appearance_for("ichigaya arisa, bang dream!")
    ck(a2.get("hair") == "blonde hair" and a2.get("eyes") == "yellow eyes",
       "⑨ 市谷有咲应被覆写成金发黄瞳", a2)
    # 覆写只能改"点名"的那几条，别处必须原样
    a3 = R.appearance_for("hatsune miku, vocaloid")
    ck(a3.get("hair") and a3.get("eyes"), "⑨ 覆写不该影响未登记的条目", a3)

    print("=" * 60)
    if FAILS:
        print(f"失败 {len(FAILS)} 项：")
        for f in FAILS:
            print("  ✗", f)
        return 1
    print("全部通过（白背景 / 地点锁 / 参考图姿势 / 节点契约）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
