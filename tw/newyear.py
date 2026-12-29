"""2027 New Year dishes (年菜): a comparison page, one page per county (tw/ny_county.py) and a page for each restaurant in
data/newyear2027_own.txt, built from data/newyear2027/*.json.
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
ANALYSIS = "price-analysis"  # the page 2027 年菜價格分析, under the comparison page (2026-12-23)
URL = f"{SITE_URL}/{DIR}/"
EVE = "2027 年 2 月 5 日（五）"
CITIES = ("台北", "新北", "基隆", "桃園", "新竹", "苗栗", "台中", "彰化", "南投", "雲林", "嘉義", "台南", "高雄", "屏東", "宜蘭",
          "花蓮", "台東", "澎湖", "金門", "馬祖", "連鎖")  # 連鎖: a chain, picked up at any of its branches
AT = {"台北": "taipei", "新北": "new-taipei", "基隆": "keelung", "桃園": "taoyuan", "新竹": "hsinchu", "苗栗": "miaoli", "台中": "taichung",
      "彰化": "changhua", "南投": "nantou", "雲林": "yunlin", "嘉義": "chiayi", "台南": "tainan", "高雄": "kaohsiung", "屏東": "pingtung",
      "宜蘭": "yilan", "花蓮": "hualien", "台東": "taitung", "澎湖": "penghu", "金門": "kinmen", "馬祖": "matsu", "連鎖": "chains"}  # anchors on the comparison page
CSS = "h2{font-size:1.15rem;margin:1.5em 0 .4em} td:not(:first-child){text-align:right} .r{white-space:normal} th:not(:first-child){text-align:right}"


def load(root):
    """Every record; own: it has a page of its own (else it is a part of the page of its county, 2026-12-28); guide: what
    we wrote about it (tw/ny_guide.py), only for those with a page of their own."""
    data = Path(root) / "data"
    own = set((data / "newyear2027_own.txt").read_text(encoding="utf-8").split())
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((data / "newyear2027").glob("*.json"))]
    assert own <= {r["slug"] for r in recs} and not {r["slug"] for r in recs} & {*AT.values(), ANALYSIS}
    for r in recs:
        r["own"] = r["slug"] in own
        if r["own"]:
            r["guide"] = (data / "newyear2027_guide" / f"{r['slug']}.txt").read_text(encoding="utf-8")
            menu = data / f"{r['slug']}.json"  # its ordinary menu, when the site has that too
            r["menu"] = json.loads(menu.read_text(encoding="utf-8")) if menu.exists() else None
    return recs


def href(rec, base=""):
    """Where the New Year menu of a restaurant is, from a page whose way to the comparison page is base"""
    return f"{base}{rec['slug']}/" if rec["own"] else f"{base}{AT[rec['city']]}/#{rec['slug']}"


def divide(a, b):
    """a / b to the nearest dollar, half up"""
    return (2 * a + b) // (2 * b)


def total(s):
    return divide(s["price"] * (100 + s["service"]), 100)


def had(s, inside):
    """The set as it costs one way, eaten there or not. Some restaurants add the service charge only to eat in: that percent
    is in service_in, and service (to take away) is 0 (2026-12-28)."""
    return {**{k: v for k, v in s.items() if k != "service_in"}, "service": s.get("service_in", s["service"]) if inside else s["service"]}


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
    return f"{s['price']:,} 元" + (f"＋{s['service']}%" if s["service"] else "") + (f"，內用＋{s['service_in']}%" if "service_in" in s else "")


def extra(s):
    """The service charge, as small print under a price"""
    return "".join(f"<br><small>{w}另加 {k}%</small>" for w, k in (("", s["service"]), ("內用<br>", s.get("service_in"))) if k)


def unsaid(s):
    """the restaurant does not say whether the set is to eat in or to take away (春金, 2026-12-28)"""
    return s["how"].startswith("店家沒寫")


def takeaway(s):
    return not unsaid(s) and ("外帶" in s["how"] or "宅配" in s["how"])


def dine_in(s):
    return not unsaid(s) and not takeaway(s)


def vegetarian(s):
    return "素食" in s["name"]


def sold_out(s):
    return "已完售" in s["status"]


def one_by_one(rec, s):
    """What the dishes of a set cost when each is ordered alone, if the restaurant gives a price for every one of them and
    sells every one of them alone (a dish marked （贈） is a present; one noted 不單賣 cannot be ordered alone, 2026-12-23)."""
    alone = {it["name"]: it for g in rec["singles"] for it in g["items"]}
    dishes = [d for d in s["dishes"] if not d.endswith("（贈）")]
    if not dishes or not all(d in alone for d in dishes) or any("不單賣" in alone[d].get("note", "") for d in dishes):
        return None
    return sum(alone[d]["price"] for d in dishes)


def saving(alone, price):
    """How a set compares with its dishes one by one, in the table of the analysis page (the same price: 宜辦桌王, 2026-12-28)."""
    if alone <= price:
        return f"多 {price - alone:,} 元" if alone < price else "一樣"
    c = 100 * (alone - price) // alone  # percent, rounded down
    return f"少 {alone - price:,} 元（{f'{c}%' if c else '不到 1%'}）"


def singles_of(rec, only=None):
    """Every priced dish; only=True those sold alone, only=False those with just a price printed next to them inside a set
    (the title of the group says 標價: the restaurant does not say the dish can be ordered alone, 2026-12-28)."""
    return [it for g in rec["singles"] if only is None or only == ("標價" not in g["title"]) for it in g["items"]]


def sold_as(g):
    """The word in front of 單點 for a group of dishes, from its title: 內用 when it says so (萬珍樓, 2026-12-28); 宅配 when
    it says that and neither 外帶 nor 自取 (白玉樓, 2026-12-28); else 外帶."""
    t = g["title"]
    return "內用" if "內用" in t else "宅配" if "宅配" in t and "外帶" not in t and "自取" not in t else "外帶"


def table(headings, rows):
    return ('<div class="wrap"><table style="min-width:0">\n<thead><tr>' + "".join(f"<th>{h}</th>" for h in headings)
            + "</tr></thead>\n<tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
            + "</tbody></table></div>\n")


def when(s):
    """Where and when, and whether it is sold out, as small print under the name of a set."""
    return "<br>".join(f"<small>{esc(x)}</small>" for x in (s["how"], s["when"]) if x) + (f"<br><b>{esc(s['status'])}</b>" if s["status"] else "")


def cost(s):
    return f"{s['price']:,} 元<br><small>{people(s)}</small>" + extra(s)


def person(s):
    if "service_in" in s and s["people"]:
        return "<br>".join(f"<small>{w}</small> {person(had(s, w == '內用'))}" for w in ("外帶", "內用"))
    lo, hi = each(s) or (0, 0)
    return "—" if not hi else f"{lo:,} 元" if lo == hi else f'<span class="r">{lo:,}–{hi:,} 元</span>'  # a range may break over two lines


def from_price(rec):
    """The figure for the title: 店家說已額滿 when the restaurant has said it takes no more orders at all (@closed,
    2026-12-23); else the cheapest set to take away that is not sold out; else the cheapest dish and the cheapest set to eat
    in that is not sold out; else that set; else the cheapest dish, saying every set is sold out; else just that."""
    if rec.get("closed"):
        return "店家說已額滿"
    left, one = [s for s in rec["sets"] if not sold_out(s)], singles_of(rec, True)
    sets = [s for s in left if takeaway(s)]
    if sets:
        s = min(sets, key=lambda x: (x["price"], "外帶" not in x["how"]))
        return f"{'外帶' if '外帶' in s['how'] else '宅配'}整組 {s['price']:,} 元起"
    ask = [s["price"] for s in left if unsaid(s)]
    if ask:
        return f"整組 {min(ask):,} 元起"
    go = [(it["price"], sold_as(g) == "宅配") for g in rec["singles"] if "標價" not in g["title"] and sold_as(g) != "內用" for it in g["items"]]
    if left and go:
        low, ship = min(go)
        return f"{'宅配' if ship else '外帶'}單點 {low:,} 元起、桌菜 {min(s['price'] for s in left):,} 元起"
    if left:
        s = min(left, key=lambda x: x["price"])
        return f"{'每位' if s['people'] == 'each' else '桌菜'} {s['price']:,} 元起"
    if one:
        return f"單點 {min(it['price'] for it in one):,} 元起" + ("，整組都已完售" if rec["sets"] else "")
    return "整組都已完售"


def summary(rec):
    out = ""
    if rec["sets"]:
        out += f"這家的 2027 年菜有 {len(rec['sets'])} 種組合：" + "；".join(
            f"{s['name']}，{people(s) if s['people'] else '店家沒寫幾人份'}，{price(s)}"
            + (f"（每人約 {span(*each(s))} 元" + (f"，內用 {span(*each(had(s, True)))} 元" if "service_in" in s else "") + "）" if isinstance(s["people"], list) else "")
            for s in rec["sets"]) + "。"
    eat = [it for g in rec["singles"] if "標價" not in g["title"] and sold_as(g) == "內用" for it in g["items"]]
    for one, words in (([it for it in singles_of(rec, True) if not any(it is x for x in eat)], "單點 {} 樣，{} 元。"), (eat, "內用單點 {} 樣，{} 元。"),
                       (singles_of(rec, False), "菜單上標了 {} 道菜的價錢，{} 元，能不能單點要問店家。")):
        if one:
            out += words.format(len(one), span(min(it["price"] for it in one), max(it["price"] for it in one)))
    for s in rec["sets"]:
        alone = one_by_one(rec, s)
        if alone:
            less = alone - s["price"]
            out += f"{s['name']}每道菜的價錢加起來是 {alone:,} 元，" + (
                f"整組少 {less:,} 元。" if less > 0 else f"整組反而多 {-less:,} 元。" if less else "跟整組一樣。")
    if any(s["service"] for s in rec["sets"]):
        out += "內用要另加服務費，「每人約」已經加進去。"
    elif any("service_in" in s for s in rec["sets"]):
        out += "內用要另加服務費，內用的「每人約」已經加進去。"
    return out


def fewer(k, unit, word):
    return f"比它{word}的有 {k} {unit}" if k else f"沒有比它{word}的"


def standing(rec, recs):
    """The section 跟其他 N 家比 (2026-12-23): this restaurant's cheapest set per person, takeaway and dine-in apart, against
    every set of the same kind with a number of people that no restaurant has said is sold out (compared by the middle of
    the range, as on the analysis page), and its last day to order against the others'.
    check_newyear.py works every figure out again from the transcriptions."""
    n, out = len(recs), []
    for pick, what in ((takeaway, "外帶整組"), (dine_in, "內用桌菜和套餐")):
        pool = [s for r in recs for s in r["sets"] if pick(s) and s["people"] and not sold_out(s)]
        mine = sorted((s for s in rec["sets"] if pick(s) and s["people"] and not sold_out(s)), key=lambda s: (mid(s), s["price"]))
        if mine:
            s, m = mine[0], mid(mine[0])
            out.append(f"這家還能訂、有寫幾人份的{what}裡，最便宜的是{esc(s['name'])}，每人約 {span(*each(s))} 元。{n} 家同樣的 {len(pool)} 組裡，"
                       f"每人{fewer(sum(mid(x) < m for x in pool), '組', '便宜')}、{fewer(sum(mid(x) > m for x in pool), '組', '貴')}。")
    if rec.get("deadline"):
        day = re.search(r"\d{4}-\d\d-\d\d", rec["deadline"])[0]
        days = [re.search(r"\d{4}-\d\d-\d\d", r["deadline"])[0] for r in recs if r.get("deadline")]
        out.append(f"{n} 家裡有寫最晚訂購日的 {len(days)} 家，這家是 {day}，"
                   f"{fewer(sum(d < day for d in days), '家', '早截止')}、{fewer(sum(d > day for d in days), '家', '晚')}。")
    return (f'<h2 id="compare">跟其他 {n - 1} 家比</h2>\n' + "".join(f"<p>{x}</p>\n" for x in out)
            + f"<p><small>這一段用收錄的 {n} 家店家自己公布的價錢算：每人約是價錢（有服務費的加進去）除以店家寫的人數，寫一個範圍的用中間算。</small></p>\n") if out else ""


SHOPS = ("https://pengyuan.waca.ec/",)  # a restaurant's own online shop, the source when its posts give no prices (彭園, 2026-12-17)
SITES = ("https://www.peach-restaurant.com.tw/", "https://suhung.com.tw/")  # a restaurant's own website: menus that are pictures there and not on its Facebook pages (桃花源, 2026-12-20; 蘇杭, 2026-12-28)


def kind(url):
    return "shop" if url.startswith(SHOPS) else "site" if url.startswith(SITES) else "post"


def source(rec):
    return kind(rec["posts"][0]["url"])


def both(rec):
    """a restaurant whose menus are on its own website and, some of them, in its Facebook posts too (桃花源, 2026-12-29)"""
    return {kind(p["url"]) for p in rec["posts"]} == {"site", "post"}


def said(rec):
    """'店家 2026-11-22 公布' for a Facebook post (the day it was posted); '店家網路商店 2026-12-17 讀' for a shop and
    '店家官網 2026-12-20 讀' for a website (the day we read it)"""
    day = rec["posts"][0]["date"]
    return {"shop": f"店家網路商店 {day} 讀", "site": f"店家官網 {day} 讀", "post": f"店家 {day} 公布"}[source(rec)]


def posts_text(rec):
    label = {"shop": "讀的商品頁", "site": "讀的公告", "post": "的貼文"}
    return "、".join(f'<a href="{esc(p["url"])}" rel="nofollow">{p["date"]} {label[kind(p["url"])]}</a>' for p in rec["posts"])


def shop(rec, recs, menu_page):
    from tw import ny_guide  # it uses this module's figures
    name, day = rec["name_zh"], rec["checked"]
    info = "．".join([esc(rec["address"]), f"電話 {esc(rec['phone'])}"] + ([f"營業時間 {esc(rec['hours'])}"] if rec.get("hours") else []))
    offers = [{"@type": "MenuItem", "name": s["name"] + ("" if s["people"] is None else f"（{people(s)}）"), "description": "、".join(s["dishes"]),
               "offers": {"@type": "Offer", "price": s["price"], "priceCurrency": "TWD",
                          **({"availability": "https://schema.org/SoldOut"} if sold_out(s) else {})}} for s in rec["sets"]]
    offers += [{"@type": "MenuItem", "name": it["name"], "offers": {"@type": "Offer", "price": it["price"], "priceCurrency": "TWD",
                                                                **({"availability": "https://schema.org/SoldOut"} if rec.get("closed") else {})}}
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
    town = "連鎖餐廳" if rec["city"] == "連鎖" else rec["city"]
    same = sum(r["city"] == rec["city"] for r in recs) - 1
    return (head(f"{name} {YEAR} 年菜菜單價格：{lead}（店家公布，{day} 查證）| Menu Check",
                 f"{rec['city']}{name} {YEAR} 年菜：{lead}，每一組有哪些菜、幾人份、每人約多少錢、什麼時候取餐、怎麼訂。"
                 f"照店家自己{'在官網和臉書公布的菜單' if both(rec) else {'shop': '網路商店上的價錢', 'site': '官網公告的菜單', 'post': '在臉書公布的菜單'}[source(rec)]}抄成文字，{day} 查證。", ld, css=CSS)
            + f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../../">台灣菜單</a> › <a href="../">{YEAR} 年菜價格比較</a></p>\n'
            + f"<h1>{esc(name)} {YEAR} 年菜菜單與價格</h1>\n<p class=\"meta\">{info}</p>\n"
            + f'<p class="meta">照店家自己{"在官網和臉書上" if both(rec) else {"shop": "網路商店上", "site": "官網上", "post": "在臉書"}[source(rec)]} {posts_text(rec)}抄成文字，{day} 查證．價錢、數量、還能不能訂，以店家為準</p>\n'
            + f"<p>{esc(summary(rec))}</p>\n<p><b>怎麼訂：</b>{esc(rec['order'])}</p>\n"
            + (f"<p><b>最晚訂購：</b>{esc(rec['deadline'])}</p>\n" if rec.get("deadline") else "")
            + (f"<p>{esc(rec['note'])}</p>\n" if rec.get("note") else "") + ny_guide.before(rec, recs) + body + ny_guide.after(rec, recs) + also + standing(rec, recs)
            + f'<h2>看別家</h2>\n<p><a href="../{AT[rec["city"]]}/">{town}其他 {same} 家 {YEAR} 年菜</a> · <a href="../">{YEAR} 年菜價格比較（{len(recs)} 家，輸入人數就算）</a></p>\n'
            + "<p><small>本頁只放文字，不放店家照片。「每人約」是價錢除以店家寫的人數，四捨五入到元。"
            + f"Menu Check 不是{esc(name)}的官方網站，跟店家沒有合作關係。</small></p>\n"
            + foot_links() + f"</main>{GOAT}</body></html>\n")


def hub(recs):
    """The comparison page (rebuilt 2026-12-28): the tool that works out the cost for the reader's own number of people, a line
    per county, the cheapest sets for each number of people, then what cuts across counties (佛跳牆, last days, vegetarian).
    Every set of every restaurant is on the page of its county."""
    from tw import ny_county as nc  # it uses this module's figures
    n, day = len(recs), checked_days(recs)
    link = {r["slug"]: f'<a href="{href(r)}">{esc(r["name_zh"])}</a>（{r["city"]}）' for r in recs}
    every = [(r, s) for r in recs for s in r["sets"]]
    left = [s for _, s in every if takeaway(s) and s["people"] and not sold_out(s)]
    lo, hi = min(each(s)[0] for s in left), max(each(s)[1] for s in left)
    ta, di = nc.open_sets(recs, takeaway), nc.open_sets(recs, nc.eat_in)
    wall = sorted(((r, it) for r in recs for it in singles_of(r, True) if "佛跳牆" in it["name"]), key=lambda x: (x[1]["price"], x[0]["slug"]))
    late = sorted((re.search(r"\d{4}-\d\d-\d\d", r["deadline"])[0], r["slug"], r["deadline"]) for r in recs if r.get("deadline"))
    green = sorted(((r, s) for r, s in every if vegetarian(s)), key=lambda x: (sold_out(x[1]), each(x[1]) or (10**9,), x[1]["price"], x[0]["slug"]))
    assert ta and di and wall and all(r["city"] in CITIES for r in recs)
    here = [(c, [r for r in recs if r["city"] == c]) for c in CITIES if any(r["city"] == c for r in recs)]
    cities = "、".join(c for c, _ in here if c != "連鎖")
    of = lambda rows, i: middle([mid(s) for _, s in rows if nc.band(s) == i])  # noqa: E731
    out = head(f"{YEAR} 年菜外帶價格比較：{n} 家餐廳公布的菜單，每人約 {lo:,}–{hi:,} 元 | Menu Check",
               f"輸入你家幾個人，直接算出 {n} 家餐廳哪一組年菜最便宜。{cities}，照餐廳自己公布的 {YEAR} 年菜菜單：幾人份、每人約多少、取餐日、最晚哪天訂，"
               f"佛跳牆單點 {span(wall[0][1]['price'], wall[-1][1]['price'])} 元。{day} 查證。", css=nc.CSS, og=(URL, URL + "og.png"))
    out += (f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../">台灣菜單</a></p>\n<h1>{YEAR} 年菜價格比較：{n} 家餐廳公布的菜單</h1>\n'
            f'<p class="meta">{cities}．照每家餐廳自己在{where_from(recs)}公布的菜單抄成文字，{day} 查證．除夕是 {EVE}</p>\n'
            f"<p>照這 {n} 家的菜單算：外帶 10 人份，排在正中間的每人約 {of(ta, 3):,} 元；5 到 6 人份每人約 {of(ta, 1):,} 元；"
            f"在餐廳吃，10 個人一桌每人約 {of(di, 3):,} 元（店家有寫的服務費算進去）。人多的那一組，每人通常比較便宜。</p>\n")
    out += nc.picker(recs, "")
    rows = []
    for c, rs in here:
        mine = [x for x in ta if x[0]["city"] == c]
        ten = [mid(s) for _, s in mine if nc.band(s) == 3]
        low = nc.cheapest(mine)[:1]
        rows.append((f'<a href="{AT[c]}/">{"連鎖餐廳" if c == "連鎖" else c}年菜</a><br><small>{len(rs)} 家</small>', f"{middle(ten):,} 元" if ten else "—",
                     f"{span(*each(low[0][1]))} 元<br><small>{people(low[0][1])}</small>" if low else "—"))
    out += ("<h2>照縣市看：每一家的菜、怎麼訂都在裡面</h2>\n" + table(("縣市", "外帶 10 人份<br>每人中間", "外帶每人<br>最便宜"), rows)
            + f'<p><a href="{ANALYSIS}/">{YEAR} 年菜價格分析</a>：外帶和內用每人大概多少錢、幾人份最多、整組比分開點省多少、哪些已經賣完。</p>\n')
    out += '<h2 id="small-family">外帶：照人數看每人多少錢</h2>\n' + nc.by_people(ta, "", 10, "外帶")
    bare = sorted(s["price"] for _, s in every if takeaway(s) and not s["people"] and not sold_out(s))
    out += f"<p>另外 {len(bare)} 組外帶店家沒寫幾人份，{bare[0]:,} 到 {bare[-1]:,} 元，在各縣市那頁；訂之前先問幾個人吃。</p>\n"
    out += "<h2>在餐廳吃：照人數看每人多少錢</h2>\n" + nc.CHARGED + nc.by_people(di, "", 10, "內用")
    dish = [(f"{link[r['slug']]}<br>{esc(it['name'])}", f"{it['price']:,}") for r, it in wall]
    out += (f"<h2>佛跳牆單點多少錢</h2>\n<p>{len({r['slug'] for r, _ in wall})} 家、{len(wall)} 道，排在正中間的 {middle([it['price'] for _, it in wall]):,} 元。份量各家不同，先看清楚幾人份。</p>\n"
            + table(("餐廳、品項", "價錢（新台幣）"), dish[:15]) + f"<details><summary>其他 {len(dish) - 15} 道，照價錢排</summary>\n"
            + table(("餐廳、品項", "價錢（新台幣）"), dish[15:]) + "</details>\n")
    out += "<h2>最晚哪天訂</h2>\n<ul>" + "".join(
        f'<li>{esc(text)}：<a href="{href(next(r for r in recs if r["slug"] == slug))}">{esc(next(r["name_zh"] for r in recs if r["slug"] == slug))}</a></li>' for _, slug, text in late) + "</ul>\n"
    out += f"<p>其他 {n - len(late)} 家公布的菜單沒寫截止日，要打電話問。</p>\n"
    row = lambda r, s: f"{link[r['slug']]}<br>{esc(s['name'])}<br>{when(s)}"  # noqa: E731
    out += '<h2 id="vegetarian">素食年菜，照每人多少錢排</h2>\n' + table(("餐廳、組合", "每人約", "價錢"), [(row(r, s), person(s), cost(s)) for r, s in green])
    out += ("<p><small>「每人約」是價錢（有服務費的加進去）除以店家寫的人數，四捨五入到元；店家寫一個範圍的，排順序用中間算。只放文字，不放店家照片；價錢、數量、還能不能訂，以店家為準。"
            "Menu Check 不是這些店家的官方網站，跟店家沒有合作關係。</small></p>\n")
    return out + foot_links() + f"</main>{GOAT}</body></html>\n"


def mid(s):
    """cost per person of a set, the middle of the range where the restaurant gives one (6 到 8 人份), half up"""
    lo, hi = each(s)
    return (lo + hi + 1) // 2


def middle(v):
    """the median, half up"""
    v, n = sorted(v), len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2] + 1) // 2


def checked_days(recs):
    days = sorted({r["checked"] for r in recs})
    return days[0] if len(days) == 1 else f"{days[0]} 到 {days[-1]}"


def where_from(recs):
    places = ["臉書"] + [w for w, k in (("網路商店", "shop"), ("官網", "site")) if any(source(r) == k for r in recs)]
    return places[0] if len(places) == 1 else "、".join(places[:-1]) + "或" + places[-1]


def analysis(recs):
    """2027 年菜價格分析 (added 2026-12-23): what the figures of all the restaurants add up to. Dine-in and takeaway are
    compared only inside the same restaurant (their dishes differ). Every number is worked out again from the
    transcriptions by check_newyear.py."""
    n, day = len(recs), checked_days(recs)
    by = sorted(recs, key=lambda r: r["slug"])
    every = [(r, s) for r in by for s in r["sets"]]
    ok = lambda s: s["people"] and not sold_out(s)  # noqa: E731
    ta = [s for _, s in every if takeaway(s) and ok(s)]
    di = [s for _, s in every if dine_in(s) and ok(s)]
    tm, dm = middle([mid(s) for s in ta]), middle([mid(s) for s in di])
    both = []
    for r in by:
        a, c = [mid(s) for s in r["sets"] if takeaway(s) and ok(s)], [mid(s) for s in r["sets"] if dine_in(s) and ok(s)]
        if a and c:
            both.append((20 * min(c) + min(a)) // (2 * min(a)))  # tenths, half up
    tenth = lambda x: f"{x // 10}.{x % 10}"  # noqa: E731
    bands = (("800 元以內", 0, 800), ("801 到 1,200 元", 801, 1200), ("1,201 到 1,600 元", 1201, 1600), ("1,601 元以上", 1601, 10 ** 9))
    inside = [s for _, s in every if dine_in(s)]
    sizes = {}
    for _, s in every:
        sizes[people(s)] = sizes.get(people(s), 0) + 1
    unknown = sizes.pop("店家沒寫", 0)
    top = sorted(sizes.items(), key=lambda x: (-x[1], x[0]))[:2]
    few = [s for s in ta if s["people"] != "each" and s["people"][1] <= 6]
    deals = [(r, s, one_by_one(r, s)) for r, s in every if one_by_one(r, s)]
    cut = [100 * (a - s["price"]) // a for _, s, a in deals]  # percent saved, rounded down
    wall = [(r, it) for r in by for it in singles_of(r, True) if "佛跳牆" in it["name"]]
    late = sorted(re.search(r"\d{4}-\d\d-\d\d", r["deadline"])[0] for r in recs if r.get("deadline"))
    gone = [(r, s) for r, s in every if sold_out(s)]
    shut = [r for r in by if r.get("closed")]
    link = lambda r: f'<a href="{href(r, "../")}">{esc(r["name_zh"])}</a>'  # noqa: E731
    out = head(f"{YEAR} 年菜價格分析：{n} 家餐廳的外帶每人中間約 {tm:,} 元 | Menu Check",
               f"照 {n} 家餐廳自己公布的 {YEAR} 年菜菜單算：外帶每人中間約 {tm:,} 元、內用約 {dm:,} 元，整組比分開點少多少、"
               f"幾人份最多、哪些已完售、最晚哪天訂。{day} 查證。", css=CSS)
    out += (f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../../">台灣菜單</a> › <a href="../">{YEAR} 年菜價格比較</a></p>\n'
            f"<h1>{YEAR} 年菜價格分析：{n} 家餐廳公布的菜單，我們算出來的事</h1>\n"
            f'<p class="meta">照 {n} 家餐廳自己在{where_from(recs)}公布的 {YEAR} 年菜菜單算，{day} 查證．除夕是 {EVE}</p>\n'
            f'<p>這頁不是新的菜單，是把<a href="../">比價頁</a>上 {n} 家的數字放在一起看：外帶和內用每人大概多少錢、幾人份最多、'
            "整組比分開點省多少、佛跳牆多少錢、最晚哪天訂、哪些已經賣完。每家的菜和怎麼訂，點店名看。</p>\n")
    out += (f"<h2>外帶每人大概多少錢</h2>\n<p>有寫幾人份、店家沒說已完售的外帶整組有 {len(ta)} 組。照每人多少錢排一排，"
            f"排在正中間的約 {tm:,} 元；每人從約 {min(each(s)[0] for s in ta):,} 元到約 {max(each(s)[1] for s in ta):,} 元都有。</p>\n"
            + table(("每人約", "幾組"), [(w, f"{sum(lo <= mid(s) <= hi for s in ta)} 組") for w, lo, hi in bands])
            + "<p><small>店家寫一個範圍的（像「6 到 8 人份」），排中間和分組時，每人用範圍的中間算。</small></p>\n")
    out += (f"<h2>內用桌菜每人多少錢</h2>\n<p>內用桌菜和套餐裡，有寫幾人份、店家沒說已完售的有 {len(di)} 組，排在正中間的每人約 {dm:,} 元。"
            f"內用多半另加服務費（全部 {len(inside)} 組內用裡有 {sum(s['service'] > 0 for s in inside)} 組），每人約已經加進去。</p>\n")
    if both:
        out += (f"<p>內用的菜和份量跟外帶不一樣，兩邊不能直接相比。同一家同時有這兩種的 {len(both)} 家，內用最便宜那組每人是外帶最便宜那組的 "
                + (f"{tenth(min(both))} 到 {tenth(max(both))} 倍" if min(both) != max(both) else f"{tenth(both[0])} 倍") + "。</p>\n")
    out += (f"<h2>幾人份最多</h2>\n<p>全部 {len(every)} 組裡，寫「{top[0][0]}」的最多，有 {top[0][1]} 組；其次是「{top[1][0]}」，{top[1][1]} 組；"
            f'沒寫幾人份的有 {unknown} 組，要問店家。家裡人少的，6 人份以下、還能訂的外帶有 {len(few)} 組，在比價頁<a href="../#pick-h">輸入人數</a>就會列出來。</p>\n')
    out += (f"<h2>整組比分開點省多少</h2>\n<p>每道菜都有寫價錢、店家也沒說不單賣的整組有 {len(deals)} 組。整組比每道價錢加起來，最多少 {max(cut)}%；"
            f"有 {sum(a > s['price'] and c < 10 for (_, s, a), c in zip(deals, cut))} 組少不到 10%"
            + "".join(f"，有 {k} 組{w}" for k, w in ((sum(a == s["price"] for _, s, a in deals), "一樣"), (sum(a < s["price"] for _, s, a in deals), "反而比較貴")) if k)
            + "。</p>\n" + table(("餐廳、組合", "分開點", "整組"), [
                (f"{link(r)}<br>{esc(s['name'])}", f"{a:,} 元", f"{s['price']:,} 元<br><small>{saving(a, s['price'])}</small>")
                for r, s, a in deals]))
    out += (f"<h2>佛跳牆單點多少錢</h2>\n<p>{len({r['slug'] for r, _ in wall})} 家的菜單上有佛跳牆單點，共 {len(wall)} 道，"
            f"{min(it['price'] for _, it in wall):,} 到 {max(it['price'] for _, it in wall):,} 元，排在正中間的約 {middle([it['price'] for _, it in wall]):,} 元。"
            '份量各家不同，買之前看清楚幾人份。每一道的價錢在<a href="../">比價頁</a>。</p>\n')
    out += (f"<h2>最晚哪天訂</h2>\n<p>{n} 家裡有寫最晚訂購日的有 {len(late)} 家，最早 {late[0]}、最晚 {late[-1]}；"
            f'其他 {n - len(late)} 家公布的菜單沒寫截止日，要打電話問。每家的截止日在<a href="../">比價頁</a>。</p>\n')
    out += "<h2>已經賣完的</h2>\n" + (f"<p>照各家最後查證那天（{day}）的資料，店家說已完售的有 {len(gone)} 組：</p>\n<ul>" + "".join(
        f"<li>{link(r)}：{esc(s['name'])}</li>" for r, s in gone) + "</ul>\n" if gone else f"<p>照各家最後查證那天（{day}）的資料，還沒有店家說哪一組已完售。</p>\n")
    if shut:
        out += "<p>整家都訂不到的：" + "；".join(f"{link(r)}（{esc(r['closed'])}）" for r in shut) + "。</p>\n"
    out += ("<h2>怎麼算的</h2>\n<p>數字都是 Menu Check 用這些餐廳自己公布的菜單算的：每人約是價錢（內用加服務費）除以店家寫的人數，"
            "四捨五入到元。每家最後查證的日期寫在各自的頁上；我們回頭重看時，店家改價、說賣完，這頁跟著改。"
            f"這 {n} 家是我們收的，不代表全台灣的年菜。</p>\n"
            f"<p><small>Menu Check 不是這些店家的官方網站，跟店家沒有合作關係；價錢、數量、還能不能訂，以店家為準。</small></p>\n")
    return out + foot_links() + f"</main>{GOAT}</body></html>\n"


def by_city(recs):
    """[(city, its restaurants)] in the order of CITIES"""
    return [(c, [r for r in recs if r["city"] == c]) for c in CITIES if any(r["city"] == c for r in recs)]


def build(docs, recs, menu_slugs):
    """Write the pages; returns [(url, date)] for the sitemap, the comparison first. The restaurants in newyear2027_moved.txt
    had a page of their own for a day (2026-12-28): their old addresses lead to the page of their county."""
    if not recs:
        return []
    from tw import ny_county as nc
    out, files = Path(docs) / DIR, {"": hub(recs), ANALYSIS: analysis(recs)}
    files |= {AT[c]: nc.county(c, rs, recs) for c, rs in by_city(recs)}
    files |= {r["slug"]: shop(r, recs, r["slug"] in menu_slugs) for r in recs if r["own"]}
    gone = (Path(docs).parent / "data" / "newyear2027_moved.txt").read_text(encoding="utf-8").split()
    files |= {r["slug"]: nc.moved(r) for r in recs if r["slug"] in gone and not r["own"]}
    for name, text in files.items():
        (out / name).mkdir(parents=True, exist_ok=True)
        (out / name / "index.html").write_text(text, encoding="utf-8", newline="\n")
    (out / "sets.json").write_text(nc.sets_json(recs), encoding="utf-8", newline="\n")
    (out / "pick.js").write_text(nc.PICK_JS, encoding="utf-8", newline="\n")
    return ([(URL, max(r["checked"] for r in recs)), (f"{URL}{ANALYSIS}/", max(r["checked"] for r in recs))]
            + [(f"{URL}{AT[c]}/", max(r["checked"] for r in rs)) for c, rs in by_city(recs)]
            + [(f"{URL}{r['slug']}/", r["checked"]) for r in recs if r["own"]])


def shop_line(rec, recs):
    """The line on a restaurant's everyday page: its own New Year menu, or the note typed for it, or nothing."""
    mine = next((r for r in recs if r["slug"] == rec["slug"]), None)
    if mine:
        return f'<p><a href="{href(mine, f"../{DIR}/")}">{esc(mine["name_zh"])} {YEAR} 年菜菜單與價格</a>（{said(mine)}，{from_price(mine)}）</p>\n'
    if rec.get("newyear_note") and recs:
        return f'<p>{esc(rec["newyear_note"])} <a href="../{DIR}/">{YEAR} 年菜價格比較（{len(recs)} 家）</a></p>\n'
    return ""


def home_line(recs):
    return (f'<p><a href="{DIR}/">{YEAR} 年菜價格比較</a>：{len(recs)} 家餐廳自己公布的年菜菜單，輸入幾個人就算出哪一組最便宜。</p>\n' if recs else "")


def llms(recs):
    return "".join([f"- [{YEAR} 年菜價格比較]({URL}): {len(recs)} 家餐廳自己公布的 {YEAR} 年菜菜單，幾人份、每人多少錢\n",
                    f"- [{YEAR} 年菜價格分析]({URL}{ANALYSIS}/): {len(recs)} 家的數字放在一起看，外帶和內用每人多少、整組省多少、哪些已完售\n"]
                   + [f"- [{'連鎖餐廳' if c == '連鎖' else c} {YEAR} 年菜]({URL}{AT[c]}/): {len(rs)} 家，每一組有哪些菜、多少錢、怎麼訂\n" for c, rs in by_city(recs)]
                   + [f"- [{r['name_zh']} {YEAR} 年菜]({URL}{r['slug']}/): 店家公布的年菜菜單（{r['checked']} 查證）\n" for r in recs if r["own"]]) if recs else ""
