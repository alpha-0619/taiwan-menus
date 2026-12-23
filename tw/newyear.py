"""2027 New Year dishes (年菜): a comparison page and one page per restaurant, built from data/newyear2027/*.json.
Each record is typed out by a person from what the restaurant posted itself on Facebook, with the date and a link to the
post (or, when its posts give no prices, from its own online shop, with the day we read it: 彭園; or from a notice on its own
website when the menu is only pictures there and its Facebook pages have not posted it, with the day we read it: 桃花源); no photo. What these pages add: the cost per person (the price, plus the service charge where the restaurant adds
one, divided by the number of people the restaurant gives), what the same dishes cost one by one, and the last day to
order, side by side. Nothing here is re-read by the daily job."""
import json
import re
from pathlib import Path

from tw.pages import GOAT, HOME, SITE_URL, esc, foot_links, head

DIR, YEAR = "nian-cai-2027", "2027"
URL = f"{SITE_URL}/{DIR}/"
EVE = "2027 年 2 月 5 日（五）"
CITIES = ("台北", "新北", "基隆", "桃園", "新竹", "苗栗", "台中", "彰化", "南投", "雲林", "嘉義", "台南", "高雄", "屏東", "宜蘭",
          "花蓮", "台東", "澎湖", "金門", "馬祖", "連鎖")  # 連鎖: a chain, picked up at any of its branches
AT = {"台北": "taipei", "新北": "new-taipei", "基隆": "keelung", "桃園": "taoyuan", "新竹": "hsinchu", "苗栗": "miaoli", "台中": "taichung",
      "彰化": "changhua", "南投": "nantou", "雲林": "yunlin", "嘉義": "chiayi", "台南": "tainan", "高雄": "kaohsiung", "屏東": "pingtung",
      "宜蘭": "yilan", "花蓮": "hualien", "台東": "taitung", "澎湖": "penghu", "金門": "kinmen", "馬祖": "matsu", "連鎖": "chains"}  # anchors on the comparison page
CSS = "h2{font-size:1.15rem;margin:1.5em 0 .4em} td:not(:first-child){text-align:right} .r{white-space:normal} th:not(:first-child){text-align:right}"


def load(root):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(root) / "data" / "newyear2027").glob("*.json"))]


def divide(a, b):
    """a / b to the nearest dollar, half up"""
    return (2 * a + b) // (2 * b)


def total(s):
    return divide(s["price"] * (100 + s["service"]), 100)


def each(s):
    """(lowest, highest) cost per person, or None where the restaurant does not say for how many the set is"""
    if s["people"] is None:
        return None
    if s["people"] == "each":
        return total(s), total(s)
    few, many = s["people"]
    return divide(total(s), many), divide(total(s), few)


def span(lo, hi):
    return f"{lo:,}" if lo == hi else f"{lo:,}–{hi:,}"


def people(s):
    if s["people"] is None:
        return "店家沒寫"
    return "每位" if s["people"] == "each" else f"{span(*s['people'])} 人份"


def price(s):
    return f"{s['price']:,} 元" + (f"＋{s['service']}%" if s["service"] else "")


def takeaway(s):
    return "外帶" in s["how"] or "宅配" in s["how"]


def vegetarian(s):
    return "素食" in s["name"]


def sold_out(s):
    return "已完售" in s["status"]


def one_by_one(rec, s):
    """What the dishes of a set cost when each is ordered alone, if the restaurant gives a price for every one of them
    (a dish marked （贈） is a present)."""
    alone = {it["name"]: it["price"] for g in rec["singles"] for it in g["items"]}
    dishes = [d for d in s["dishes"] if not d.endswith("（贈）")]
    return sum(alone[d] for d in dishes) if dishes and all(d in alone for d in dishes) else None


def singles_of(rec):
    return [it for g in rec["singles"] for it in g["items"]]


def table(headings, rows):
    return ('<div class="wrap"><table style="min-width:0">\n<thead><tr>' + "".join(f"<th>{h}</th>" for h in headings)
            + "</tr></thead>\n<tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
            + "</tbody></table></div>\n")


def when(s):
    """Where and when, and whether it is sold out, as small print under the name of a set."""
    return "<br>".join(f"<small>{esc(x)}</small>" for x in (s["how"], s["when"]) if x) + (f"<br><b>{esc(s['status'])}</b>" if s["status"] else "")


def cost(s):
    return f"{s['price']:,} 元<br><small>{people(s)}</small>" + (f"<br><small>另加 {s['service']}%</small>" if s["service"] else "")


def person(s):
    lo, hi = each(s) or (0, 0)
    return "—" if not hi else f"{lo:,} 元" if lo == hi else f'<span class="r">{lo:,}–{hi:,} 元</span>'  # a range may break over two lines


def from_price(rec):
    """The figure for the title: the cheapest set to take away that is not sold out, else the cheapest set, else the
    cheapest dish."""
    sets, one = [s for s in rec["sets"] if takeaway(s) and not sold_out(s)], singles_of(rec)
    if sets:
        s = min(sets, key=lambda x: (x["price"], "外帶" not in x["how"]))
        return f"{'外帶' if '外帶' in s['how'] else '宅配'}整組 {s['price']:,} 元起"
    if rec["sets"] and one:
        return f"外帶單點 {min(it['price'] for it in one):,} 元起、桌菜 {min(s['price'] for s in rec['sets']):,} 元起"
    if rec["sets"]:
        s = min(rec["sets"], key=lambda x: x["price"])
        return f"{'每位' if s['people'] == 'each' else '桌菜'} {s['price']:,} 元起"
    return f"單點 {min(it['price'] for it in one):,} 元起"


def summary(rec):
    out = ""
    if rec["sets"]:
        out += f"這家的 2027 年菜有 {len(rec['sets'])} 種組合：" + "；".join(
            f"{s['name']}，{people(s) if s['people'] else '店家沒寫幾人份'}，{price(s)}"
            + (f"（每人約 {span(*each(s))} 元）" if isinstance(s["people"], list) else "") for s in rec["sets"]) + "。"
    one = singles_of(rec)
    if one:
        lo, hi = min(it["price"] for it in one), max(it["price"] for it in one)
        out += f"單點 {len(one)} 樣，{span(lo, hi)} 元。"
    for s in rec["sets"]:
        alone = one_by_one(rec, s)
        if alone:
            out += f"{s['name']}的菜一道一道點是 {alone:,} 元，整組少 {alone - s['price']:,} 元。"
    if any(s["service"] for s in rec["sets"]):
        out += "內用要另加服務費，「每人約」已經加進去。"
    return out


def standing(rec, recs):
    """The section 跟其他 N 家比 (added 2026-12-23): how this restaurant stands against the others on this site, worked out
    from the same figures as the comparison page. Its cheapest set per person among the sets the restaurants have not said
    are sold out, takeaway and dine-in apart (ranked by cost per person, then price, then the page's address); the other
    restaurants in its city; its 佛跳牆 against everyone's; its last day to order against the others'. check_newyear.py
    works every figure out again from the transcriptions."""
    n, out = len(recs), []

    def fewer(k, unit, word):
        return f"比它{word}的有 {k} {unit}" if k else f"沒有比它{word}的"
    for pick, what in ((takeaway, "外帶整組"), (lambda s: not takeaway(s), "內用桌菜和套餐")):
        pool = sorted(((r, s) for r in recs for s in r["sets"] if pick(s) and s["people"] and not sold_out(s)),
                      key=lambda x: (each(x[1]), x[1]["price"], x[0]["slug"]))
        at = next((i for i, (r, _) in enumerate(pool) if r["slug"] == rec["slug"]), None)
        if at is not None:
            s = pool[at][1]
            out.append(f"{n} 家的{what}裡，有寫幾人份、店家沒說已完售的共 {len(pool)} 組，每人約 {min(each(x)[0] for _, x in pool):,} 到 "
                       f"{max(each(x)[1] for _, x in pool):,} 元。這家最便宜的是{esc(s['name'])}，每人約 {span(*each(s))} 元，照每人多少錢由低到高排第 {at + 1}。")
        elif any(pick(s) and s["people"] for s in rec["sets"]):
            out.append(f"這家有寫幾人份的{what}，店家說都已完售。")
        elif any(pick(s) for s in rec["sets"]):
            out.append(f"這家的{what}店家沒寫幾人份，算不出每人多少錢，所以沒有排。")
    same = sorted((r for r in recs if r["city"] == rec["city"] and r["slug"] != rec["slug"]), key=lambda r: r["slug"])
    town = "連鎖店" if rec["city"] == "連鎖" else rec["city"]
    out.append(f"{town}的 {YEAR} 年菜，我們還收了 {len(same)} 家：" + "、".join(
        f'<a href="../{r["slug"]}/">{esc(r["name_zh"])}</a>（{esc(from_price(r))}）' for r in same) + "。" if same
        else f"{town}的 {YEAR} 年菜，我們目前只收了這一家。")
    wall = [it["price"] for r in recs for it in singles_of(r) if "佛跳牆" in it["name"]]
    mine = [it for it in singles_of(rec) if "佛跳牆" in it["name"]]
    if mine:
        out.append(f"{n} 家的單點裡有 {len(wall)} 道佛跳牆，{min(wall):,} 到 {max(wall):,} 元，份量各家不同。" + "".join(
            f"這家的{esc(it['name'])} {it['price']:,} 元，{fewer(sum(p < it['price'] for p in wall), '道', '便宜')}、"
            f"{fewer(sum(p > it['price'] for p in wall), '道', '貴')}。" for it in mine))
    if rec.get("deadline"):
        day = re.search(r"\d{4}-\d\d-\d\d", rec["deadline"])[0]
        days = [re.search(r"\d{4}-\d\d-\d\d", r["deadline"])[0] for r in recs if r.get("deadline")]
        out.append(f"{n} 家裡有寫最晚訂購日的 {len(days)} 家，這家是 {day}，"
                   f"{fewer(sum(d < day for d in days), '家', '早截止')}、{fewer(sum(d > day for d in days), '家', '晚')}。")
    return (f'<h2 id="compare">跟其他 {n - 1} 家比</h2>\n' + "".join(f"<p>{x}</p>\n" for x in out)
            + f"<p><small>這一段是 Menu Check 用收錄的 {n} 家店家自己公布的價錢算的，有加服務費的已經加進去；"
            "收的店變多或店家改價、說已完售，名次就會跟著變。</small></p>\n")


SHOPS = ("https://pengyuan.waca.ec/",)  # a restaurant's own online shop, the source when its posts give no prices (彭園, 2026-12-17)
SITES = ("https://www.peach-restaurant.com.tw/",)  # a restaurant's own website: notices whose menus are pictures, not on its Facebook pages (桃花源, 2026-12-20)


def kind(url):
    return "shop" if url.startswith(SHOPS) else "site" if url.startswith(SITES) else "post"


def source(rec):
    return kind(rec["posts"][0]["url"])


def said(rec):
    """'店家 2026-11-22 公布' for a Facebook post (the day it was posted); '店家網路商店 2026-12-17 讀' for a shop and
    '店家官網 2026-12-20 讀' for a website (the day we read it)"""
    day = rec["posts"][0]["date"]
    return {"shop": f"店家網路商店 {day} 讀", "site": f"店家官網 {day} 讀", "post": f"店家 {day} 公布"}[source(rec)]


def posts_text(rec):
    label = {"shop": "讀的商品頁", "site": "讀的公告", "post": "的貼文"}
    return "、".join(f'<a href="{esc(p["url"])}" rel="nofollow">{p["date"]} {label[kind(p["url"])]}</a>' for p in rec["posts"])


def shop(rec, recs, menu_page):
    name, day = rec["name_zh"], rec["checked"]
    info = "．".join([esc(rec["address"]), f"電話 {esc(rec['phone'])}"] + ([f"營業時間 {esc(rec['hours'])}"] if rec.get("hours") else []))
    offers = [{"@type": "MenuItem", "name": s["name"] + ("" if s["people"] is None else f"（{people(s)}）"), "description": "、".join(s["dishes"]),
               "offers": {"@type": "Offer", "price": s["price"], "priceCurrency": "TWD",
                          **({"availability": "https://schema.org/SoldOut"} if sold_out(s) else {})}} for s in rec["sets"]]
    offers += [{"@type": "MenuItem", "name": it["name"], "offers": {"@type": "Offer", "price": it["price"], "priceCurrency": "TWD"}}
               for it in singles_of(rec)]
    ld = {"@context": "https://schema.org", "@type": "Menu", "name": f"{name} {YEAR} 年菜", "inLanguage": "zh-TW",
          "url": f"{URL}{rec['slug']}/", "hasMenuItem": offers}
    lead = from_price(rec)
    body = ""
    if rec["sets"]:
        body += table(("組合", "每人約", "價錢"), [(f"{esc(s['name'])}<br>{when(s)}", person(s), cost(s)) for s in rec["sets"]])
        for s in rec["sets"]:
            body += (f"<h2>{esc(s['name'])}：{people(s) + '，' if s['people'] else ''}{price(s)}</h2>\n<ul>"
                     + "".join(f"<li>{esc(d)}</li>" for d in s["dishes"]) + "</ul>\n")
    for g in rec["singles"]:
        body += f"<h2>{esc(g['title'])}</h2>\n" + table(("品項", "價錢（新台幣）"), [
            (esc(it["name"]) + (f"<br><small>{esc(it['note'])}</small>" if it.get("note") else ""), f"{it['price']:,}") for it in g["items"]])
    also = (f'<p><a href="../../{rec["slug"]}/">{esc(name)}平常的菜單價格</a></p>\n' if menu_page else "")
    others = " · ".join(f'<a href="../{r["slug"]}/">{esc(r["name_zh"])}</a>' for r in recs if r["slug"] != rec["slug"])
    return (head(f"{name} {YEAR} 年菜菜單價格：{lead}（店家公布，{day} 查證）| Menu Check",
                 f"{rec['city']}{name} {YEAR} 年菜：{lead}，每一組有哪些菜、幾人份、每人約多少錢、什麼時候取餐、怎麼訂。"
                 f"照店家自己{ {'shop': '網路商店上的價錢', 'site': '官網公告的菜單', 'post': '在臉書公布的菜單'}[source(rec)] }抄成文字，{day} 查證。", ld, css=CSS)
            + f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../../">台灣菜單</a> › <a href="../">{YEAR} 年菜價格比較</a></p>\n'
            + f"<h1>{esc(name)} {YEAR} 年菜菜單與價格</h1>\n<p class=\"meta\">{info}</p>\n"
            + f'<p class="meta">照店家自己{ {"shop": "網路商店上", "site": "官網上", "post": "在臉書"}[source(rec)] } {posts_text(rec)}抄成文字，{day} 查證．價錢、數量、還能不能訂，以店家為準</p>\n'
            + f"<p>{esc(summary(rec))}</p>\n<p><b>怎麼訂：</b>{esc(rec['order'])}</p>\n"
            + (f"<p><b>最晚訂購：</b>{esc(rec['deadline'])}</p>\n" if rec.get("deadline") else "")
            + (f"<p>{esc(rec['note'])}</p>\n" if rec.get("note") else "") + standing(rec, recs) + body + also
            + f'<h2>其他店家的 {YEAR} 年菜</h2>\n<p><a href="../">{YEAR} 年菜價格比較（{len(recs)} 家）</a></p>\n<p>{others}</p>\n'
            + "<p><small>本頁只放文字，不放店家照片。「每人約」是價錢除以店家寫的人數，四捨五入到元。"
            + f"Menu Check 不是{esc(name)}的官方網站，跟店家沒有合作關係。</small></p>\n"
            + foot_links() + f"</main>{GOAT}</body></html>\n")


def hub(recs):
    days = sorted({r["checked"] for r in recs})
    day = days[0] if len(days) == 1 else f"{days[0]} 到 {days[-1]}"  # the restaurants were not all read on the same day
    link = {r["slug"]: f'<a href="{r["slug"]}/">{esc(r["name_zh"])}</a>（{r["city"]}）' for r in recs}
    every = [(r, s) for r in recs for s in r["sets"]]
    sized = sorted(((r, s) for r, s in every if takeaway(s) and s["people"]), key=lambda x: (sold_out(x[1]), each(x[1]), x[1]["price"], x[0]["slug"]))
    bare = sorted(((r, s) for r, s in every if takeaway(s) and not s["people"]), key=lambda x: (x[1]["price"], x[0]["slug"]))
    sit = sorted(((r, s) for r, s in every if not takeaway(s)), key=lambda x: (each(x[1]) or (10**9,), x[0]["slug"]))
    wall = sorted(((r, it) for r in recs for it in singles_of(r) if "佛跳牆" in it["name"]), key=lambda x: (x[1]["price"], x[0]["slug"]))
    late = sorted((re.search(r"\d{4}-\d\d-\d\d", r["deadline"])[0], r["slug"], r["deadline"]) for r in recs if r.get("deadline"))
    left = [s for _, s in sized if not sold_out(s)]
    lo, hi = min(each(s)[0] for s in left), max(each(s)[1] for s in left)
    assert sized and bare and sit and wall and all(r["city"] in CITIES for r in recs)
    here = [(c, [r for r in recs if r["city"] == c]) for c in CITIES if any(r["city"] == c for r in recs)]
    cities = "、".join(c for c, _ in here if c != "連鎖")
    few = [(r, s) for r, s in sized if s["people"] != "each" and s["people"][1] <= 6 and not sold_out(s)]
    green = sorted(((r, s) for r, s in every if vegetarian(s)), key=lambda x: (sold_out(x[1]), each(x[1]) or (10**9,), x[1]["price"], x[0]["slug"]))
    places = ["臉書"] + [w for w, k in (("網路商店", "shop"), ("官網", "site")) if any(source(r) == k for r in recs)]
    where = places[0] if len(places) == 1 else "、".join(places[:-1]) + "或" + places[-1]  # 臉書 / 臉書或網路商店 / 臉書、網路商店或官網
    out = head(f"{YEAR} 年菜外帶價格比較：{len(recs)} 家餐廳公布的菜單，每人約 {lo:,}–{hi:,} 元 | Menu Check",
               f"{cities} {len(recs)} 家餐廳自己公布的 {YEAR} 年菜菜單抄成文字，排在一起比：幾人份、多少錢、每人約多少、取餐日、最晚哪天訂，"
               f"佛跳牆單點 {span(wall[0][1]['price'], wall[-1][1]['price'])} 元。{day} 查證。", css=CSS, og=(URL, URL + "og.png"))
    out += (f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../">台灣菜單</a></p>\n<h1>{YEAR} 年菜價格比較：{len(recs)} 家餐廳公布的菜單</h1>\n'
            f'<p class="meta">{cities}．照每家餐廳自己在{where}公布的菜單抄成文字，{day} 查證．除夕是 {EVE}</p>\n'
            f"<p>外帶整組裡，店家有寫幾人份的有 {len(sized)} 組"
            + (f"（{len(sized) - len(left)} 組店家說已完售）" if len(left) < len(sized) else "")
            + f"，還能訂的每人約 {lo:,} 到 {hi:,} 元；沒寫幾人份的有 {len(bare)} 組，"
            f"{bare[0][1]['price']:,} 到 {bare[-1][1]['price']:,} 元。佛跳牆單點 {wall[0][1]['price']:,} 到 {wall[-1][1]['price']:,} 元。"
            "點店名看那一組有哪些菜、怎麼訂。</p>\n")
    out += ("<p><b>照地區看：</b>" + " · ".join(f'<a href="#{AT[c]}">{c}年菜（{len(rs)} 家）</a>' for c, rs in here)
            + f' · <a href="#vegetarian">素食年菜（{len({r["slug"] for r, _ in green})} 家）</a> · <a href="#small-family">小家庭年菜（{len(few)} 組）</a></p>\n')
    row = lambda r, s: f"{link[r['slug']]}<br>{esc(s['name'])}<br>{when(s)}"  # noqa: E731
    out += "<h2>外帶整組：有寫幾人份，照每人多少錢排</h2>\n" + table(("餐廳、組合", "每人約", "價錢"), [(row(r, s), person(s), cost(s)) for r, s in sized])
    out += "<h2>外帶整組：店家沒寫幾人份，照價錢排</h2>\n" + table(("餐廳、組合", "價錢", "分開點"), [
        (row(r, s), f"{price(s)}<br><small>{sum(not d.endswith('（贈）') for d in s['dishes'])} 道</small>",
         f"{one_by_one(r, s):,} 元" if one_by_one(r, s) else "—") for r, s in bare])
    out += "<h2>內用桌菜和套餐，照每人多少錢排</h2>\n<p>有加服務費的，「每人約」已經加進去。</p>\n" + table(
        ("餐廳、組合", "每人約", "價錢"), [(row(r, s), person(s), cost(s)) for r, s in sit])
    out += "<h2>佛跳牆單點多少錢</h2>\n" + table(("餐廳、品項", "價錢（新台幣）"), [(f"{link[r['slug']]}<br>{esc(it['name'])}", f"{it['price']:,}") for r, it in wall])
    out += "<h2>最晚哪天訂</h2>\n<ul>" + "".join(
        f'<li>{esc(text)}：<a href="{slug}/">{esc(next(r["name_zh"] for r in recs if r["slug"] == slug))}</a></li>' for _, slug, text in late) + "</ul>\n"
    out += f"<p>其他 {len(recs) - len(late)} 家公布的菜單沒寫截止日，要打電話問。</p>\n"
    out += '<h2 id="vegetarian">素食年菜，照每人多少錢排</h2>\n' + table(("餐廳、組合", "每人約", "價錢"), [(row(r, s), person(s), cost(s)) for r, s in green])
    out += ('<h2 id="small-family">小家庭年菜：6 人份以下還能訂的外帶，照每人多少錢排</h2>\n'
            + table(("餐廳、組合", "每人約", "價錢"), [(row(r, s), person(s), cost(s)) for r, s in few]))
    for c, rs in here:
        out += f'<h2 id="{AT[c]}">{c}年菜：{len(rs)} 家餐廳的菜單</h2>\n<ul>' + "".join(
            f'<li><a href="{r["slug"]}/">{esc(r["name_zh"])} {YEAR} 年菜</a> <small>（{r["city"]}，{from_price(r)}，{said(r)}）</small></li>'
            for r in sorted(rs, key=lambda r: r["slug"])) + "</ul>\n"
    out += ("<p><small>「每人約」是價錢除以店家寫的人數，四捨五入到元；「分開點」是同樣的菜用店家的單點價加起來，店家有寫每道單價才算得出來。只放文字，不放店家照片；價錢、數量、還能不能訂，以店家為準。"
            "Menu Check 不是這些店家的官方網站，跟店家沒有合作關係。</small></p>\n")
    return out + foot_links() + f"</main>{GOAT}</body></html>\n"


def build(docs, recs, menu_slugs):
    """Write the pages; returns [(url, date)] for the sitemap, the comparison first."""
    if not recs:
        return []
    out = Path(docs) / DIR
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(hub(recs), encoding="utf-8", newline="\n")
    for r in recs:
        (out / r["slug"]).mkdir(exist_ok=True)
        (out / r["slug"] / "index.html").write_text(shop(r, recs, r["slug"] in menu_slugs), encoding="utf-8", newline="\n")
    return [(URL, max(r["checked"] for r in recs))] + [(f"{URL}{r['slug']}/", r["checked"]) for r in recs]


def shop_line(rec, recs):
    """The line on a restaurant's everyday page: its own New Year menu, or the note typed for it, or nothing."""
    mine = next((r for r in recs if r["slug"] == rec["slug"]), None)
    if mine:
        return f'<p><a href="../{DIR}/{mine["slug"]}/">{esc(mine["name_zh"])} {YEAR} 年菜菜單與價格</a>（{said(mine)}，{from_price(mine)}）</p>\n'
    if rec.get("newyear_note") and recs:
        return f'<p>{esc(rec["newyear_note"])} <a href="../{DIR}/">{YEAR} 年菜價格比較（{len(recs)} 家）</a></p>\n'
    return ""


def home_line(recs):
    return (f'<p><a href="{DIR}/">{YEAR} 年菜價格比較</a>：{len(recs)} 家餐廳自己公布的年菜菜單，幾人份、每人多少錢、最晚哪天訂。</p>\n' if recs else "")


def llms(recs):
    return "".join([f"- [{YEAR} 年菜價格比較]({URL}): {len(recs)} 家餐廳自己公布的 {YEAR} 年菜菜單，幾人份、每人多少錢\n"] +
                   [f"- [{r['name_zh']} {YEAR} 年菜]({URL}{r['slug']}/): 店家公布的年菜菜單（{r['checked']} 查證）\n" for r in recs]) if recs else ""
