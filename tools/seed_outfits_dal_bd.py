# -*- coding: utf-8 -*-
"""官方服装扩充 · 约会大作战（28 位）+ BanG Dream!（45 位）（2026-12-05）

用户口径：「角色的官方预设服装也要增加，BanG Dream! 角色的官方服装也要增加」
          → 「人物有几套做几套」+「联网统计 + 正典校对」

数据来源：
  ① safebooru.org 每位角色 200 帖的服装 tag 共现（`_tmp` 统计，见 note 里的百分比）
  ② 动画 / 手游设定校对：校服归属按统计最高频的 `<school>_school_uniform`，
     灵装 / 演出服按官方造型的元素组合落地

落盘路径（与 v6.29.0 的既有工具链一致）：
  本脚本 → tools/official_outfits_extra.json（数据源，可重复跑）
         → tools/expand_char_outfits.py --extra（只 append 缺的 id）
         → presets/character_outfits.json（用户数据，自动备份）

用法：
    python tools/seed_outfits_dal_bd.py --check    # 只校验 + 统计，不写盘
    python tools/seed_outfits_dal_bd.py --write    # 写进 official_outfits_extra.json
"""
import argparse
import io
import json
import os
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
EXTRA = os.path.join(HERE, "official_outfits_extra.json")
CHARS = os.path.join(PLUGIN, "presets", "anima_v4_characters.json")

DROP_ALL = ["outfit", "top", "bottom", "socks", "sock_color", "shoes", "accessory",
            "cloth_color", "cloth_mat", "cloth_state_sfw", "cloth_nsfw",
            "n_fabric", "n_shoes_keep"]

# ── 校服模板（safebooru 校服 tag + 该制服的元素）────────────────────────
SCHOOLS = {
    "hanasakigawa": {
        "uniform": "hanasakigawa school uniform",
        "tags": ["white shirt", "blue sailor collar", "red ribbon",
                 "blue skirt", "pleated skirt"],
        "zh": "花咲川女子学园制服",
        "note": "花咲川制服：白衬衫 + 深蓝水手领 + 红领结 + 深蓝百褶裙",
    },
    "haneoka": {
        "uniform": "haneoka school uniform",
        "tags": ["white shirt", "grey jacket", "black necktie", "plaid skirt"],
        "zh": "羽丘女子学园制服",
        "note": "羽丘制服：白衬衫 + 灰西装外套 + 深色领带 + 格纹裙",
    },
    "tsukinomori": {
        "uniform": "tsukinomori school uniform",
        "tags": ["white shirt", "sailor collar", "blue skirt", "pleated skirt"],
        "zh": "月之森女子学园制服",
        "note": "月之森制服：白衬衫 + 水手领 + 蓝百褶裙",
    },
    "akiha": {
        "uniform": "akiha school uniform",
        "tags": ["white shirt", "blazer", "black skirt", "pleated skirt"],
        "zh": "秋叶学园制服",
        "note": "秋叶学园制服：白衬衫 + 西装外套 + 黑裙",
    },
    "minase": {
        "uniform": "minase school uniform",
        "tags": ["white shirt", "grey cardigan", "skirt", "necktie"],
        "zh": "水无濑学园制服",
        "note": "水无濑学园制服：白衬衫 + 灰开衫 + 领带",
    },
    "raizen": {
        "uniform": "raizen high school uniform",
        "tags": ["white shirt", "blue sailor collar", "red ribbon",
                 "blue skirt", "pleated skirt"],
        "zh": "来禅高中制服",
        "note": "来禅高中制服：白衬衫 + 深蓝水手领 + 红领结 + 深蓝百褶裙",
    },
}

# ── 乐队演出服模板 ───────────────────────────────────────────────────
BANDS = {
    "poppin_party": {
        "zh": "Poppin'Party 演出服",
        "tags": ["white shirt", "red necktie", "plaid skirt", "star hair ornament",
                 "sleeveless"],
        "note": "PoPiPa 演出服：白衬衫 + 红领结 + 格纹裙 + 星星发饰",
    },
    "afterglow": {
        "zh": "Afterglow 演出服",
        "tags": ["black jacket", "red shirt", "black skirt", "belt", "boots"],
        "note": "Afterglow 演出服：黑外套 + 红衣 + 黑裙 + 靴（摇滚）",
    },
    "pasupare": {
        "zh": "Pastel*Palettes 演出服",
        "tags": ["frilled dress", "pink dress", "white gloves", "idol clothes",
                 "hair ornament"],
        "note": "PasPare 演出服：粉彩荷叶边偶像装 + 白手套",
    },
    "roselia": {
        "zh": "Roselia 演出服",
        "tags": ["black dress", "frills", "lace", "black gloves", "blue rose"],
        "note": "Roselia 演出服：黑色哥特裙 + 蕾丝 + 蓝玫瑰",
    },
    "hhw": {
        "zh": "Hello, Happy World! 演出服",
        "tags": ["multicolored dress", "frilled dress", "colorful hair ornament",
                 "white gloves"],
        "note": "HHW 演出服：五彩荷叶边马戏团风",
    },
    "morfonica": {
        "zh": "Morfonica 演出服",
        "tags": ["blue dress", "white dress", "frilled dress", "hair ribbon"],
        "note": "Morfonica 演出服：蓝白古典荷叶边 + 发带",
    },
    "ras": {
        "zh": "RAISE A SUILEN 演出服",
        "tags": ["black jacket", "black pants", "red shirt", "choker", "boots"],
        "note": "RAS 演出服：黑外套 + 黑裤 + 红衣 + 颈环（赛博摇滚）",
    },
    "mygo": {
        "zh": "MyGO!!!!! 演出服",
        "tags": ["white shirt", "black necktie", "grey skirt", "black jacket"],
        "note": "MyGO 演出服：灰蓝制服系",
    },
    "avemujica": {
        "zh": "Ave Mujica 演出服",
        "tags": ["black dress", "corset", "capelet", "black gloves", "frills"],
        "note": "Ave Mujica 演出服：黑裙 + 束腰 + 短披肩 + 黑手套（剧场哥特）",
    },
}

# ── BanG Dream! 45 位 ────────────────────────────────────────────────
# school：校服归类（None = 没有校服造型）；band：演出服归类（None = 只做校服/常服）
BD = {
    # Poppin'Party（花咲川）
    "toyama_kasumi": ("hanasakigawa", "poppin_party"),
    "ichigaya_arisa": ("hanasakigawa", "poppin_party"),
    "ushigome_rimi": ("hanasakigawa", "poppin_party"),
    "yamabuki_saya": ("hanasakigawa", "poppin_party"),
    "hanazono_tae": ("hanasakigawa", "poppin_party"),
    # Afterglow（羽丘）
    "udagawa_tomoe": ("haneoka", "afterglow"),
    "uehara_himari": ("haneoka", "afterglow"),
    "hazawa_tsugumi": ("haneoka", "afterglow"),
    # Pastel*Palettes
    "shirasagi_chisato": ("hanasakigawa", "pasupare"),
    "wakamiya_eve": ("hanasakigawa", "pasupare"),
    "yamato_maya": ("haneoka", "pasupare"),
    # Roselia
    "minato_yukina": ("hanasakigawa", "roselia"),
    "imai_lisa": ("haneoka", "roselia"),
    "shirokane_rinko": ("hanasakigawa", "roselia"),
    "udagawa_ako": ("haneoka", "roselia"),
    # Hello, Happy World!
    "okusawa_misaki": ("hanasakigawa", "hhw"),
    "matsubara_kanon": ("hanasakigawa", "hhw"),
    "seta_kaoru": ("haneoka", "hhw"),
    "kitazawa_hagumi": ("hanasakigawa", "hhw"),
    "michelle_(bang_dream!)": (None, "hhw"),
    # Morfonica（月之森）
    "kurata_mashiro": ("tsukinomori", "morfonica"),
    "kirigaya_touko": ("tsukinomori", "morfonica"),
    "hiromachi_nanami": ("tsukinomori", "morfonica"),
    "futaba_tsukushi": ("tsukinomori", "morfonica"),
    "yashio_rui": ("tsukinomori", "morfonica"),
    # RAISE A SUILEN
    "asahi_rokka": ("haneoka", "ras"),
    "nyubara_reona": (None, "ras"),
    "wakana_rei": (None, "ras"),
    # Ave Mujica
    "misumi_uika": ("haneoka", "avemujica"),
    "yuutenji_nyamu": (None, "avemujica"),
    "mortis_(bang_dream!)": (None, "avemujica"),
    "doloris_(bang_dream!)": (None, "avemujica"),
    # 已有 default 一套、这次补校服 + 演出服的 14 位
    "chihaya_anon": ("haneoka", "mygo"),
    "nagasaki_soyo": ("tsukinomori", "mygo"),
    "shiina_taki": ("hanasakigawa", "mygo"),
    "takamatsu_tomori": ("haneoka", "mygo"),
    "kaname_raana": ("hanasakigawa", "mygo"),
    "mitake_ran": ("haneoka", "afterglow"),
    "aoba_moca": ("haneoka", "afterglow"),
    "hikawa_hina": ("haneoka", "pasupare"),
    "maruyama_aya": ("hanasakigawa", "pasupare"),
    "hikawa_sayo": ("hanasakigawa", "roselia"),
    "tsurumaki_kokoro": ("hanasakigawa", "hhw"),
    "togawa_sakiko": ("haneoka", "avemujica"),
    "wakaba_mutsumi": ("tsukinomori", "avemujica"),
    "yahata_umiri": ("tsukinomori", "avemujica"),
    # 其他 / 对手乐队（只做校服或单套常服）
    "viola_(bang_dream!)": ("akiha", None),
    "fuji_miyako": ("akiha", None),
    "minetsuki_ritsu": ("akiha", None),
    "nakamachi_arale": ("akiha", None),
    "kotohira_nagi": ("minase", None),
    "ushigome_yuri": ("hanasakigawa", None),
    "shiomi_hotaru": (None, None),
    "suga_raika": (None, None),
    "mahashi_miku": (None, None),
    "miyanaga_nonoka": (None, None),
    "sengoku_yuno": (None, None),
    "yakura_yomogi": (None, None),
    "shinomiya_shizuku": (None, None),
}

# 无校服 / 无乐队者的单套常服（按统计里占比最高的服装元素落地）
BD_CASUAL = {
    "michelle_(bang_dream!)": {
        "zh": "米歇尔玩偶装",
        "tags": ["kigurumi", "bear", "pink fur"],
        "note": "美咲的玩偶服（HHW 演出时的米歇尔熊）：全身熊玩偶装（kigurumi）。",
    },
    "shiomi_hotaru": {
        "zh": "白裙常服",
        "tags": ["white dress", "scarf", "grey scarf", "necktie"],
        "note": "常服：白裙 + 围巾（统计 white_dress 高）。",
    },
    "suga_raika": {
        "zh": "常服",
        "tags": ["white shirt", "purple jacket", "black choker", "skirt"],
        "note": "常服：白衬衫 + 紫外套 + 黑颈环（jacket/choker 统计高）。",
    },
    "mahashi_miku": {
        "zh": "常服",
        "tags": ["white shirt", "purple jacket", "black choker", "skirt"],
        "note": "常服：白衬衫 + 紫外套 + 黑颈环（与同组同款）。",
    },
    "miyanaga_nonoka": {
        "zh": "常服",
        "tags": ["pink cardigan", "grey hoodie", "shirt", "skirt"],
        "note": "常服：粉开衫 + 灰连帽衫（pink_cardigan 33% / hoodie 24%）。",
    },
    "sengoku_yuno": {
        "zh": "常服",
        "tags": ["pink cardigan", "grey hoodie", "shirt", "skirt"],
        "note": "常服：粉开衫 + 灰连帽衫（与同组同款）。",
    },
    "yakura_yomogi": {
        "zh": "常服",
        "tags": ["black dress", "black choker", "o-ring choker", "off-shoulder dress"],
        "note": "常服：黑裙 + O 环颈环（black_dress 26% / o-ring_choker 20%）。",
    },
    "shinomiya_shizuku": {
        "zh": "常服",
        "tags": ["black dress", "brown dress", "black choker", "off-shoulder dress"],
        "note": "常服：黑/棕连衣裙 + 颈环（black_dress 28% / brown_dress 31%）。",
    },
    "yuutenji_nyamu": {
        "zh": "常服",
        "tags": ["grey shirt", "black skirt", "black choker", "hat"],
        "note": "常服：灰衬衫 + 黑裙 + 颈环（shirt/choker 统计高）。",
    },
}

# ── 约会大作战 28 位 ─────────────────────────────────────────────────
# 每人：来禅制服（有校服造型的）+ 灵装 / 标志装
DAL = {
    "tokisaki_kurumi": {
        "school": "raizen",
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·三番", "level": 0,
            "tags": ["black dress", "red dress", "armored dress", "frills",
                     "thigh boots"],
            "note": "狂三灵装：黑红装甲裙（库里原本只有一套「官方服装」常服）。",
        }],
    },
    "yatogami_tohka": {
        "school": "raizen",
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·十番", "level": 0,
            "tags": ["purple dress", "armored dress", "gold trim", "frills",
                     "thigh boots"],
            "note": "十香灵装：紫金装甲裙（armor 13% / armored_dress 统计）。紫金配色按设定。",
        }],
    },
    "itsuka_kotori": {
        "school": "raizen",
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·五番", "level": 0,
            "tags": ["red dress", "armored dress", "gold trim", "black thighhighs",
                     "boots"],
            "note": "琴里灵装（炎魔）：红金装甲裙 + 黑过膝袜。红发红瞳为精灵形态，与 hair 字段一致。",
        }],
    },
    "tobiichi_origami": {
        "school": "raizen",
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·一番", "level": 0,
            "tags": ["white dress", "armored dress", "white gloves", "thigh boots"],
            "note": "折纸灵装：白色装甲裙 + 白手套（white_dress 18% / gloves 28%）。",
        }],
    },
    "yoshino_(date_a_live)": {
        "school": None,
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·四番", "level": 0,
            "tags": ["white dress", "blue dress", "animal hood", "rabbit hood",
                     "white legwear", "boots"],
            "note": "四糸乃灵装：蓝白裙 + 兔耳兜帽（animal_hood 25% / bunny_hood 12%）。",
        }],
    },
    "yamai_kaguya": {
        "school": "raizen",
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·八番", "level": 0,
            "tags": ["purple dress", "armored dress", "detached sleeves",
                     "thigh boots"],
            "note": "八舞灵装（耶俱矢）：紫金装甲裙 + 分离袖。",
        }],
    },
    "yamai_yuzuru": {
        "school": "raizen",
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·八番", "level": 0,
            "tags": ["purple dress", "armored dress", "detached sleeves",
                     "thigh boots"],
            "note": "八舞灵装（夕弦）：与耶俱矢同款，靠发型（辫子 vs 双马尾）区分。",
        }],
    },
    "izayoi_miku": {
        "school": "raizen",
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·九番", "level": 0,
            "tags": ["white dress", "frilled dress", "white gloves", "idol clothes",
                     "hair flower"],
            "note": "美九灵装：白色歌姬裙 + 白手套（dress 47% / white_gloves 13%）。",
        }],
    },
    "natsumi_(date_a_live)": {
        "school": None,
        "extra": [{
            "id": "witch_form", "zh": "神威灵装·七番（魔女装）", "level": 0,
            "tags": ["black dress", "witch hat", "cape", "frilled dress", "bodysuit"],
            "note": "七罪灵装：魔女帽 + 斗篷 + 黑裙（witch_hat 43% / cape 20%）。",
        }],
    },
    "hoshimiya_mukuro": {
        "school": None,
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·六番", "level": 0,
            "tags": ["china dress", "gold trim", "hair ornament",
                     "white gloves"],
            "note": "六喰灵装：中国风旗袍 + 金饰（setting；统计里 dress 32% 中国风同人占多）。",
        }],
    },
    "takamiya_mio": {
        "school": None,
        "extra": [{
            "id": "white_dress", "zh": "白色长裙", "level": 0,
            "tags": ["white dress", "sundress", "sun hat", "braid", "bare shoulders"],
            "note": "澪的标志造型：白裙 + 草帽（white_dress 51% / sun_hat 16%）。",
        }],
    },
    "honjou_nia": {
        "school": None,
        "extra": [{
            "id": "nun", "zh": "神威灵装·二番（修女服）", "level": 0,
            "tags": ["nun", "habit", "nun headdress", "cross necklace", "black dress"],
            "note": "二亚灵装：修女服（nun 16% / habit；设定为修女造型）。",
        }],
    },
    "itsuka_shiori": {
        "school": "raizen",
        "extra": [{
            "id": "casual", "zh": "私服", "level": 0,
            "tags": ["white shirt", "cardigan", "pleated skirt", "hair ornament"],
            "note": "士织日常私服：白衬衫 + 开衫 + 百褶裙（cardigan 23%）。",
        }],
    },
    "mayuri_(date_a_live)": {
        "school": "raizen",
        "extra": [{
            "id": "white_dress", "zh": "白色连衣裙", "level": 0,
            "tags": ["white dress", "black thighhighs", "elbow gloves", "hair ribbon"],
            "note": "万由里：白裙 + 黑过膝袜（school_uniform 38% 说明校服也是主造型，两套都留）。",
        }],
    },
    "sonogami_rinne": {
        "school": "raizen",
        "extra": [{
            "id": "casual", "zh": "私服", "level": 0,
            "tags": ["white shirt", "sweater vest", "blue skirt", "crown braid"],
            "note": "凛祢私服：白衬衫 + 毛背心 + 蓝裙（sweater_vest 16%）。",
        }],
    },
    "murasame_reine": {
        "school": None,
        "extra": [{
            "id": "lab", "zh": "白大褂", "level": 0,
            "tags": ["labcoat", "black skirt", "black pantyhose", "white shirt",
                     "necktie"],
            "note": "令音：白大褂 + 黑裙 + 黑丝（pantyhose 24% / necktie 16%）。",
        }],
    },
    "takamiya_mana": {
        "school": None,
        "extra": [{
            "id": "dem_suit", "zh": "DEM 战斗服", "level": 0,
            "tags": ["black bodysuit", "armor", "thigh boots", "gloves"],
            "note": "真那：DEM 对精灵部队战斗服（黑紧身 + 装甲）。",
        }],
    },
    "white_queen_(date_a_live)": {
        "school": None,
        "extra": [{
            "id": "royal", "zh": "白之女王礼服", "level": 0,
            "tags": ["white dress", "military hat", "white gloves", "epaulettes",
                     "boots"],
            "note": "白之女王：白礼服 + 军帽 + 肩章（white_dress 71% / military_hat 26%）。",
        }],
    },
    "arusu_maria": {
        "school": None,
        "extra": [{
            "id": "white_dress", "zh": "白色礼服", "level": 0,
            "tags": ["white dress", "frilled dress", "hairband", "white thighhighs"],
            "note": "或守鞠亚：白礼服 + 发带（white_dress 44% / hairband）。",
        }],
    },
    "ellen_mira_mathers": {
        "school": None,
        "extra": [{
            "id": "suit", "zh": "DEM 制服", "level": 0,
            "tags": ["business suit", "black jacket", "skirt", "necktie", "high heels"],
            "note": "艾伦：DEM 西装制服（business_suit 23%）。",
        }],
    },
    "yatogami_tenka": {
        "school": "raizen",
        "extra": [{
            "id": "spirit_form", "zh": "神威灵装·十番（暗色）", "level": 0,
            "tags": ["purple dress", "armored dress", "gold trim", "frills"],
            "note": "天香（十香另一人格）：灵装与十香同款但配色更暗（armored_dress 33%）。",
        }],
    },
    "arusu_marina": {
        "school": None,
        "extra": [{
            "id": "black_dress", "zh": "黑色礼服", "level": 0,
            "tags": ["black dress", "frilled dress", "hairband", "black thighhighs"],
            "note": "或守鞠奈：黑礼服 + 发带（black_dress 38%）。",
        }],
    },
    "sonogami_rio": {
        "school": None,
        "extra": [{
            "id": "pink_dress", "zh": "粉色连衣裙", "level": 0,
            "tags": ["pink dress", "hair bow", "braid", "white thighhighs"],
            "note": "园神凛绪：粉裙 + 蝴蝶结 + 编发（dress 50% / braid 60%）。",
        }],
    },
    "nibelcol": {
        "school": None,
        "extra": [{
            "id": "black_dress", "zh": "黑色短裙", "level": 0,
            "tags": ["black dress", "headband", "black thighhighs", "boots"],
            "note": "尼贝尔科尔：黑裙 + 发箍（black_dress 44% / headband 44%）。",
        }],
    },
    "artemisia_bell_ashcroft": {
        "school": None,
        "extra": [{
            "id": "white_dress", "zh": "白色礼服", "level": 0,
            "tags": ["white dress", "white gloves", "elbow gloves", "braid", "boots"],
            "note": "阿尔缇米希亚：白礼服 + 白手套（white_gloves 38% / gloves 50%）。",
        }],
    },
    "yamauchi_sawa_(date_a_live)": {
        "school": "raizen",
        "extra": [],
    },
    "fujibakama_mii": {
        "school": "raizen",
        "extra": [],
    },
    "yamabuki_ai": {
        "school": "raizen",
        "extra": [],
    },
    "ren_(date_a_live)": {
        "school": None,
        "extra": [{
            "id": "kimono", "zh": "紫色和服", "level": 0,
            "tags": ["purple kimono", "top hat", "bandage over one eye"],
            "note": "莲：紫和服 + 礼帽（kimono / top_hat 各 1 帖，样本极少，仅 3 帖）。",
        }],
    },
}


def stamp():
    return time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"


def load(p):
    with io.open(p, encoding="utf-8") as fh:
        return json.load(fh)


def build():
    """返回 {角色tag: [outfit, ...]}，并做全量校验。"""
    chars = {c["tag"]: c for c in load(CHARS)["characters"]}
    res, errs = {}, []

    def add(tag, item):
        res.setdefault(tag, []).append(item)

    # BanG Dream!
    for tag, (school, band) in BD.items():
        if tag not in chars:
            errs.append(f"{tag}: 角色库里没有这个 tag")
            continue
        if school:
            s = SCHOOLS[school]
            add(tag, {"id": "school_uniform",
                      "zh": s["zh"], "level": 0,
                      "tags": [s["uniform"]] + s["tags"],
                      "note": f"{s['note']}。{chars[tag].get('zh') or tag} 的校服归属按 safebooru 200 帖里 "
                              f"`{s['uniform']}` 命中最高确定。",
                      "verified": False})
        if band:
            b = BANDS[band]
            add(tag, {"id": f"stage_{band}",
                      "zh": b["zh"], "level": 0,
                      "tags": list(b["tags"]),
                      "note": f"{b['note']}。按乐队官方造型的元素组合，未真机。",
                      "verified": False})
        if not school and not band:
            c = BD_CASUAL.get(tag)
            if not c:
                errs.append(f"{tag}: 无校服/无乐队，但没给常服规格")
                continue
            add(tag, {"id": "casual", "zh": c["zh"], "level": 0,
                      "tags": list(c["tags"]), "note": c["note"],
                      "verified": False})

    # 米歇尔的玩偶装是主造型：单独补一条（不做演出服那套时也保留）
    if "michelle_(bang_dream!)" in res:
        ids = {x["id"] for x in res["michelle_(bang_dream!)"]}
        if "mascot_costume" not in ids:
            res["michelle_(bang_dream!)"].append({
                "id": "mascot_costume", "zh": "米歇尔玩偶装", "level": 0,
                "tags": ["kigurumi", "bear", "pink fur"],
                "note": "美咲的玩偶服（HHW 演出时的米歇尔熊）：全身熊玩偶装（kigurumi）。",
                "verified": False,
            })

    # 约会大作战
    for tag, spec in DAL.items():
        if tag not in chars:
            errs.append(f"{tag}: 角色库里没有这个 tag")
            continue
        if spec.get("school"):
            s = SCHOOLS[spec["school"]]
            add(tag, {"id": "school_uniform",
                      "zh": s["zh"], "level": 0,
                      "tags": [s["uniform"]] + s["tags"],
                      "note": f"{s['note']}。{chars[tag].get('zh') or tag} 的校服按 safebooru 统计命中 "
                              f"`{s['uniform']}`。",
                      "verified": False})
        for it in spec.get("extra") or []:
            add(tag, dict(it, verified=False))
        if not spec.get("school") and not spec.get("extra"):
            errs.append(f"{tag}: 既没校服也没额外造型")

    # 全局校验
    for tag, lst in res.items():
        if not lst:
            errs.append(f"{tag}: 空列表")
        seen = set()
        for it in lst:
            if it["id"] in seen:
                errs.append(f"{tag}: id 重复 {it['id']}")
            seen.add(it["id"])
            if not it["tags"]:
                errs.append(f"{tag}/{it['id']}: tags 为空")
            for t in it["tags"]:
                if t != t.lower() or "," in t or not t.strip():
                    errs.append(f"{tag}/{it['id']}: tag 不合规 {t!r}")
            if it["level"] not in (0, 1):
                errs.append(f"{tag}/{it['id']}: level {it['level']} 超出本批范围")
            if not it.get("note"):
                errs.append(f"{tag}/{it['id']}: 缺 note")
    return res, errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    if not (a.check or a.write):
        ap.error("给 --check 或 --write")

    res, errs = build()
    roles = len(res)
    total = sum(len(v) for v in res.values())
    bd_n = sum(1 for t in res if t in BD)
    dal_n = sum(1 for t in res if t in DAL)
    print(f"✓ 规划：{roles} 位角色 / {total} 套（BanG Dream! {bd_n} 位，约会大作战 {dal_n} 位）")
    print("  其中：校服 {} 套 / 演出服 {} 套 / 其他造型 {} 套".format(
        sum(1 for v in res.values() for x in v if x["id"] == "school_uniform"),
        sum(1 for v in res.values() for x in v if x["id"].startswith("stage_")),
        sum(1 for v in res.values() for x in v if x["id"] not in ("school_uniform",)
            and not x["id"].startswith("stage_"))))
    if errs:
        print("✗ 校验未通过：")
        for e in errs:
            print("   -", e)
        raise SystemExit(2)

    if a.check:
        for tag, lst in list(res.items())[:3]:
            print(f"\n[{tag}]")
            for it in lst:
                print("  ", it["id"], it["zh"], "|", ", ".join(it["tags"]))
        print("\n[干跑] 未写盘")
        return

    doc = load(EXTRA)
    outfits = doc.setdefault("outfits", {})
    added_roles, added_items = 0, 0
    for tag, lst in res.items():
        bucket = outfits.get(tag)
        if not isinstance(bucket, list):
            bucket = []
            outfits[tag] = bucket
            added_roles += 1
        have = {str(x.get("id") or "") for x in bucket}
        for it in lst:
            if it["id"] in have:
                print(f"  跳过已存在：{tag}/{it['id']}")
                continue
            bucket.append(it)
            added_items += 1
    doc.setdefault("_meta", {})["updated_at"] = "2026-12-05"
    doc["_meta"]["batch_20261205"] = (
        "约会大作战 28 位 + BanG Dream! 45 位的官方服装。校服按 safebooru 的 "
        "`<school>_school_uniform` 命中定归属；灵装 / 演出服按官方造型的元素组合。")
    shutil.copy2(EXTRA, f"{EXTRA}.bak-dalbd-{stamp()}")
    with io.open(EXTRA, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"✓ official_outfits_extra.json：新增 {added_roles} 位 / {added_items} 套"
          f"（现有 {len(outfits)} 位 / {sum(len(v) for v in outfits.values() if isinstance(v, list))} 套）")
    print("\n下一步：python tools/expand_char_outfits.py --extra --check")
    print("      python tools/expand_char_outfits.py --extra")


if __name__ == "__main__":
    main()
