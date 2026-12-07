# -*- coding: utf-8 -*-
"""LoRA 服装触发词模式基线（v6.35.0，用户 2026-12-06）。

钉死六件事：
  ① 节点控件在 optional **末尾**、默认 False（控件顺序是契约，不能插队）
  ② **关闭态零漂移** —— 正文逐字节相同、state 不多键（这是最要紧的一条：
     第一版无条件往 st 里写 `_lora_outfit_mode=False`，run_all 里
     `check_v3_outfitpick` 的"逐字段对拍"当场红了一条）
  ③ 关闭态下角色服装预设照常生效（对照组，证明②不是"两边都空"）
  ④ 开启态成品列表里**一条服装词都不剩**（`mentions_clothing()` 判据）
  ⑤ `effective_outfit(lora_mode=True)` 直接返回空三元组（三层让路）
  ⑥ `apply_lora_outfit_mode()` 清字段 / 清场景标签 / 删场景服装句并保留光线句

跑法：python tests/check_v3_loraoutfit.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import _boot  # noqa: E402

R = _boot.load("anima_v4_rules")
ND = _boot.load("nodes")

FAILS = []


def ck(name, cond, note=""):
    if cond:
        print(f"  [OK] {name}")
    else:
        print(f"  [FAIL] {name}  {note}")
        FAILS.append(name)


ROLE = "shenhe, genshin impact"

print("── ① 节点控件 ──")
_opt = ND.AnimaV4RandomPrompt.INPUT_TYPES().get("optional") or {}
ck("optional 里有 lora_outfit_mode", "lora_outfit_mode" in _opt,
   str(list(_opt)))
_meta = _opt.get("lora_outfit_mode") or ("", {})
ck("类型是 BOOLEAN", str(_meta[0]).upper() == "BOOLEAN", str(_meta[0]))
ck("默认 False（老工作流不带这个键 = 关闭）",
   (_meta[1] or {}).get("default") is False, str(_meta[1]))
ck("是 optional 的最后一个控件（不插队）",
   list(_opt)[-1] == "lora_outfit_mode", str(list(_opt)[-3:]))

print("\n── ② 关闭态零漂移（正文 + state）──")
_a = R.draw(level="sfw", seed=12345, force_role=ROLE)
_b = R.draw(level="sfw", seed=12345, force_role=ROLE, lora_outfit_mode=False)
ck("正文逐字节相同", _a["text"] == _b["text"],
   f"{_a['text'][:50]} != {_b['text'][:50]}")
ck("state 键集合相同（不多写 _lora_outfit_mode）",
   set(_a["state"]) == set(_b["state"]),
   str(sorted(set(_b["state"]) - set(_a["state"]))))
ck("level / cn_summary 也相同",
   (_a["level_label"], _a["cn_summary"]) == (_b["level_label"], _b["cn_summary"]))

print("\n── ③ 关闭态下角色预设照常生效（对照组）──")
ck("申鹤的服装预设已写进 state._outfit_tags",
   bool(str(_a["state"].get("_outfit_tags") or "").strip()),
   repr(_a["state"].get("_outfit_tags"))[:140])
ck("正文里有服装词（说明④的'没有'是真的被清掉了）",
   any(R.mentions_clothing(t) for t in _a["tags"]),
   str([t for t in _a["tags"] if R.mentions_clothing(t)])[:120])

print("\n── ④ 开启态：成品列表里没有服装词 ──")
_c = R.draw(level="sfw", seed=12345, force_role=ROLE, lora_outfit_mode=True)
_bad = [t for t in _c["tags"] if R.mentions_clothing(t)]
ck("一条服装词都不剩", not _bad, str(_bad))
ck("报告里有一条让位说明",
   any("LoRA 服装模式" in n for n in _c["notes"]),
   str([n for n in _c["notes"] if "LoRA" in n])[:160])
ck("state 里记下被清掉的标签清单", "_lora_outfit_removed" in _c["state"],
   str(sorted(_c["state"]))[:160])

print("\n── ⑤ 开启态：人物外貌不受影响 ──")
ck("发色仍在（申鹤是 white / grey hair）",
   any("hair" in t for t in _c["tags"]),
   str([t for t in _c["tags"] if "hair" in t])[:120])
ck("瞳色仍在",
   any("eyes" in t for t in _c["tags"]),
   str([t for t in _c["tags"] if "eyes" in t])[:120])
ck("角色 tag 仍在（角色本身没被摘掉）",
   any("shenhe" in t or "genshin" in t for t in _c["tags"]),
   str(_c["tags"])[:120])

print("\n── ⑥ effective_outfit 三层让路 ──")
ck("lora_mode=True 返回空三元组",
   R.effective_outfit(ROLE, 0, False, None, lora_mode=True) == ([], [], {}))
ck("同一个角色 lora_mode=False 仍有标签（对照组）",
   bool(R.effective_outfit(ROLE, 0, False, None)[0]),
   str(R.effective_outfit(ROLE, 0, False, None)[0])[:120])
ck("场景带服装时也让路（scene_has_outfit=True + lora_mode）",
   R.effective_outfit(ROLE, 0, True, None, lora_mode=True) == ([], [], {}))
ck("默认参数零漂移（不传 lora_mode 与显式 False 一致）",
   R.effective_outfit(ROLE, 0, False, None)
   == R.effective_outfit(ROLE, 0, False, None, lora_mode=False))

print("\n── ⑦ apply_lora_outfit_mode：字段 + 场景文本 ──")
_st = {
    "outfit": "white wedding dress",
    "top": "blouse",
    "socks": "thighhighs",
    "sock_color": "white",
    "cloth_color": "white",
    "cloth_mat": "silk",
    "cloth_state_sfw": "off shoulder",
    "n_fabric": "sheer",
    "n_shoes_keep": "closed toe",
    "_outfit_tags": "white wedding dress, blouse",
    "n_extra": "bath towel, cold lighting, wooden floor",
    "_scene_nl": "She stands in a white wedding dress. The room is warm with amber light.",
}
_rem = R.apply_lora_outfit_mode(_st)
ck("服装字段全部置空",
   all(_st[k] == "" for k in R.LORA_OUTFIT_FIELDS),
   str({k: _st[k] for k in R.LORA_OUTFIT_FIELDS if _st[k]}))
ck("非服装字段一个都没动（n_extra 里的光线/地板保留）",
   "cold lighting" in _st["n_extra"] and "wooden floor" in _st["n_extra"],
   _st["n_extra"])
ck("场景标签里的衣物被剔掉", "bath towel" not in _st["n_extra"], _st["n_extra"])
ck("场景句里的服装句被删、光线句保留",
   "wedding dress" not in _st["_scene_nl"] and "amber light" in _st["_scene_nl"],
   _st["_scene_nl"])
ck("返回值记了被清掉的东西", bool(_rem), str(_rem)[:120])
ck("幂等：再调一次不报错且仍为空",
   R.apply_lora_outfit_mode(_st) is not None
   and all(_st[k] == "" for k in R.LORA_OUTFIT_FIELDS))

print("\n── ⑧ 双人路径同样闭麦 ──")
_duo = R.duo_outfit_text(["shenhe, genshin impact", "robin, honkai: star rail"],
                         0, False, None, lora_mode=True)
ck("duo_outfit_text 返回空串", _duo == "", _duo[:120])
_duo2 = R.duo_outfit_text(["shenhe, genshin impact", "robin, honkai: star rail"],
                          0, False, None)
ck("同一对角色不开时仍然写服装句（对照组）", bool(_duo2), _duo2[:120])

print()
if FAILS:
    print(f"[check_v3_loraoutfit] 失败 {len(FAILS)} 项：{FAILS}")
    sys.exit(1)
print("[check_v3_loraoutfit] OK：控件 / 零漂移 / 全让位 / 外貌保留 / 场景文本 / 双人")
