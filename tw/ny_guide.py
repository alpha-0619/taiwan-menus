"""What a restaurant's own New Year page says besides its menu (2026-12-28): what to know before ordering, what its sets
cost a table of 4 to 12, a smaller order made of single dishes, sets of the same size nearby, and what other restaurants
ask for the same kind of dish. check_newyear.py works every figure out again from the transcriptions.

The words are written by hand in data/newyear2027_guide/<slug>.txt; every price in them is looked up when the page is built:

  @combo 四個人，單點 | 4 | dish; dish; 組:set x2 | a remark       an order of ours, with its total and the cost per person
  @say 大組比小組多 {=<組:大組（9 道）>-<組:小組（6 道）>} 元          {dish} a price, {=...} worked out from prices

What stands for a price: a dish sold alone; 組:set, the price of a set; 全:set, that with the service charge (to eat in); 單:set, its
dishes one by one; 常:dish, the price on the restaurant's ordinary menu; #10 after a set when two sets have one name (the
one for 10 people); another-restaurant/ in front of any of them."""
import re

from tw import newyear as ny
from tw.pages import esc

SEATS = (4, 6, 8, 10, 12)
NOT_ALONE = "素|優惠組|選一|加價購"  # vegetarian, several dishes for one price, or a price only with other orders: not compared
# the kinds of dish compared between restaurants: name, what the dish's name has to contain, what it may not contain
KINDS = (
    ("佛跳牆", "佛跳牆", "拼"),
    ("紅蟳米糕", "蟳.*(米糕|油飯)", "拼"),
    ("鰻魚米糕", "鰻.*(米糕|油飯|糯米|糕)", "拼"),
    ("櫻花蝦米糕、油飯", "櫻(花)?蝦.*(米糕|油飯|飯|糕)", "鰻|蟳|蟹|拼|蘿蔔"),
    ("蹄膀、元蹄、腿庫", "蹄膀|元蹄|腿庫|全蹄|一品封", "拼|米糕|佛跳牆|雞|羹"),
    ("石斑、龍虎斑", "石斑|龍虎斑|龍虎班", "拼|米粉|鍋"),
    ("鯧魚米粉湯", "鯧.*米粉|米粉.*鯧", "拼"),
    ("鯧魚", "鯧", "拼|米粉"),
    ("醉蝦", "醉.*蝦|(花雕|紹興|貴妃).*蝦", "拼|鮑"),
    ("東坡肉、扣肉", "東坡肉|扣肉", "拼|鮑|蹄"),
    ("海鮮羹", "海鮮羹", "翅|拼"),
    ("甘蔗雞、燻雞", "(蔗|燻).*雞|雞.*燻", "拼|鍋|半"),
)


def sets_named(rec, name):
    name, _, most = name.partition("#")
    hits = [s for s in rec["sets"] if s["name"] == name and (not most or s["people"][1] == int(most))]
    if len(hits) != 1:
        raise ValueError(f"{rec['slug']}: {name} #{most}: {len(hits)} sets")
    return hits[0]


def value(rec, recs, ref):
    """The price a reference in the text stands for"""
    slug = re.match(r"([a-z0-9-]+)/", ref)
    if slug:
        return value(next(r for r in recs if r["slug"] == slug[1]), recs, ref[slug.end():])
    how, _, name = ref.partition(":")
    if name and how in ("組", "全", "單"):
        s = sets_named(rec, name)
        return s["price"] if how == "組" else ny.total(ny.had(s, True)) if how == "全" else ny.one_by_one(rec, s)
    if name and how == "常":
        got = {next(iter(it["prices"].values())) for g in rec["menu"]["sections"] for it in g["items"] if it["name_zh"] == name}
    else:
        got = {it["price"] for it in ny.singles_of(rec) if it["name"] == ref}
    if len(got) != 1:
        raise ValueError(f"{rec['slug']}: {ref}: {len(got)} prices")
    return got.pop()


def work_out(rec, recs, expr):
    """Arithmetic with <references>, to the nearest dollar, half up"""
    expr = re.sub(r"<([^<>]+)>", lambda m: str(value(rec, recs, m[1])), expr)
    if not re.fullmatch(r"[\d+\-*/(). ]+", expr):
        raise ValueError(f"{rec['slug']}: {expr}")
    return int(round(eval(expr), 6) + 0.5)  # digits and arithmetic signs only, checked above


def fill(rec, recs, text):
    return re.sub(r"\{([^{}]+)\}", lambda m: f"{work_out(rec, recs, m[1][1:]) if m[1][0] == '=' else value(rec, recs, m[1]):,}", text)


def lines(rec, key):
    return [x.partition(" ")[2] for x in rec["guide"].splitlines() if x.startswith(f"@{key} ")]


def combo(rec, recs, line):
    """(who, for how many, what is in it, the total, a remark)"""
    who, n, what, *note = [x.strip() for x in line.split(" | ")]
    if what[0] == "=":
        return who, int(n), "", work_out(rec, recs, what[1:]), note[0]
    total, parts = 0, []
    for x in what.split("; "):
        m = re.fullmatch(r"(.+?)(?: x(\d+))?", x.strip())
        k, name = int(m[2] or 1), m[1]
        total += k * value(rec, recs, name)
        parts.append(esc(name.removeprefix("組:").split("#")[0]) + (f"×{k}" if k > 1 else ""))
    return who, int(n), "、".join(parts), total, note[0] if note else ""


def tips(rec, recs):
    say = [fill(rec, recs, x) for x in lines(rec, "say")]
    return '<h2 id="know">訂之前先知道</h2>\n<ul id="tips">' + "".join(f"<li>{esc(x)}</li>" for x in say) + "</ul>\n" if say else ""


def fits(s, n):
    """Whether a set is worth showing for a table of n: from a little over half to a quarter more than the restaurant says"""
    if s["people"] is None:
        return n in (6, 8, 10)
    few, many = s["people"]
    return 10 * n >= 6 * few and 4 * n <= 5 * many


def cost_table(rec):
    """What each person pays when a table of 4 to 12 (or more, for the big sets) shares one set"""
    sets = [s for s in rec["sets"] if not ny.sold_out(s) and s["people"] != "each"]
    if not sets or rec.get("closed"):
        return ""
    sets = [x for s in sets for x in (({**ny.had(s, False), "how": "外帶"}, {**ny.had(s, True), "how": "內用"}) if "service_in" in s else (s,))]  # a row for each way
    rows = []
    for s in sets:
        few, many = s["people"] or (0, 0)
        share = [("<b>{}</b>" if few <= n <= many else "{}").format(f"{n} 人分 {ny.divide(ny.total(s), n):,} 元") for n in sorted({*SEATS, *(s["people"] or ())}) if fits(s, n)]
        rows.append((esc(s["name"]) + f"<br><small>{esc(s['how'])}，{ny.price(s)}" + ("" if s["people"] else "，沒寫幾人份") + "</small>", "<br>".join(share)))
    bold = any(s["people"] for s in sets)
    return ('<h2 id="cost">一組給幾個人分，每人多少</h2>\n' + ny.table(("組合", "每人約"), rows)
            + "<p><small>" + ("粗體是店家寫的人數，其他是同一組給比較少或比較多人分，菜就多一點或少一點。" if bold else "")
            + ("沒寫幾人份的，份量要問店家。" if any(not s["people"] for s in sets) else "")
            + ("另加服務費的已經算進去。" if any(s["service"] for s in sets) else "") + "</small></p>\n")


def combos(rec, recs):
    rows = [combo(rec, recs, x) for x in lines(rec, "combo")]
    if not rows:
        return ""
    return ('<h2 id="few">不訂整組，這樣湊</h2>\n' + ny.table(("怎麼點", "一共", "每人約"), [
        (f"<b>{esc(who)}</b><br>{what}" + (("<br>" if what else "") + f"<small>{esc(note)}</small>" if note else ""), f"{total:,} 元", f"{ny.divide(total, n):,} 元")
        for who, n, what, total, note in rows]) + "<p><small>這是我們照店家的價錢配的，給你抓預算用，份量訂的時候問店家。</small></p>\n")


def before(rec, recs):
    """Above the sets and dishes"""
    inside = tips(rec, recs) + cost_table(rec) + combos(rec, recs)
    return f'<section id="guide">\n{inside}</section>\n' if inside else ""


def nearby(rec, recs, own_kind, kind):
    """The sets of other restaurants to put next to this one's cheapest set of a kind, and what is needed to describe them.
    With a number of people: the same band of sizes in the same city, by cost per person; without: the same city, by price."""
    from tw import ny_county as nc  # it imports newyear, which imports this module
    mine = [s for s in rec["sets"] if own_kind(s) and (rec.get("closed") or not ny.sold_out(s)) and s["people"] != "each"]
    if not mine:
        return None
    s = min(mine, key=lambda x: (x["people"] is None, x["price"]))
    pool = [(r, x) for r, x in nc.open_sets(recs, kind) if r is not rec and (rec["city"] in ("連鎖", r["city"]))]
    if s["people"]:
        pool, key = [(r, x) for r, x in pool if nc.band(x) == nc.band(s)], lambda x: ny.mid(x)
    else:
        key = lambda x: ny.total(x)  # noqa: E731
    best = {}
    for r, x in pool:  # one set of each restaurant: the one nearest to this one
        d = abs(key(x) - key(s))
        if r["slug"] not in best or (d, x["price"], x["name"]) < best[r["slug"]][0]:
            best[r["slug"]] = ((d, x["price"], x["name"]), r, x)
    less = sorted((v for v in best.values() if key(v[2]) <= key(s)), key=lambda v: (v[0], v[1]["slug"]))[:3]
    more = sorted((v for v in best.values() if key(v[2]) > key(s)), key=lambda v: (v[0], v[1]["slug"]))[:3]
    rows = sorted([(r, x) for _, r, x in less + more], key=lambda v: (key(v[1]), v[0]["slug"]))
    return (s, len(pool), len({r["slug"] for r, _ in pool}), [key(x) for _, x in pool], rows) if len(rows) > 1 else None


def near(rec, recs):
    from tw import ny_county as nc
    out = ""
    for own_kind, kind, what in ((ny.takeaway, ny.takeaway, "外帶"), (ny.dine_in, nc.eat_in, "在店裡吃")):
        got = nearby(rec, recs, own_kind, kind)
        if not got:
            continue
        s, sets, shops, keys, rows = got
        place = "全台" if rec["city"] == "連鎖" else rec["city"]
        if s["people"]:
            head = f"{place} {nc.BANDS[nc.band(s)][0]}{what}的整組"
            words = (f"這家的{esc(s['name'])}每人約 {ny.span(*ny.each(s))} 元。{head}，別家還能訂的有 {shops} 家 {sets} 組，每人中間約 {ny.middle(keys):,} 元。"
                     "下面是每人花費跟它最近的幾家。")
        else:
            words = (f"這家的{esc(s['name'])}是 {ny.total(s):,} 元{'（含服務費）' if s['service'] else ''}，沒寫幾人份。{place}{what}、有寫幾人份又還能訂的，別家有 {shops} 家 {sets} 組。"
                     "下面是總價跟它最近的幾家，可以對一下同樣的錢別家寫給幾個人吃。")
        out += f"<h3>{what}</h3>\n<p>{words}</p>\n" + ny.table(("餐廳、組合", "每人約", "價錢"), [
            (f'<a href="{ny.href(r, "../")}">{esc(r["name_zh"])}</a> <small>{esc(nc.where(r))}</small><br>{esc(x["name"])}<br><small>{len(x["dishes"])} 樣</small>',
             ny.person(x), ny.cost(x)) for r, x in rows])
    return '<h2 id="near">差不多的錢，別家有什麼</h2>\n' + out if out else ""


def kind_of(name):
    return next((k for k, yes, no in KINDS if re.search(yes, name) and not re.search(f"{no}|{NOT_ALONE}", name)), None)


def same(rec, recs):
    """This restaurant's dishes next to the same kind of dish at others: the middle price of all, and some in the same city"""
    if all(ny.vegetarian(s) for s in rec["sets"]) and rec["sets"]:
        return ""
    every = {}
    for r in recs:
        if not r.get("closed"):
            for it in ny.singles_of(r, True):
                k = kind_of(it["name"])
                if k:
                    every.setdefault(k, []).append((r, it))
    rows = []
    for k, _, _ in KINDS:
        mine = [it for it in ny.singles_of(rec, True) if kind_of(it["name"]) == k]
        others = [(r, it) for r, it in every.get(k, []) if r is not rec]
        if not mine or len({r["slug"] for r, _ in others}) < 5:
            continue
        mid = ny.middle([it["price"] for _, it in others])
        low = min(it["price"] for it in mine)
        town = {}
        for r, it in others:
            if rec["city"] == "連鎖" or r["city"] == rec["city"]:
                d = (abs(it["price"] - low), it["price"], it["name"])
                if r["slug"] not in town or d < town[r["slug"]][0]:
                    town[r["slug"]] = (d, r, it)
        close = sorted(sorted(town.values(), key=lambda v: (v[0], v[1]["slug"]))[:3], key=lambda v: (v[2]["price"], v[1]["slug"]))
        rows.append(f"<tr><td><b>{k}</b><br>" + "<br>".join(f"{esc(it['name'])} {it['price']:,} 元" for it in mine)
                    + f'</td><td style="white-space:normal;text-align:left">中間價 {mid:,} 元（{len({r["slug"] for r, _ in others})} 家）'
                    + "".join(f'<br><a href="{ny.href(r, "../")}">{esc(r["name_zh"])}</a> {it["price"]:,} 元' for _, r, it in close) + "</td></tr>")
    if not rows:
        return ""
    place = "全台" if rec["city"] == "連鎖" else rec["city"]
    return ('<h2 id="same">同一種菜，別家單點多少</h2>\n'
            + '<div class="wrap"><table style="min-width:0">\n<thead><tr><th>這家的菜</th><th style="text-align:left">別家</th></tr></thead>\n<tbody>'
            + "".join(rows) + "</tbody></table></div>\n"
            + f"<p><small>用還能訂的店家自己公布的單點價算。中間價是全部照價錢排、排在正中間的那個；下面列的是{place}價錢最近的。份量和用料各家不同，只能當參考。</small></p>\n")


def after(rec, recs):
    """Under the sets and dishes"""
    inside = near(rec, recs) + same(rec, recs)
    return f'<section id="others">\n{inside}</section>\n' if inside else ""
