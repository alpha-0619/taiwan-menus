"""What a menu page says besides the menu: what a visit costs, what to know before ordering, the same dish elsewhere.

The words are written by hand in data/guide/<slug>.txt. Every price in them is looked up in the menu when the page is
built, so they follow the menu; a line whose dish is no longer on the menu is left out (and printed by the build).

  @order 兩個人 | 2 | 牛肉湯:小 x2; 白飯 x2 | a remark      dishes as dish, dish:size or section»dish:size
  @seats dish; dish | 8,10,12                              what a table costs each person when 8, 10 or 12 share it
  @say 小碗 {牛肉湯:小} 元，差 {=<牛肉湯:大>-<牛肉湯:小>} 元     {dish} a price, {=...} worked out from prices

data/guide/_same.txt lists the same dish at different restaurants.
"""
import re
from pathlib import Path

from tw.pages import esc, nutrition, with_service

REGION = {"台北": "台北、新北、基隆", "新北": "台北、新北、基隆", "基隆": "台北、新北、基隆", "台南": "台南、高雄", "高雄": "台南、高雄",
          "花蓮": "花蓮", "花蓮鳳林": "花蓮"}
SWEET = {"chun-mei-ice", "shuang-lian-sweet-rice-ball"}


class Gone(Exception):
    """A dish the text needs is not on the menu any more."""


def find(rec, ref):
    """(the dish, the size asked for, the price, the section's service charge) for 'dish', 'dish:size', 'section»dish:size'."""
    sec, _, rest = ref.rpartition("»")
    hits = []
    for s in rec["sections"]:
        if sec and not s["name"].endswith(sec):
            continue
        for it in s["items"]:
            prices = it.get("prices") or (it.get("prices_by_list") or {}).get((rec.get("price_lists") or [""])[0]) or {}
            pct = (rec.get("service") or {}).get("pct", 0) if s.get("service") else 0
            if it["name_zh"] == rest and len(prices) == 1:
                hits.append((it["name_zh"], "", next(iter(prices.values())), pct))
            elif rest.startswith(it["name_zh"] + ":") and rest[len(it["name_zh"]) + 1:] in prices:
                size = rest[len(it["name_zh"]) + 1:]
                hits.append((it["name_zh"], size, prices[size], pct))
    if len({h[2:] for h in hits}) != 1:
        raise Gone(f"{rec['slug']}: {ref} ({len(hits)} found)")
    return hits[0]


def num(v):
    return f"{int(v + 0.5):,}"


def piece(v):
    """The price of one piece, to one decimal when it is not a whole number: 4.5, 24"""
    return f"{int(v * 10 + 0.5) / 10:g}"


def fill(rec, text):
    """The text with {dish} and {=arithmetic with <dish>} replaced by prices."""
    def one(m):
        t = m.group(1)
        if not t.startswith("="):
            return num(find(rec, t)[2])
        expr, _, fmt = t[1:].partition("|")
        expr = re.sub(r"<([^<>]+)>", lambda d: str(find(rec, d.group(1))[2]), expr)
        if not re.fullmatch(r"[\d+\-*/(). ]+", expr):
            raise ValueError(f"{rec['slug']}: {t}")
        v = eval(expr)  # digits and arithmetic signs only, checked above
        return format(v, fmt) if fmt else num(v)
    return re.sub(r"\{([^{}]+)\}", one, text)


def shown(ref, name):
    """A dish in an order: 'section»dish' reads section（dish）, and a drink loses the （冰 / 熱） the shop prints behind it."""
    sec = ref.rpartition("»")[0]
    return f"{sec}（{name}）" if sec else re.sub(r"\s*（冰 / 熱）$", "", name)


def order(rec, line):
    """One worked-out order: who, how many, [(dish, size, how many of it)], the total with the service charge, a remark."""
    who, n, what, *note = [x.strip() for x in line.split("|")]
    rows, words, plain, served, pct = [], [], 0, 0, 0
    for part in what.split(";"):
        m = re.fullmatch(r"(.+?)(?: x(\d+))?", part.strip())
        name, size, price, p = find(rec, m.group(1))
        k = int(m.group(2) or 1)
        rows.append((name, size, k))
        words.append((shown(m.group(1), name), size, k))
        if p:
            served, pct = served + price * k, p
        else:
            plain += price * k
    lo, _, hi = n.partition("-")
    lists = rec.get("price_lists") or [""]
    if len(lists) > 1:  # a chain that asks different prices in different places: the same order there
        by = {it["name_zh"]: it["prices_by_list"] for s in rec["sections"] for it in s["items"]}
        there = [(l, sum(by[a][l][b] * k for a, b, k in rows)) for l in lists[1:] if all(b in by[a].get(l, {}) for a, b, k in rows)]
        note = [f"{lists[0]}的價錢" + "".join(f"，{l} {v:,} 元" for l, v in there) + ("；" + note[0] if note else "")]
    return {"who": who, "n": (int(lo), int(hi or lo)), "rows": words, "total": plain + (with_service(served, pct) if served else 0),
            "served": bool(served), "note": fill(rec, note[0]) if note else ""}


def load(root, recs):
    """{slug: {"orders", "seats", "say"}} and the list of dishes compared between restaurants."""
    root, by, out = Path(root) / "data" / "guide", {r["slug"]: r for r in recs}, {}
    if not root.exists():
        return {}, []
    for p in sorted(root.glob("[a-z]*.txt")):
        rec, g = by[p.stem], {"orders": [], "seats": None, "say": []}
        for line in p.read_text(encoding="utf-8").splitlines():
            key, _, val = line.partition(" ")
            try:
                if key == "@order":
                    g["orders"].append(order(rec, val))
                elif key == "@seats":
                    refs, ns = val.split("|")
                    g["seats"] = ([find(rec, r.strip()) for r in refs.split(";")], [int(x) for x in ns.split(",")])
                elif key == "@say":
                    g["say"].append(fill(rec, val))
                elif line.strip() and not line.startswith("#"):
                    raise ValueError(f"{p.name}: {line}")
            except Gone as e:
                print("guide: left out a line, dish not found:", e)
        g["say"] += kebuke_say(rec) if p.stem == "kebuke" else []
        out[p.stem] = g
    kinds = []
    for line in (root / "_same.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("@kind "):
            kinds.append((line[6:].strip(), []))
        elif line.strip() and not line.startswith("#"):
            slug, ref, *more = [x.strip() for x in line.split("|")]
            try:
                _, _, price, pct = find(by[slug], ref)
            except Gone as e:
                print("guide: left out a comparison, dish not found:", e)
                continue
            n = more[1] if len(more) > 1 else "0"
            kinds[-1][1].append({"slug": slug, "name": by[slug]["name_zh"], "price": with_service(price, pct) if pct else price,
                                 "pct": pct, "label": more[0] if more else "", "pieces": 0 if n.endswith("人") else int(n),
                                 "heads": int(n[:-1]) if n.endswith("人") else 0})
    return out, kinds


def dishes(rec):
    return [(s["name"], it) for s in rec["sections"] for it in s["items"]]


def spread(vals):
    lo, hi = min(vals), max(vals)
    return f"{lo} 元" if lo == hi else f"{lo} 到 {hi} 元"


def kebuke_say(rec):
    """What the three price lists and the sugar figures say, worked out from the menu read that day."""
    north, other, mall = rec["price_lists"]
    items = [(it["name_zh"], it["prices_by_list"], nutrition(it.get("nutrition", []), ("中杯",))) for _, it in dishes(rec)]
    gap = [p[north]["大"] - p[other]["大"] for _, p, _ in items if "大" in p.get(north, {}) and "大" in p.get(other, {})]
    up = [p[mall]["大"] - p[north]["大"] for _, p, _ in items if "大" in p.get(mall, {}) and "大" in p.get(north, {})]
    size = [p[north]["大"] - p[north]["中"] for _, p, _ in items if {"大", "中"} <= set(p.get(north, {}))]
    dear = [g for g in gap if g > 0]
    out = [f"同一杯在不同地方價錢不一樣。{len(gap)} 種大杯裡，北部（{rec['areas'][north]}）有 {len(dear)} 種比其他縣市貴 {spread(dear)}，"
           f"其他 {len(gap) - len(dear)} 種同價。"] if dear and min(gap) >= 0 else []
    if up and min(up) > 0:
        out.append(f"百貨公司裡的門市最貴，大杯比北部的街邊店再多 {spread(up)}。")
    vol = re.search(r"大杯 (\d+) ml／中杯 (\d+) ml", " ".join(rec.get("notes_official", [])))
    if vol and size:
        out.append(f"官網寫大杯 {vol.group(1)} ml、中杯 {vol.group(2)} ml。中杯換大杯多 {spread(size)}，多 {int(vol.group(1)) - int(vol.group(2))} ml。")
    sugar = sorted((float(n[1]), n[1], name.split("｜")[-1]) for name, _, n in items if n)
    if len(sugar) == len(items):  # only when every drink has a figure for the same cup
        out.append("官網標的中杯糖量，最少的是" + "、".join(f"{name} {g} 克" for _, g, name in sugar[:3])
                   + "；最多的是" + "、".join(f"{name} {g} 克" for _, g, name in sugar[:-4:-1]) + "。減糖以後剩多少，官網沒寫。")
    return out


def each(o):
    lo, hi = o["n"]
    return num(o["total"] / lo) if lo == hi else f"{num(o['total'] / hi)}–{num(o['total'] / lo)}"


def what(o):
    """'牛肉湯（小）×2、高麗菜炒牛肉（小）、白飯×2'; a name with a 、 in it goes in 「」."""
    return "、".join((f"「{esc(name)}」" if "、" in name else esc(name)) + (f"（{esc(size)}）" if size and size != "起" else "")
                    + (f"×{k}" if k > 1 else "") for name, size, k in o["rows"])


def pair(g):
    """The order used when restaurants are compared: the first one for two people."""
    return next((o for o in g["orders"] if o["n"] == (2, 2)), None)


def service_text(rec, g):
    svc = rec.get("service")
    if svc and any(o["served"] for o in g["orders"]) and not all(o["served"] for o in g["orders"]):
        return f"單點的金額已經把 {svc['pct']}% 服務費算進去，套餐沒有"
    if svc and any(o["served"] for o in g["orders"]) or svc and g["seats"]:
        return f"金額已經把 {svc['pct']}% 服務費算進去"
    return "店家這份菜單我們沒看到寫服務費，所以沒有加"


def short(rec, g):
    """'兩個人吃大約 400 元', for the page's description and the list of restaurants."""
    o = pair(g) if g else None
    if o:
        return f"{'北部兩大杯' if rec['slug'] == 'kebuke' else '兩個人'}大約 {o['total']:,} 元"
    tables = [with_service(price, pct) if pct else price for _, _, price, pct in g["seats"][0]] if g and g["seats"] else []
    return f"一桌 {min(tables + [o['total'] for o in g['orders']]):,} 元起" if tables else ""


def lead(rec, g):
    """Right under the title: the answer most people come for, and a link past everything else to the menu."""
    if not g:
        return ""
    n, o = sum(len(s["items"]) for s in rec["sections"]), pair(g)
    if o:
        first = f"<b>{short(rec, g)}</b>，每人 {each(o)} 元：{what(o)}{'，含服務費' if o['served'] else ''}。" + (f"{esc(o['note'])}。" if len(rec.get("price_lists") or []) > 1 else "")
    else:
        first = f"<b>{short(rec, g)}</b>{'，含服務費' if g['seats'][0][0][3] else ''}。店家只公布一桌的合菜，兩個人去要花多少算不出來。"
    return f'<p>{first}<a href="#menu">直接看整份菜單（{n} 項）</a></p>\n'


def top(rec, g):
    """Above the menu: what a visit costs and what to know before ordering."""
    if not g:
        return ""
    out = ""
    if g["orders"]:
        out += ('<h2 id="cost">幾個人去要花多少</h2>\n<div class="wrap"><table style="min-width:0">\n<thead><tr><th>點什麼</th><th>一共</th>'
                "<th>每人約</th></tr></thead>\n<tbody>"
                + "".join(f"<tr><td><b>{esc(x['who'])}</b><br>{what(x)}" + (f"<br><small>{esc(x['note'])}</small>" if x["note"] else "")
                          + f"</td><td>{x['total']:,} 元</td><td>{each(x)} 元</td></tr>" for x in g["orders"])
                + "</tbody></table></div>\n"
                + f"<p><small>除了合菜和套餐，都是我們照這份菜單配的，給你抓預算用。{service_text(rec, g)}。</small></p>\n")
    if g["seats"]:
        sets, ns = g["seats"]
        out += ('<h2 id="seats">一桌分下來每人多少</h2>\n<div class="wrap"><table style="min-width:0">\n<thead><tr><th>合菜</th><th>每人約</th></tr></thead>\n<tbody>'
                + "".join(f"<tr><td>{esc(name.split('：')[0])}</td><td>"
                          + "<br>".join(f"坐 {k} 人 {num((with_service(price, pct) if pct else price) / k)} 元" for k in ns) + "</td></tr>"
                          for name, _, price, pct in sets)
                + "</tbody></table></div>\n<p><small>每人多少是我們用一桌的價錢除的。"
                + ("" if g["orders"] else f"{service_text(rec, g)}。") + "</small></p>\n")
    if g["say"]:
        out += '<h2 id="know">點之前先知道</h2>\n<ul id="tips">' + "".join(f"<li>{esc(t)}</li>" for t in g["say"]) + "</ul>\n"
    return f'<section id="guide">\n{out}</section>\n'


def price_of(e):
    """'240 元（10 個，一個 24 元）', '317 元（含服務費）'"""
    more = [e["label"]] if e["label"] else []
    if e["pieces"] > 1:
        more.append(f"{e['pieces']} 個，一個 {piece(e['price'] / e['pieces'])} 元")
    elif e["pieces"] == 1:
        more.append("一個")
    if e["heads"]:
        more.append(f"坐 {e['heads']} 人，每人約 {num(e['price'] / e['heads'])} 元")
    if e["pct"]:
        more.append("含服務費")
    return f"{e['price']:,} 元" + (f"（{'，'.join(more)}）" if more else "")


def rank(e):
    return e["price"] / (e["pieces"] or 1)


def below(rec, guides, kinds, recs):
    """Under the menu: the same dish at other restaurants, and what two people pay at others in the same area."""
    slug, rows = rec["slug"], []
    for kind, entries in kinds:
        mine = [e for e in entries if e["slug"] == slug]
        others = sorted((e for e in entries if e["slug"] != slug), key=rank)
        if mine and others:
            rows.append(f"<tr><td><b>{esc(kind)}</b><br>{'<br>'.join('這家 ' + esc(price_of(e)) for e in mine)}</td><td style=\"white-space:normal\">"
                        + "<br>".join(f'<a href="../{e["slug"]}/">{esc(e["name"])}</a> {esc(price_of(e))}' for e in others) + "</td></tr>")
    out = ""
    if rows:
        out += ('<h2 id="same">同一樣東西，別家賣多少</h2>\n<div class="wrap"><table style="min-width:0">\n<thead><tr><th>品項</th><th>別家</th>'
                '</tr></thead>\n<tbody>' + "".join(rows)
                + "</tbody></table></div>\n<p><small>都是店家自己公布或傳給我們的價錢，份量各家不同；出處和日期在各店那一頁。</small></p>\n")
    region, mine = REGION.get(rec.get("city")), pair(guides.get(slug, {"orders": []}))
    if region and mine:
        near = [(pair(guides[r["slug"]]), r) for r in recs if r["slug"] != slug and REGION.get(r.get("city")) == region
                and r["slug"] in guides and pair(guides[r["slug"]]) and (r["slug"] in SWEET) == (slug in SWEET)]
        less = sorted((x for x in near if x[0]["total"] <= mine["total"]), key=lambda x: -x[0]["total"])[:3]
        more = sorted((x for x in near if x[0]["total"] > mine["total"]), key=lambda x: x[0]["total"])[:3]
        if near:
            out += (f'<h2 id="near">{region}，兩個人吃一餐多少</h2>\n<div class="wrap"><table style="min-width:0">\n<thead><tr><th>餐廳</th>'
                    "<th>一共</th></tr></thead>\n<tbody>"
                    + "".join((f"<tr><td><b>{esc(r['name_zh'])}（這家）</b>" if r is rec else
                               f"<tr><td><a href=\"../{r['slug']}/\">{esc(r['name_zh'])}</a> <small>{esc(r['city'])}</small>")
                              + f"<br><small>{what(o)}</small></td><td>{o['total']:,} 元</td></tr>"
                              for o, r in list(reversed(less)) + [(mine, rec)] + more)
                    + f"</tbody></table></div>\n<p><small>這個地區我們有菜單的 {len(near) + 1} 家裡，跟這家價錢最近的幾家，都照各店自己的菜單配。</small></p>\n")
    return f'<section id="others">\n{out}</section>\n' if out else ""


GROUPS = (("台北、新北、基隆", ("台北", "新北", "基隆")), ("台南、高雄", ("台南", "高雄")), ("花蓮", ("花蓮", "花蓮鳳林")), ("澎湖", ("澎湖",)),
          ("連鎖飲料店和咖啡店", (None,)))


def home(recs, guides, small):
    """The list of restaurants on the front page, by area, what two people pay first, cheapest first."""
    out = ""
    for title, cities in GROUPS:
        rows = [(guides.get(r["slug"]), r) for r in recs if r.get("city") in cities]
        rows.sort(key=lambda x: (not (x[0] and pair(x[0])), pair(x[0])["total"] if x[0] and pair(x[0]) else 0))
        if rows:
            out += (f"<h2>{title}</h2>\n<ul>"
                    + "".join(f'<li><a href="{esc(r["slug"])}/">{esc(r["name_zh"])} 菜單價格</a>'
                              + (f"，{short(r, g)}" if short(r, g) else "")
                              + (f"<br><small>{what(pair(g))}</small>" if g and pair(g) else "")
                              + f"<br><small>{small(r)}</small></li>" for g, r in rows) + "</ul>\n")
    return out
