"""One page per county for the 2027 New Year dishes (年菜), and the tool that works out what a set costs for the reader's
own number of people (2026-12-28: Google asks sites with many similar pages to merge them; only the restaurants listed
in data/newyear2027_own.txt keep a page of their own, every other one is a part of the page of its county, with all its
dishes, prices and source links). check_newyear.py works every figure out again from the transcriptions."""
import json
import re

from tw import newyear as ny
from tw.pages import GOAT, HOME, esc, foot_links, head

BIG = ("台北", "新北", "基隆", "桃園", "台中", "台南", "高雄")  # cities whose districts all end in 區
MANY, NONE = "不只一個地點", "店家沒寫哪一區"
CHARGED = "<p>店家有寫要加服務費的，「每人約」已經加進去；沒寫的，訂的時候問一聲。</p>\n"
BANDS = (("4 個人以下", 1, 4), ("5 到 6 個人", 5, 6), ("7 到 9 個人", 7, 9), ("10 個人", 10, 11), ("12 個人以上", 12, 999))
CSS = (ny.CSS + " h3{font-size:1.05rem;margin:1.6em 0 .3em} section{border-top:1px solid var(--line)} details{margin:.5em 0}"
       " summary{cursor:pointer;color:var(--accent)} #pick{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:end;"
       "background:var(--sec);border-radius:8px;padding:12px} #pick label{display:flex;flex-direction:column;font-size:.9rem;gap:3px}"
       " #pick label.c{flex-direction:row;align-items:center;gap:6px} #pick input,#pick select,#pick-more{font:inherit;color:var(--fg);"
       "background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:6px 8px} #pick input[type=number]{width:6.5em}"
       " #pick-out small{white-space:normal} #pick-out td:first-child{min-width:7.5em}")


def district(rec):
    """The district the restaurant's own address gives; 屏東市 when the county's own city is all it gives; else MANY / NONE."""
    pat = r"[縣市]([\u4e00-\u9fff]{1,3}?區)" if rec["city"] in BIG else r"[縣市]([\u4e00-\u9fff]{1,3}?[區鄉鎮市])"
    got = list(dict.fromkeys(re.findall(pat, rec["address"])))
    if len(got) == 1:
        return got[0]
    town = re.match(r"(屏東|花蓮|宜蘭|南投|台東)市", rec["address"])
    return MANY if got or "；" in rec["address"] or rec["city"] == "連鎖" else town[0] if town else NONE


def band(s):
    """The row of BANDS a set belongs to, by the most people the restaurant says it feeds."""
    return next(i for i, (_, lo, hi) in enumerate(BANDS) if lo <= s["people"][1] <= hi)


def open_sets(recs, kind):
    """Every set of a kind (ny.takeaway / eat_in) that can still be ordered and says for how many people it is, as it costs that way"""
    return [(r, ny.had(s, kind is eat_in)) for r in recs if not r.get("closed") for s in r["sets"] if kind(s) and isinstance(s["people"], list) and not ny.sold_out(s)]


def eat_in(s):
    """Can be eaten at the restaurant: 內用, or 內用或外帶"""
    return "內用" in s["how"] and not ny.unsaid(s)


def way(s):
    """For pick.js: 1 takeaway only, 0 at the restaurant only, 3 both, 2 the restaurant does not say"""
    return 2 if ny.unsaid(s) else 3 if ny.takeaway(s) and eat_in(s) else int(ny.takeaway(s))


def cheapest(rows):
    return sorted(rows, key=lambda x: (ny.mid(x[1]), x[1]["price"], x[0]["slug"], x[1]["name"]))


def day_of(rec):
    return re.search(r"\d{4}-\d\d-\d\d", rec["deadline"])[0]


def short(day):
    return f"{int(day[5:7])}/{int(day[8:])}"


def rows_of(rows, base):
    return [(f'<a href="{ny.href(r, base)}">{esc(r["name_zh"])}</a> <small>{esc(where(r))}</small><br>{esc(s["name"])}<br>{ny.when(s)}', ny.person(s), ny.cost(s))
            for r, s in rows]


def where(rec):
    d = district(rec)
    return rec["city"] + ("" if d in (MANY, NONE) else d)


THREE = ("餐廳、組合", "每人約", "價錢")


def by_people(rows, base, top, name):
    """The cheapest sets per person for each number of people."""
    out = ""
    for i, (label, _, _) in enumerate(BANDS):
        mine = cheapest([x for x in rows if band(x[1]) == i])
        if mine:
            out += (f"<h3>{label}：{name} {len(mine)} 組" + (f"，每人最便宜的 {top} 組" if len(mine) > top else "")
                    + f"</h3>\n<p>中間的一組每人約 {ny.middle([ny.mid(s) for _, s in mine]):,} 元。</p>\n" + ny.table(THREE, rows_of(mine[:top], base)))
    return out


def picker(recs, base, city=""):
    """The form; pick.js fills in the answers from sets.json. Without JavaScript the tables below it say the same."""
    cities = [c for c in ny.CITIES if any(r["city"] == c for r in recs)]
    return (f'<h2 id="pick-h">你家幾個人？直接算哪一組最便宜</h2>\n<form id="pick" data-base="{base}" onsubmit="return false">'
            '<label>幾個人吃<input id="p-n" type="number" min="1" max="60" value="6" inputmode="numeric"></label>'
            '<label>在哪裡<select id="p-c"><option value="">全台灣</option>'
            + "".join(f'<option{" selected" if c == city else ""}>{c}</option>' for c in cities) + "</select></label>"
            '<label>怎麼吃<select id="p-w"><option value="1">外帶回家</option><option value="0">在餐廳吃</option></select></label>'
            '<label>總共最多花（元）<input id="p-b" type="number" min="0" step="500" placeholder="不限" inputmode="numeric"></label>'
            '<label class="c"><input id="p-f" type="checkbox">要有佛跳牆</label><label class="c"><input id="p-v" type="checkbox">只看素食</label></form>\n'
            '<p id="pick-say" aria-live="polite"><small>人數比一組多的時候，會算要買幾組。這個工具要開 JavaScript；沒開也沒關係，下面照人數分好了。</small></p>\n'
            '<div id="pick-out"></div>\n<p><button type="button" id="pick-more" hidden>再看 15 組</button></p>\n'
            f'<script defer src="{base}pick.js"></script>\n')


def sets_json(recs):
    """What pick.js reads: [address, name, place] of every restaurant and, for every set that can still be ordered, [restaurant,
    name, fewest people, most people (0: the restaurant does not say), cost with the service charge, service charge in
    percent, way(), 佛跳牆 in it, vegetarian, when, what the restaurant adds]; then, for a set that costs more to eat in, the
    cost and the charge to eat in."""
    shops, sets = [], []
    for r in recs:
        mine = [] if r.get("closed") else [s for s in r["sets"] if not ny.sold_out(s)]
        if mine:
            shops.append([ny.href(r), r["name_zh"], r["city"], where(r)])
        for s in mine:
            lo, hi = (1, 1) if s["people"] == "each" else s["people"] or (0, 0)
            sets.append([len(shops) - 1, s["name"], lo, hi, ny.total(s), s["service"], way(s),
                         int(any("佛跳牆" in d for d in s["dishes"])), int(ny.vegetarian(s)), s["when"], s["status"]]
                        + ([ny.total(ny.had(s, True)), s["service_in"]] if "service_in" in s else []))
    return json.dumps({"shops": shops, "sets": sets}, ensure_ascii=False, separators=(",", ":")) + "\n"


PICK_JS = """(function () {
  var f = document.getElementById("pick"), out = document.getElementById("pick-out"), say = document.getElementById("pick-say");
  var more = document.getElementById("pick-more"), base = f.getAttribute("data-base"), D = null, show = 15;
  function el(id) { return document.getElementById(id); }
  function n(x) { return String(x).replace(/\\B(?=(\\d{3})+$)/g, ","); }
  function put(tag, text, to) { var e = document.createElement(tag); if (text !== null) e.textContent = text; to.appendChild(e); return e; }
  function find(p, city, way, most, wall, green) {
    var rows = [], bare = 0;
    D.sets.forEach(function (s) {
      var shop = D.shops[s[0]];
      if ((city && shop[2] !== city) || (s[6] !== way && s[6] < 2) || (wall && !s[7]) || (green && !s[8])) return;
      if (!s[3]) { bare += 1; return; }
      var i = !way && s.length > 11 ? 11 : 4, k = Math.ceil(p / s[3]), cost = k * s[i];
      if (!most || cost <= most) rows.push({ cost: cost, k: k, pct: s[i + 1], s: s, shop: shop });
    });
    rows.sort(function (a, b) { return a.cost - b.cost || a.k - b.k || a.s[0] - b.s[0]; });
    return { rows: rows, bare: bare };
  }
  function draw() {
    var p = Math.min(60, Math.max(1, parseInt(el("p-n").value, 10) || 1)), city = el("p-c").value, way = Number(el("p-w").value);
    var got = find(p, city, way, parseInt(el("p-b").value, 10) || 0, el("p-f").checked, el("p-v").checked), rows = got.rows;
    out.textContent = "";
    say.textContent = (city || "全台灣") + "、" + p + " 個人、" + (way ? "外帶" : "在餐廳吃") + "：" + (rows.length ? "還能訂的有 " + rows.length
      + " 組，照總共要花多少排。" : "沒有符合的，人數、預算或地區放寬一點。") + (got.bare ? "另外 " + got.bare + " 組店家沒寫幾人份，算不出來。" : "");
    more.hidden = rows.length <= show;
    if (!rows.length) return;
    var wrap = put("div", null, out), t = put("table", null, wrap), h = put("tr", null, put("thead", null, t)), b = put("tbody", null, t);
    wrap.className = "wrap"; t.style.minWidth = "0";
    ["餐廳、組合", "總共", "每人約"].forEach(function (x) { put("th", x, h); });
    rows.slice(0, show).forEach(function (r) {
      var tr = put("tr", null, b), a = put("td", null, tr), c = put("td", null, tr), link = put("a", r.shop[1], a);
      link.href = base + r.shop[0]; put("small", " " + r.shop[3], a); put("br", null, a); a.appendChild(document.createTextNode(r.s[1]));
      [(r.s[3] === 1 ? "每位計價" : (r.s[2] === r.s[3] ? r.s[3] : r.s[2] + "–" + r.s[3]) + " 人份"), r.s[6] === 2 ? "店家沒寫內用還是外帶，先問" : r.s[6] === 3 ? "內用、外帶都可以" : "", r.s[9], r.s[10]]
        .forEach(function (x) { if (x) { put("br", null, a); put("small", x, a); } });
      c.appendChild(document.createTextNode(n(r.cost) + " 元")); put("br", null, c);
      put("small", (r.s[3] === 1 ? r.k + " 位" : r.k + " 組") + (r.pct ? "，含 " + r.pct + "% 服務費" : ""), c);
      put("td", n(Math.floor((2 * r.cost + p) / (2 * p))) + " 元", tr);
    });
  }
  function go() { show = 15; draw(); }
  fetch(base + "sets.json").then(function (r) { return r.json(); }).then(function (d) {
    D = d; f.addEventListener("input", go); f.addEventListener("change", go);
    more.addEventListener("click", function () { show += 15; draw(); }); draw();
  }).catch(function () { say.textContent = "資料沒有讀到，請重新整理；下面照人數分好的表也可以看。"; });
})();
"""


def intro(city, recs, everyone):
    """What the figures of this county say, in sentences: each one is there only when the county has something for it."""
    ta, di = open_sets(recs, ny.takeaway), open_sets(recs, eat_in)
    out = []
    ten, all_ten = [x for x in ta if band(x[1]) == 3], [x for x in open_sets(everyone, ny.takeaway) if band(x[1]) == 3]
    if len(ten) >= 3:
        a, b = ny.middle([ny.mid(s) for _, s in ten]), ny.middle([ny.mid(s) for _, s in all_ten])
        out.append(f"外帶 10 人份，{city}有 {len(ten)} 組還能訂，排在正中間的每人約 {a:,} 元，"
                   + (f"比全部 {len(everyone)} 家的 {b:,} 元" + (f"貴 {a - b:,} 元" if a > b else f"便宜 {b - a:,} 元") if a != b else f"跟全部 {len(everyone)} 家的中間一樣") + "。")
    for i, who in ((0, "只有 4 個人以下"), (1, "有 5、6 個人")):
        mine = cheapest([x for x in ta if band(x[1]) == i])
        if mine:
            r, s = mine[0]
            out.append(f"家裡{who}，外帶有 {len(mine)} 組剛好的，每人最便宜的是{esc(r['name_zh'])}的{esc(s['name'])}，{s['price']:,} 元，每人約 {ny.span(*ny.each(s))} 元。")
    if ta and not any(band(s) < 2 for _, s in ta):
        out.append("店家有寫幾人份的外帶，沒有一組是 6 個人以下的；人少的話，買單點比較剛好，或問店家能不能做小份的。")
    table10 = [x for x in di if band(x[1]) == 3]
    if len(table10) >= 3:
        r, s = cheapest(table10)[0]
        out.append(f"在餐廳吃，10 個人一桌的有 {len(table10)} 組，店家有寫的服務費算進去，排在正中間的每人約 {ny.middle([ny.mid(x) for _, x in table10]):,} 元，"
                   f"最便宜的是{esc(r['name_zh'])}的{esc(s['name'])}，每人約 {ny.span(*ny.each(s))} 元。")
    late = sorted((day_of(r), r["slug"], r["name_zh"]) for r in recs if r.get("deadline") and not r.get("closed"))
    if late:
        first = [x for x in late if x[0] == late[0][0]]
        who = "、".join(esc(x[2]) for x in first)
        out.append(f"有寫最晚哪天訂的 {len(late)} 家裡，最早截止的是 {short(late[0][0])}（{who}）。" if len(late) > 1
                   else f"只有{who}寫了最晚哪天訂：{short(late[0][0])}。其他的要打電話問。" if len(recs) > 1 else f"最晚 {short(late[0][0])} 要訂。")
    bare = unsized(recs)
    if bare:
        v = [s["price"] for _, s in bare]
        out.append(f"有 {len(bare)} 組店家沒寫幾人份，{ny.span(min(v), max(v))} 元，算不出每人多少，訂之前先問這個。")
    return out


def unsized(recs):
    """The sets that can still be ordered and do not say for how many people they are, by price"""
    return sorted(((r, s) for r in recs if not r.get("closed") for s in r["sets"] if s["people"] is None and not ny.sold_out(s)),
                  key=lambda x: (x[1]["price"], x[0]["slug"], x[1]["name"]))


def dishes_of(rec):
    """Every dish of every set, and every dish sold one by one, folded away under a line that says what is in it."""
    out = ""
    for s in rec["sets"]:
        out += (f"<details><summary>{esc(s['name'])}：{len(s['dishes'])} 樣菜</summary><ul>"
                + "".join(f"<li>{esc(d)}</li>" for d in s["dishes"]) + "</ul></details>\n")
    for g in rec["singles"]:
        v = [it["price"] for it in g["items"]]
        out += (f"<details><summary>{esc(g['title'])}（{len(v)} 樣，{ny.span(min(v), max(v))} 元）</summary>\n" + ny.table(("品項", "價錢（新台幣）"), [
            (esc(it["name"]) + (f"<br><small>{esc(it['note'])}</small>" if it.get("note") else ""), f"{it['price']:,}") for it in g["items"]]) + "</details>\n")
    return out


def part(rec):
    """A restaurant without a page of its own: everything we have on it."""
    info = "．".join([esc(rec["address"]), f"電話 {esc(rec['phone'])}"] + ([f"營業時間 {esc(rec['hours'])}"] if rec.get("hours") else []))
    sums = "".join(f"{s['name']}每道菜的價錢加起來是 {a:,} 元，" + (f"整組少 {a - s['price']:,} 元。" if a > s["price"] else f"整組反而多 {s['price'] - a:,} 元。" if a < s["price"] else "跟整組一樣。")
                   for s, a in ((s, ny.one_by_one(rec, s)) for s in rec["sets"]) if a)
    return (f'<section id="{rec["slug"]}">\n<h3>{esc(rec["name_zh"])} {ny.YEAR} 年菜：{esc(ny.from_price(rec))}</h3>\n<p class="meta">{info}</p>\n'
            + (ny.table(("組合", "每人約", "價錢"), [(f"{esc(s['name'])}<br>{ny.when(s)}", ny.person(s), ny.cost(s)) for s in rec["sets"]]) if rec["sets"] else "")
            + dishes_of(rec) + (f"<p>{esc(sums)}</p>\n" if sums else "") + f"<p><b>怎麼訂：</b>{esc(rec['order'])}</p>\n"
            + (f"<p><b>最晚訂購：</b>{esc(rec['deadline'])}</p>\n" if rec.get("deadline") else "") + (f"<p>{esc(rec['note'])}</p>\n" if rec.get("note") else "")
            + f'<p><small>出處：店家自己的 {ny.posts_text(rec)}，{rec["checked"]} 查證</small></p>\n</section>\n')


def linked(rec):
    """A restaurant that has a page of its own: one line."""
    return (f'<section id="{rec["slug"]}">\n<h3><a href="../{rec["slug"]}/">{esc(rec["name_zh"])} {ny.YEAR} 年菜</a>：{esc(ny.from_price(rec))}</h3>\n'
            f'<p class="meta">{esc(rec["address"])}．{ny.said(rec)}．菜色、怎麼訂、你家人數怎麼買，看它自己那頁</p>\n</section>\n')


def county(city, recs, everyone):
    """recs: the restaurants of this county; everyone: all of them"""
    day, n = ny.checked_days(recs), len(recs)
    sets = [s for r in recs for s in r["sets"]]
    town = "連鎖餐廳" if city == "連鎖" else city
    ta, di = open_sets(recs, ny.takeaway), open_sets(recs, eat_in)
    groups = {}
    for r in recs:
        groups.setdefault(district(r), []).append(r)
    last = {MANY: 1, NONE: 2}
    order = sorted(groups, key=lambda d: (last.get(d, 0), -len(groups[d]), d))
    head_of = lambda d: f"{d}年菜" if d not in last else d  # noqa: E731
    out = head(f"{town} {ny.YEAR} 年菜：{n} 家餐廳的價錢、幾人份、怎麼訂" + (f"，外帶每人約 {min(ny.each(s)[0] for _, s in ta):,} 元起" if ta else "") + " | Menu Check",
               f"{town} {n} 家餐廳自己公布的 {ny.YEAR} 年菜：{'、'.join(d for d in order if d not in last)}。" * bool([d for d in order if d not in last])
               + f"輸入幾個人就算出哪一組最便宜，每家有哪些菜、幾點取、最晚哪天訂。{day} 查證。", css=CSS)
    out += (f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../../">台灣菜單</a> › <a href="../">{ny.YEAR} 年菜價格比較</a></p>\n'
            f"<h1>{town} {ny.YEAR} 年菜：{n} 家餐廳的價錢、幾人份、怎麼訂</h1>\n"
            f'<p class="meta">照每家餐廳自己在{ny.where_from(recs)}公布的菜單抄成文字，{day} 查證．除夕是 {ny.EVE}．價錢、數量、還能不能訂，以店家為準</p>\n')
    out += picker(everyone, "../", city)
    say = intro(town, recs, everyone)
    out += f"<h2>{town}年菜的行情</h2>\n<ul>" + "".join(f"<li>{x}</li>" for x in say) + "</ul>\n" if say else ""
    if len(groups) > 1 and n > 4:
        out += "<p><b>照地區看：</b>" + " · ".join(f'<a href="#area-{i}">{head_of(d)}（{len(groups[d])} 家）</a>' for i, d in enumerate(order, 1)) + "</p>\n"
    for rows, name, title in ((ta, "外帶", "外帶：照人數看每人多少錢"), (di, "內用", "在餐廳吃：照人數看每人多少錢")):
        if len(rows) > 3:
            out += f"<h2>{title}</h2>\n" + (CHARGED if name == "內用" and any(s["service"] for _, s in rows) else "") + by_people(rows, "../", 5, name)
    bare = unsized(recs)
    if len(bare) > 3:
        out += (f"<h2>店家沒寫幾人份的 {len(bare)} 組，照價錢排</h2>\n" + (f"<p>先列最便宜的 10 組，其他的在下面每一家裡。</p>\n" if len(bare) > 10 else "")
                + ny.table(("餐廳、組合", "價錢", "幾樣菜"), [(a, f"{s['price']:,} 元" + ny.extra(s), f"{len(s['dishes'])} 樣")
                                                      for (a, _, _), (_, s) in zip(rows_of(bare[:10], "../"), bare[:10])]))
    for i, d in enumerate(order, 1):
        if len(groups) > 1 and n > 4:
            out += f'<h2 id="area-{i}">{head_of(d)}（{len(groups[d])} 家）</h2>\n'
        elif i == 1:
            out += f"<h2>{n} 家的菜單</h2>\n"
        out += "".join(linked(r) if r["own"] else part(r) for r in sorted(groups[d], key=lambda r: r["slug"]))
    out += ("<p><small>「每人約」是價錢（有服務費的加進去）除以店家寫的人數，四捨五入到元；店家寫一個範圍的，排順序用中間算。只放文字，不放店家照片。"
            "Menu Check 不是這些店家的官方網站，跟店家沒有合作關係。</small></p>\n")
    assert sets or any(r["singles"] for r in recs)
    return out + foot_links() + f"</main>{GOAT}</body></html>\n"


def moved(rec):
    """What is left at the old address of a restaurant that is now a part of the page of its county: Google reads an instant
    refresh as a permanent redirect (developers.google.com/search/docs/crawling-indexing/301-redirects). No ad code."""
    to = f"{ny.URL}{ny.href(rec)}"
    return (f'<!doctype html>\n<html lang="zh-Hant-TW"><head><meta charset="utf-8">\n<meta http-equiv="refresh" content="0; url={to}">\n'
            f'<link rel="canonical" href="{ny.URL}{ny.AT[rec["city"]]}/">\n<title>{esc(rec["name_zh"])} {ny.YEAR} 年菜 | Menu Check</title></head>\n'
            f'<body><p><a href="{to}">{esc(rec["name_zh"])} {ny.YEAR} 年菜</a></p></body></html>\n')
