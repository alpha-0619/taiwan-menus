"""All-you-can-eat (吃到飽) prices: a list page and one page per restaurant, built from data/buffet/*.json.
Each record is typed out by a person from what the restaurant posted itself (its Facebook posts), with the post dates and
links; no photo. Only restaurants whose own prices are not on the first page of a search in plain text, or where the
pages there disagree or give old prices, get a page (2026-12-19). What these pages add: the latest prices in one table
with the day we checked, the amount actually paid once the service or cleaning charge the restaurant adds is counted, and
its discounts, time limit and holiday opening in plain words. Nothing here is re-read by the daily job."""
import json
from pathlib import Path

from tw.pages import GOAT, HOME, SITE_URL, esc, foot_links, head

DIR = "chi-dao-bao"
URL = f"{SITE_URL}/{DIR}/"
CITIES = ("台北", "新北", "基隆", "桃園", "新竹", "苗栗", "台中", "彰化", "南投", "雲林", "嘉義", "台南", "高雄", "屏東", "宜蘭",
          "花蓮", "台東", "澎湖", "金門", "馬祖")
AT = {"台北": "taipei", "新北": "new-taipei", "基隆": "keelung", "桃園": "taoyuan", "新竹": "hsinchu", "苗栗": "miaoli", "台中": "taichung",
      "彰化": "changhua", "南投": "nantou", "雲林": "yunlin", "嘉義": "chiayi", "台南": "tainan", "高雄": "kaohsiung", "屏東": "pingtung",
      "宜蘭": "yilan", "花蓮": "hualien", "台東": "taitung", "澎湖": "penghu", "金門": "kinmen", "馬祖": "matsu"}
CSS = "h2{font-size:1.15rem;margin:1.5em 0 .4em} td:not(:first-child){text-align:right} th:not(:first-child){text-align:right}"


def load(root):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(root) / "data" / "buffet").glob("*.json"))]


def paid(price, fee):
    """price plus the restaurant's own extra charge (percent), to the nearest dollar, half up"""
    return (2 * price * (100 + fee) + 100) // 200


def rows_of(rec):
    return [r for g in rec["prices"] for r in g["rows"]]


def adults(rec):
    return [r for r in rows_of(rec) if r["who"].startswith("成人")]


def low(rec, day):
    return min((r[day] for r in adults(rec) if r[day]), default=None)


def lead(rec):
    """'成人平日 1,580 元、假日 1,680 元' (with 起 when the restaurant has more than one adult price for the same kind of day)"""
    more = "起" if len(adults(rec)) > 1 else ""
    parts = [f"{w} {low(rec, k):,} 元{more}" for w, k in (("平日", "weekday"), ("假日", "holiday")) if low(rec, k)]
    return "成人" + "、".join(parts)


def fee_text(rec):
    """fee None: the restaurant's posted menu does not say whether it adds a service charge"""
    if rec["fee"] is None:
        return "菜單沒寫服務費"
    return f"另收 {rec['fee']}%" + (f" {rec['fee_name']}" if rec["fee_name"] else "") if rec["fee"] else "不另收服務費"


def stay(rec):
    """the time limit as the restaurant wrote it; @limit ? = it did not say"""
    return "店家沒寫用餐時間" if rec["limit"] == "?" else f"用餐 {rec['limit']}"


def cell(price, fee):
    if price is None:
        return "—"
    if price == 0:
        return "免費"
    return f"{price:,} 元" + (f"<br><small>實付 {paid(price, fee):,} 元</small>" if fee else "")


def table(headings, rows):
    return ('<div class="wrap"><table style="min-width:0">\n<thead><tr>' + "".join(f"<th>{h}</th>" for h in headings)
            + "</tr></thead>\n<tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
            + "</tbody></table></div>\n")


def posts_text(rec):
    return "、".join(f'<a href="{esc(p["url"])}" rel="nofollow">{p["date"]} 的貼文</a>' for p in rec["posts"])


def called(rec):
    """'温家堡燒肉吃到飽價格' (the name already says 吃到飽), else '<name> 吃到飽價格'"""
    return rec["name_zh"] + ("" if "吃到飽" in rec["name_zh"] else " 吃到飽") + "價格"


def covers(rec):
    """what the page spells out, for its description: only what this restaurant's own prices have"""
    lines = [r["who"] for r in rows_of(rec)] + [x for g in rec["deals"] for x in g["items"]]
    extras = rec.get("extras") or []
    parts = (["小孩"] if any("兒童" in x for x in lines) else []) + (["長者"] if any("長者" in x for x in lines) else []) \
        + (["優惠"] if rec["deals"] else []) + (["加點價錢"] if extras else []) + (["實付金額"] if rec["fee"] else [])
    return f"{'、'.join(parts)}都寫清楚。" if parts else ""


def said(rec):
    return f"店家最新公告 {max(p['date'] for p in rec['posts'])}"


def shop(rec, recs):
    name, day, fee = rec["name_zh"], rec["checked"], rec["fee"]
    info = "．".join([esc(rec["address"]), f"電話 {esc(rec['phone'])}"] + ([f"營業時間 {esc(rec['hours'])}"] if rec.get("hours") else []))
    prices = [r[k] for r in rows_of(rec) for k in ("weekday", "holiday") if r[k]]
    ld = {"@context": "https://schema.org", "@type": "Restaurant", "name": name, "url": f"{URL}{rec['slug']}/", "telephone": rec["phone"],
          "address": {"@type": "PostalAddress", "streetAddress": rec["address"], "addressRegion": rec["city"], "addressCountry": "TW"},
          "priceRange": f"NT${min(prices):,}–{max(prices):,}"}
    body = ""
    for g in rec["prices"]:
        body += (f"<h2>{esc(g['title'])}</h2>\n" + (f"<p>{esc(g['note'])}</p>\n" if g["note"] else "")
                 + table(("對象", "平日", "假日"), [(esc(r["who"]) + (f"<br><small>{esc(r['note'])}</small>" if r.get("note") else ""),
                                                   cell(r["weekday"], fee), cell(r["holiday"], fee)) for r in g["rows"]]))
    for g in rec["deals"] + (rec.get("extras") or []):
        body += f"<h2>{esc(g['title'])}</h2>\n<ul>" + "".join(f"<li>{esc(x)}</li>" for x in g["items"]) + "</ul>\n"
    if rec.get("cny"):
        body += f"<h2>過年營業時間</h2>\n<p>{esc(rec['cny'])}</p>\n"
    others = " · ".join(f'<a href="../{r["slug"]}/">{esc(r["name_zh"])}</a>' for r in recs if r["slug"] != rec["slug"])
    return (head(f"{called(rec)}：{lead(rec)}" + (f"（{fee_text(rec)}）" if fee is not None else "") + f"｜店家公布，{day} 查證 | Menu Check",
                 f"{rec['city']}{called(rec)}：{lead(rec)}，{fee_text(rec)}，{stay(rec)}；{covers(rec)}"
                 f"照店家自己在臉書公布的價錢抄成文字，{day} 查證。", ld, css=CSS)
            + f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../../">台灣菜單</a> › <a href="../">吃到飽價格</a></p>\n'
            + f"<h1>{esc(called(rec))}</h1>\n<p class=\"meta\">{info}</p>\n"
            + f'<p class="meta">照店家自己在臉書 {posts_text(rec)}抄成文字，{day} 查證．價錢以店家為準</p>\n'
            + f"<p>{esc(lead(rec))}，{esc(stay(rec))}。"
            + ("店家公布的菜單沒寫要不要另收服務費，下表是菜單上的價錢。" if fee is None else
               f"店家{esc(fee_text(rec))}，下表的「實付」已經加進去。" if fee else "店家沒有另收服務費。")
            + (f"假日是指：{esc(rec['holiday'])}。" if rec.get("holiday") else "") + "</p>\n"
            + f"<p><b>怎麼訂位：</b>{esc(rec['order'])}</p>\n"
            + (f"<p>{esc(rec['note'])}</p>\n" if rec.get("note") else "") + body
            + f'<h2>其他吃到飽</h2>\n<p><a href="../">吃到飽價格（{len(recs)} 家）</a></p>\n' + (f"<p>{others}</p>\n" if others else "")
            + "<p><small>本頁只放文字，不放店家照片。" + ("「實付」是價錢加上店家另收的費用，四捨五入到元。" if fee else "")
            + f"Menu Check 不是{esc(name)}的官方網站，跟店家沒有合作關係。</small></p>\n"
            + foot_links() + f"</main>{GOAT}</body></html>\n")


def hub(recs):
    days = sorted({r["checked"] for r in recs})
    day = days[0] if len(days) == 1 else f"{days[0]} 到 {days[-1]}"
    assert all(r["city"] in CITIES for r in recs) and all(low(r, "weekday") or low(r, "holiday") for r in recs)
    here = [(c, [r for r in recs if r["city"] == c]) for c in CITIES if any(r["city"] == c for r in recs)]
    cities = "、".join(c for c, _ in here)
    key = lambda r: (low(r, "weekday") or low(r, "holiday"), r["slug"])  # noqa: E731
    order = sorted(recs, key=key)
    lo, hi = key(order[0])[0], key(order[-1])[0]
    out = head(f"吃到飽價格：{len(recs)} 家店家自己公布的價錢，成人平日 {lo:,}–{hi:,} 元起 | Menu Check" if lo != hi else
               f"吃到飽價格：{len(recs)} 家店家自己公布的價錢，成人平日 {lo:,} 元起 | Menu Check",
               f"{cities} {len(recs)} 家吃到飽，照店家自己公布的價錢抄成文字：平日假日、小孩、長者、另收的服務費或清潔費和實付金額。{day} 查證。", css=CSS)
    out += (f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../">台灣菜單</a></p>\n<h1>吃到飽價格：{len(recs)} 家店家自己公布的價錢</h1>\n'
            f'<p class="meta">{cities}．照每家店自己在臉書公布的價錢抄成文字，{day} 查證</p>\n'
            "<p>網路上找得到的吃到飽價錢，有時是舊的，有時互相對不上。這裡只放店家自己公布的最新價錢，寫出處和查證日期，另收的服務費或清潔費也算進「實付」。點店名看小孩、長者、優惠和過年營業時間。</p>\n")
    out += "<h2>成人價錢，照平日價排</h2>\n" + table(("店家", "平日", "假日", "用餐時間"), [
        (f'<a href="{r["slug"]}/">{esc(r["name_zh"])}</a>（{r["city"]}，{esc(r["kind"])}）<br><small>{esc(fee_text(r))}</small>',
         cell(low(r, "weekday"), r["fee"]), cell(low(r, "holiday"), r["fee"]), esc("店家沒寫" if r["limit"] == "?" else r["limit"])) for r in order])
    for c, rs in here:
        out += f'<h2 id="{AT[c]}">{c}吃到飽：{len(rs)} 家</h2>\n<ul>' + "".join(
            f'<li><a href="{r["slug"]}/">{esc(called(r))}</a> <small>（{esc(lead(r))}，{said(r)}）</small></li>'
            for r in sorted(rs, key=lambda r: r["slug"])) + "</ul>\n"
    out += ("<p><small>「實付」是價錢加上店家另收的服務費或清潔費，四捨五入到元。只放文字，不放店家照片；價錢以店家為準。"
            "Menu Check 不是這些店家的官方網站，跟店家沒有合作關係。</small></p>\n")
    return out + foot_links() + f"</main>{GOAT}</body></html>\n"


def build(docs, recs):
    """Write the pages; returns [(url, date)] for the sitemap, the list first."""
    if not recs:
        return []
    out = Path(docs) / DIR
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(hub(recs), encoding="utf-8", newline="\n")
    for r in recs:
        (out / r["slug"]).mkdir(exist_ok=True)
        (out / r["slug"] / "index.html").write_text(shop(r, recs), encoding="utf-8", newline="\n")
    return [(URL, max(r["checked"] for r in recs))] + [(f"{URL}{r['slug']}/", r["checked"]) for r in recs]


def home_line(recs):
    return (f'<p><a href="{DIR}/">吃到飽價格</a>：{len(recs)} 家店家自己公布的吃到飽價錢，平日假日、小孩、另收的費用和實付金額都算好。</p>\n' if recs else "")


def llms(recs):
    return "".join([f"- [吃到飽價格]({URL}): {len(recs)} 家店家自己公布的吃到飽價錢，含實付金額\n"] +
                   [f"- [{called(r)}]({URL}{r['slug']}/): 店家公布的吃到飽價錢（{r['checked']} 查證）\n" for r in recs]) if recs else ""
