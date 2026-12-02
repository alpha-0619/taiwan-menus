"""門前隱味牛肉麵: the shop's own menu pages (Chinese, English, Japanese, Korean) and its contact page, read into a
record (no AI step). Read 2026-12-02 on wumamii.com.tw (menu.php, ?lang=en/ja/ko, contact.php):
  - each dine-in set is printed as '<set> <dish>' / 'NT$<base> ／麻辣 NT$<mala>' / what comes with it; the page says
    the two dine-in branches add 10% service; each branch's à la carte line repeats the price and the 10%;
  - the Sanchong branch has one set 'from' a price; the souvenir is sold in the two dine-in branches;
  - home delivery is on the Chinese page only (the shop's foreign pages leave it out).
Anything the page adds, drops or reshapes makes check() fail, and the bot keeps the old data."""
import re

SLUG = "wumamii-beef-noodles"
BASE = "https://www.wumamii.com.tw/"
URLS = {"zh": BASE + "menu.php", "en": BASE + "menu.php?lang=en", "ja": BASE + "menu.php?lang=ja",
        "ko": BASE + "menu.php?lang=ko", "contact": BASE + "contact.php"}
L3 = ("en", "ja", "ko")
BRANCHES = ("西門漢口店", "台中舊城店", "三重空軍一村店")
PARK = "（空軍三重一村園區內）"  # the shop's own wording on its pages for the Sanchong branch (article 1579, contact FAQ)

SET = {"zh": r"^(\S+組合) (.+)\nNT\$(\d+) ／麻辣 NT\$(\d+)\n(.+)$",
       "en": r"^(\S+ set) (.+)\nNT\$(\d+) \(≈US\$[\d.]+\) ／mala NT\$(\d+) \(≈US\$[\d.]+\)\n(.+)$",
       "ja": r"^(\S+セット) (.+)\nNT\$(\d+) （約¥[\d,]+） ／麻辣 NT\$(\d+) （約¥[\d,]+）\n(.+)$",
       "ko": r"^(\S+ 세트) (.+)\nNT\$(\d+) \(약 ₩[\d,]+\) ／마라 NT\$(\d+) \(약 ₩[\d,]+\)\n(.+)$"}
PLATE = {"zh": r"^台味組合 (\d)式小菜\nNT\$(\d+)\n(.+)$",
         "en": r"^Side-dish platter (\d) kinds\nNT\$(\d+) \(≈US\$[\d.]+\)\n(.+)$",
         "ja": r"^おかず盛り合わせ (\d)品\nNT\$(\d+) （約¥[\d,]+）\n(.+)$",
         "ko": r"^대만식 반찬 모둠 (\d)가지\nNT\$(\d+) \(약 ₩[\d,]+\)\n(.+)$"}
PLATE_NAME = {"zh": "台味組合 {}式小菜", "en": "Side-dish platter · {} kinds", "ja": "おかず盛り合わせ {}品",
              "ko": "대만식 반찬 모둠 {}가지"}
ALC = {"zh": (r"^牛肉麵單點（原味半筋半肉）NT\$(\d+)。價格另加10%服務費。$", "牛肉麵單點（原味半筋半肉）"),
       "en": (r"^Half-tendon, half-beef noodles à la carte: NT\$(\d+)\. A 10% service charge is added to listed prices\.$",
              "Half-tendon, half-beef noodles à la carte"),
       "ja": (r"^半筋半肉牛肉麺（単品）NT\$(\d+)。表示価格に別途10%のサービス料がかかります。$", "半筋半肉牛肉麺（単品）"),
       "ko": (r"^반힘줄 반고기 우육면 단품 NT\$(\d+)\. 표시 가격에 10% 서비스 요금이 별도로 추가됩니다\.$", "반힘줄 반고기 우육면 단품")}
SAN = {"zh": (r"^TAIWAN 三重空軍一村店\n牛肉麵套餐 NT\$(\d+) 起\n(套餐包含：.+)。$", "牛肉麵套餐"),
       "en": (r"^TAIWAN Sanchong Air Force Village No\. 1 三重空軍一村店\nBeef noodle set from NT\$(\d+) \(≈US\$[\d.]+\)\n(Set includes .+)$",
              "Beef noodle set"),
       "ja": (r"^TAIWAN 三重空軍一村店\n牛肉麺セット NT\$(\d+) から （約¥[\d,]+）\n(セット内容：.+)$", "牛肉麺セット"),
       "ko": (r"^TAIWAN 싼충 공군일촌점 三重空軍一村店\n우육면 세트 NT\$(\d+) 부터 \(약 ₩[\d,]+\)\n(세트 구성: .+)$", "우육면 세트")}
GIFT = {"zh": (r"^.*(台酒麻辣乾拌麵)\n.*・(淨重\d+g)・.*\n4入 NT\$(\d+)$", "{} 4入"),
        "en": (r"^.* (台酒麻辣乾拌麵 \(TTL spicy dry noodles\))\n.*· (Net wt\. \d+ g) ·.*\n4-pack NT\$(\d+) \(≈US\$[\d.]+\)$", "{}, 4-pack"),
        "ja": (r"^.* (台酒麻辣乾拌麵（ジン香る麻辣まぜ麺）)\n.*・(内容量\d+g)・.*\n4袋入り NT\$(\d+) （約¥[\d,]+）$", "{}4袋入り"),
        "ko": (r"^.* (台酒麻辣乾拌麵 \(진 향 마라 비빔면\))\n.*· (중량 \d+g) ·.*\n4개입 NT\$(\d+) \(약 ₩[\d,]+\)$", "{} 4개입")}
QUOTE = {"zh": "價格另加10%服務費", "en": "A 10% service charge is added to listed prices.",
         "ja": "表示価格に別途10%のサービス料がかかります。", "ko": "표시 가격에 10% 서비스 요금이 별도로 추가됩니다."}
# NT$ amounts on each page: 4 sets x 2, 3 platters, the à la carte line twice, Sanchong, the souvenir (+ 3 delivery in Chinese)
N_PRICES = {"zh": 18, "en": 15, "ja": 15, "ko": 15}
SEC = [("牛肉麵套餐（西門漢口店、台中舊城店內用）", ("Beef noodle sets (dine-in · Ximen Hankou / Taichung Old Town)",
                                         "牛肉麺セット（DINE-IN · 西門漢口店／台中舊城店）", "우육면 세트 (DINE-IN · 시먼 한커우점 / 타이중 구도심점)")),
       ("台味組合（西門漢口店、台中舊城店內用）", ("Taiwanese side-dish platters (dine-in · Ximen Hankou / Taichung Old Town)",
                                       "台湾式おかず盛り合わせ（DINE-IN · 西門漢口店／台中舊城店）",
                                       "대만식 반찬 모둠 (DINE-IN · 시먼 한커우점 / 타이중 구도심점)")),
       ("牛肉麵單點（西門漢口店、台中舊城店）", ("À la carte (Ximen Hankou / Taichung Old Town)", "単品（西門漢口店／台中舊城店）",
                                    "단품 (시먼 한커우점 / 타이중 구도심점)")),
       ("三重空軍一村店", ("Sanchong Air Force Village No. 1", "三重空軍一村店", "싼충 공군일촌점")),
       ("伴手禮（西門漢口店、台中舊城店限定）", ("Souvenirs to take home (Ximen Hankou / Taichung Old Town only)",
                                    "おみやげ（西門漢口店／台中舊城店限定）", "기념품 (시먼 한커우점／타이중 구도심점 한정)")),
       ("宅配預訂（官網訂購）", None)]


def one(pattern, text, what):
    m = re.search(pattern, text, re.M)
    if not m:
        raise ValueError(f"not found on the page: {what}")
    return m


def lang_rows(lang, t):
    """The dishes of one language page, as (name, price, note) lists per section key."""
    sets = []
    for m in re.finditer(SET[lang], t, re.M):
        s, d, base, mala, note = m[1], m[2], int(m[3]), int(m[4]), m[5]
        plain = f"{s} · {d}" if lang == "en" else f"{s} {d}"
        hot = {"zh": f"{s} {d}（麻辣）", "en": f"{plain}, mala", "ja": f"{plain}（麻辣）", "ko": f"{plain} (마라)"}[lang]
        sets += [(f"{s} {d}（原味）" if lang == "zh" else plain, base, note), (hot, mala, note)]
    plates = [(PLATE_NAME[lang].format(m[1]), int(m[2]), m[3]) for m in re.finditer(PLATE[lang], t, re.M)]
    alc = re.findall(ALC[lang][0], t, re.M)
    if len(alc) != 2 or len(set(alc)) != 1:
        raise ValueError(f"{lang}: the à la carte line should appear for both dine-in branches with one price: {alc}")
    m = one(SAN[lang][0], t, f"{lang} Sanchong set")
    san = [(SAN[lang][1], {"起": int(m[1])}, m[2])]
    g = one(GIFT[lang][0], t, f"{lang} souvenir")
    gift = [(GIFT[lang][1].format(g[1]), int(g[3]), g[2])]
    if QUOTE[lang] not in t:
        raise ValueError(f"{lang}: the service charge sentence is gone")
    return {"sets": sets, "plates": plates, "alc": [(ALC[lang][1], int(alc[0]), None)], "san": san, "gift": gift}


def home_rows(t):
    block = t.split("\n宅配預訂\n")[-1].split("\n宅配預訂目前")[0]
    rows = [(m[1], int(m[2].replace(",", "")), m[3].rstrip("。")) for m in
            re.finditer(r"^(.+) NT\$([\d,]+)\n(.+)$", block, re.M)]
    if len(rows) != len(re.findall(r"NT\$", block)):
        raise ValueError("delivery: a line with a price did not read")
    return rows


def branches(texts):
    t = texts["contact"].split("選好分店，看看地址，再約個時間來。", 1)[1]
    out = []
    for name in BRANCHES:
        m = one(rf"^{name}\n(.+)\n(.+)\n餐點價位 .+(?:\n(\d{{2}}-\d{{4}}-\d{{4}}))?$", t, f"contact page: {name}")
        b = {"name_zh": name}
        for lang in L3:
            if lang == "ja":
                one(rf"^TAIWAN {name}$", texts["ja"], f"ja branch {name}")
                b["name_ja"] = name
            else:
                b[f"name_{lang}"] = one(rf"^TAIWAN (.+) {name}$", texts[lang], f"{lang} branch {name}")[1]
        b["address"] = m[1] + (PARK if name == "三重空軍一村店" and "空軍三重一村園區" in texts["contact"] else "")
        if m[3]:
            b["phone"] = m[3]
        b["hours"] = m[2]
        out.append(b)
    return out


def item(zh, price, note, names=(), notes=()):
    d = {"name_zh": zh}
    for l, n in zip(L3, names):
        d[f"name_{l}"] = n
    if note:
        d["note"] = note
    for l, n in zip(L3, notes):
        if n:
            d[f"note_{l}"] = n
    d["prices"] = price if isinstance(price, dict) else {"單價": price}
    return d


def parse(texts):
    """{'zh', 'en', 'ja', 'ko', 'contact': page text} -> record without dates."""
    rows = {lang: lang_rows(lang, texts[lang]) for lang in ("zh",) + L3}
    for lang in L3:
        for key, zh_rows in rows["zh"].items():
            if len(rows[lang][key]) != len(zh_rows):
                raise ValueError(f"{lang} {key}: {len(rows[lang][key])} dishes, the Chinese page has {len(zh_rows)}")
    sections = []
    for (zh_name, names), key in zip(SEC, ("sets", "plates", "alc", "san", "gift", "home")):
        sec = {"name": zh_name}
        for l, n in zip(L3, names or ()):
            sec[f"name_{l}"] = n
        if key in ("sets", "plates", "alc"):
            sec["service"] = True
        if key == "home":
            sec["items"] = [item(n, p, note) for n, p, note in home_rows(texts["zh"])]
        else:
            sec["items"] = [item(n, p, note, [rows[l][key][i][0] for l in L3], [rows[l][key][i][2] for l in L3])
                            for i, (n, p, note) in enumerate(rows["zh"][key])]
        sections.append(sec)
    return {
        "kind": "official_site", "slug": SLUG, "name_zh": "門前隱味牛肉麵",
        "name_en": "Wumamii Beef Noodles", "name_ja": "門前隱味 WUMAMII", "name_ko": "門前隱味 WUMAMII",
        "city": "台北", "branches": branches(texts),
        "source_url": URLS["zh"], "source_url_en": URLS["en"], "source_url_ja": URLS["ja"], "source_url_ko": URLS["ko"],
        "service": {"pct": 10, "where_zh": "西門漢口店、台中舊城店", "quote_zh": QUOTE["zh"], "quote_en": QUOTE["en"],
                    "quote_ja": QUOTE["ja"], "quote_ko": QUOTE["ko"]},
        "provided": "官網有中文、English、日本語、한국어 四種菜單頁，表格裡的英日韓文菜名是店家自己寫的；"
                    f"三重空軍一村店官網只寫套餐 NT${rows['zh']['san'][0][1]['起']} 起",
        "auto": "parse",
        "sections": sections,
    }


def check(rec, texts):
    """Every language lists the same dishes at the same prices, nothing priced on a page went unread, every price in
    the record is on the Chinese page."""
    bad = []
    rows = {lang: lang_rows(lang, texts[lang]) for lang in ("zh",) + L3}
    for lang in L3:
        for key in rows["zh"]:
            if [r[1] for r in rows[lang][key]] != [r[1] for r in rows["zh"][key]]:
                bad.append(f"{lang} {key}: prices differ from the Chinese page")
    for lang, n in N_PRICES.items():
        got = len(re.findall(r"NT\$[\d,]+", texts[lang]))
        if got != n:
            bad.append(f"{lang}: {got} prices on the page, {n} expected (a dish was added, dropped or reshaped)")
    zh = texts["zh"]
    for s in rec["sections"]:
        for it in s["items"]:
            for v in it["prices"].values():
                if f"NT${v:,}" not in zh and f"NT${v}" not in zh:
                    bad.append(f"price {v} of {it['name_zh']} is not on the Chinese page")
    if len(rec["sections"][0]["items"]) < 8 or len(rec["branches"]) != 3:
        bad.append("fewer sets or branches than on 2026-12-02")
    return bad
