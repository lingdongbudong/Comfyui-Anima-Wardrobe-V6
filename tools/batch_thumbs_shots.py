# -*- coding: utf-8 -*-
"""批量跑 1:1 半身照 → 裁成角色缩略图（约会大作战 29 + BanG Dream! 59）

为什么这样做：`tools/fetch_character_thumbs.py` 的图源 `safebooru.donmai.us`
在国内 403，新角色抓不到图（实测 28/28「无图」）。改用用户本地工作流
`V6-Anima_miaomiaoHarem_anima12-8步-1122.json` 直出 1:1 半身照。

工作流改动（与试点一致）：
  · 1116 → 1:1 / 768×768
  · 1142 → 去掉 kinokohime_v2（角色 LoRA），保留 turbo / 画风 / basic hands
  · 1150 → force_role=目标角色、清 selected_roles、关 scene_pick 与 role_fav_only、
           breast_size=不指定、force_white_bg=True、lock_fields 闭麦 15 个易跑偏字段
  · weights → shot_size=upper body / pose_base=standing / expressionless /
              looking at viewer / closed mouth 各 3.0（必现）

⚠️ **必须串行提交**：一次投多个任务时 `AnimaV6RandomPrompt` 会串角色
   （四个任务里有两个出成同一个角色的 prompt）。所以这里一提交、一轮询、一下载。

产出：
  shots_all/{tag}.png           原图 768×768（备份用）
  presets/thumbs/{slug}.webp    160×160（面板缩略图，与现有规格一致）

用法：python tools/batch_thumbs_shots.py [--only dal|bd] [--limit N] [--resume]
"""
import argparse
import copy
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF = r"C:/Users/VGBFC/Desktop/工作流/V6-Anima_miaomiaoHarem_anima12-8步-1122.json"
BASE = "http://127.0.0.1:8188"
CHARS = os.path.join(PLUGIN, "presets", "anima_v4_characters.json")
OUTFITS = os.path.join(PLUGIN, "presets", "character_outfits.json")
THUMBS = os.path.join(PLUGIN, "presets", "thumbs")
SHOTS = os.path.join(PLUGIN, "_thumbs_shots", "shots_all")
LOG = os.path.join(PLUGIN, "_thumbs_shots", "batch.log")

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
THUMB_SIZE = 160

# DAL 优先精灵/标志造型，BanG 优先校服
DAL_PREF = ("spirit_form", "witch_form", "nun", "white_dress", "lab", "dem_suit",
            "royal", "suit", "black_dress", "pink_dress", "kimono", "casual")


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with io.open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def jget(url, timeout=40):
    with OPENER.open(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def jpost(url, obj, timeout=60):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json"})
    with OPENER.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def build_workflow(tag, seed):
    wf = copy.deepcopy(json.load(io.open(WF, encoding="utf-8")))
    p = wf["1116"]["inputs"]
    p["aspect_ratio"] = "1:1"; p["width"] = 768; p["height"] = 768; p["batch_size"] = 1
    lora = wf["1142"]["inputs"]
    keep = [it for it in lora["loras"]["__value__"]
            if "kinokohime" not in it.get("name", "").lower()]
    lora["loras"]["__value__"] = keep
    lora["text"] = " ".join(f"<lora:{it['name']}:{it['strength']}>"
                            for it in keep if it.get("active"))
    n = wf["1150"]["inputs"]
    n.update({
        "force_role": tag, "selected_roles": "", "role_fav_only": False,
        "scene_pick": False, "breast_size": "不指定", "nsfw_level": "sfw",
        "seed": seed, "extra_body": "arms at sides, upper body",
        "force_white_bg": True,
        "lock_fields": ("viewpoint,device,texture_fx,makeup,nails,skin_detail,leg,"
                        "action,pose_risque,arms_hands,comp,hair_fx,hair_bangs,"
                        "accessory,figure,dof"),
        "weights_json": json.dumps({"options": {
            "shot_size": {"upper body": 3.0},
            "pose_base": {"standing": 3.0},
            "emotion": {"expressionless": 3.0},
            "eye_gaze": {"looking at viewer": 3.0},
            "mouth": {"closed mouth": 3.0},
        }}, ensure_ascii=False),
    })
    wf["1039"]["inputs"]["filename_prefix"] = "图片/Anima/ANIMA12/thumbs-batch/"
    return wf


def pick_outfit(role, work, outfits):
    lst = (outfits.get(role) or {}).get("list") or []
    ids = [x.get("id") for x in lst]
    if work == "date a live":
        for want in DAL_PREF:
            if want in ids:
                return want
    if "school_uniform" in ids:
        return "school_uniform"
    return ids[0] if ids else ""


def wait_done(pid, limit_s=600):
    t0 = time.time()
    while time.time() - t0 < limit_s:
        try:
            h = jget(f"{BASE}/history/{pid}")
            if pid in h:
                return h[pid]
        except Exception:
            pass
        time.sleep(3)
    return None


def grab(img):
    q = urllib.parse.urlencode({"filename": img["filename"],
                                "subfolder": img.get("subfolder", ""),
                                "type": img.get("type", "output")})
    with OPENER.open(f"{BASE}/view?{q}", timeout=120) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", choices=["", "dal", "bd"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--resume", action="store_true", help="跳过已有缩略图的角色")
    a = ap.parse_args()

    os.makedirs(SHOTS, exist_ok=True)
    os.makedirs(THUMBS, exist_ok=True)

    chars = json.load(io.open(CHARS, encoding="utf-8"))["characters"]
    outfits = json.load(io.open(OUTFITS, encoding="utf-8"))["outfits"]
    todo = []
    for c in chars:
        if c.get("work") == "date a live":
            grp = "dal"
        elif c.get("work") == "bang dream!":
            grp = "bd"
        else:
            continue
        if a.only and a.only != grp:
            continue
        slug = c.get("thumb") or re.sub(r"[^a-z0-9]+", "_", c["tag"].lower())
        if a.resume and os.path.exists(os.path.join(THUMBS, f"{slug}.webp")):
            continue
        todo.append((c["tag"], slug, c["work"]))
    if a.limit:
        todo = todo[:a.limit]

    log(f"开始：{len(todo)} 位（only={a.only or 'all'}）")
    from PIL import Image

    ok, fail = [], []
    for i, (tag, slug, work) in enumerate(todo, 1):
        seed = 900000 + i
        oid = pick_outfit(tag, work, outfits)
        try:
            if oid:
                jpost(f"{BASE}/anima-wardrobe-v6/outfits/enable",
                      {"role": tag, "id": oid})
        except Exception as e:
            log(f"  ! 锁服装失败 {tag}: {e}")
        try:
            res = jpost(f"{BASE}/prompt", {"prompt": build_workflow(tag, seed),
                                           "client_id": "wb-thumbs"})
            pid = res.get("prompt_id")
            if not pid:
                log(f"[{i}/{len(todo)}] ✗ {tag} 提交失败 {str(res)[:120]}")
                fail.append(tag); continue
            h = wait_done(pid)
            imgs = []
            for out in ((h or {}).get("outputs") or {}).values():
                imgs.extend(out.get("images") or [])
            if not imgs:
                log(f"[{i}/{len(todo)}] ✗ {tag} 无输出")
                fail.append(tag); continue
            raw = grab(imgs[0])
            png = os.path.join(SHOTS, f"{tag.replace('/', '_')}.png")
            io.open(png, "wb").write(raw)
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            side = min(im.size)
            l = (im.width - side) // 2
            t = max(0, int((im.height - side) * 0.15))   # 略偏上，留住头部
            im = im.crop((l, t, l + side, t + side)).resize((THUMB_SIZE, THUMB_SIZE),
                                                            Image.LANCZOS)
            im.save(os.path.join(THUMBS, f"{slug}.webp"), "WEBP", quality=85)
            log(f"[{i}/{len(todo)}] ✓ {tag} [{oid}]")
            ok.append(tag)
        except Exception as e:
            log(f"[{i}/{len(todo)}] ✗ {tag} 异常 {type(e).__name__}: {e}")
            fail.append(tag)
        finally:
            if oid:
                try:
                    jpost(f"{BASE}/anima-wardrobe-v6/outfits/enable",
                          {"role": tag, "id": ""})
                except Exception:
                    pass

    log(f"完成：成功 {len(ok)} / 失败 {len(fail)}")
    if fail:
        log("失败清单：" + ", ".join(fail))


if __name__ == "__main__":
    main()
