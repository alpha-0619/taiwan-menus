"""Build docs/ (the published site) from data/*.json: one page per chain, the home page, sitemap.xml, llms.txt."""
import html
import json
import re
from pathlib import Path

SITE_URL = "https://alpha-0619.github.io/taiwan-menus"
HOME = "https://alpha-0619.github.io/"  # the page linking every Menu Check site, with About and Privacy
FOOT = {"zh": ("關於 Menu Check", "隱私權政策"), "en": ("About Menu Check", "Privacy policy"),
        "ja": ("Menu Checkについて", "プライバシーポリシー"), "ko": ("Menu Check 소개", "개인정보 처리방침")}
GOAT ='<script data-goatcounter="https://menucheck.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>'
STYLE = """:root{--bg:#fff;--fg:#1c1c1c;--muted:#666;--line:#e3e3e3;--sec:#f4f1ea;--accent:#7a4b12}
@media (prefers-color-scheme:dark){:root{--bg:#151515;--fg:#eee;--muted:#aaa;--line:#333;--sec:#24211c;--accent:#e0b070}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,"Noto Sans TC","Microsoft JhengHei",sans-serif}
main{max-width:880px;margin:0 auto;padding:16px}
h1{font-size:1.5rem;margin:.4em 0} .meta{color:var(--muted);font-size:.92rem}
a{color:var(--accent)} .wrap{overflow-x:auto;margin:1em 0}
table{border-collapse:collapse;width:100%;min-width:560px} th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
thead th{font-size:.85rem;color:var(--muted)} tr.sec th{background:var(--sec);font-size:.95rem}
td:not(:first-child){white-space:nowrap}
tbody td:first-child,thead th:first-child{position:sticky;left:0;background:var(--bg);min-width:8.5em;z-index:1}
tr.sec th{position:sticky;left:0} ul{padding-left:1.2em} small{color:var(--muted)}"""


def esc(s):
    return html.escape(str(s or ""), quote=True)


def cell(p):
    """{'中': 35, '大': 40} -> '中 35 大 40'; {'單價': 50} -> '50'; {'單片': 80} -> '80／單片'; {'加價': 10} -> '+10';
    {'起': 499} -> '499 起' (a starting price, as a shop's own site prints 'NT$499 起')."""
    if not p:
        return "—"
    return " ".join(f"{v}" if k == "單價" else f"+{v}" if k == "加價" else f"{v} 起" if k == "起"
                    else f"{k} {v}" if k in ("小", "中", "大", "M", "L") else f"{v}／{k}" for k, v in p.items())


def with_service(v, pct):
    """A price with the shop's service charge added, to the nearest dollar (half up): 459 at 10% -> 505."""
    return (v * (100 + pct) + 50) // 100


def price_range(price_dicts):
    """'價錢從 60 元到 390 元' needs the lowest and highest price; an add-on ('加價') is not a price of its own."""
    vals = [v for p in price_dicts for k, v in (p or {}).items() if k != "加價"]
    return (min(vals), max(vals)) if vals else None


def nutrition(lines, sizes=("大杯", "中杯")):
    """('大杯', sugar, kcal) as printed; the 中杯 line when there is none for a large."""
    for size in sizes:
        for i, line in enumerate(lines):
            if line.startswith(f"【{size}】") and i + 1 < len(lines):
                m = re.search(r"糖量：\s*([\d.]+)\s*g\s*；\s*熱量：\s*([\d.]+)\s*[Kk]cal", lines[i + 1])
                if m:
                    return size, m.group(1), m.group(2)
        for line in lines:  # the newer drinks are printed as '大：總糖量 45.0 g - 熱量 180.0 Kcal'
            m = re.match(rf"{size[0]}杯?：總糖量\s*([\d.]+)\s*g\s*-\s*熱量\s*([\d.]+)\s*[Kk]cal", line)
            if m:
                return size, m.group(1), m.group(2)
    return None


# The AdSense code snippet (support.google.com/adsense/answer/7584263), its own line in every page's head. 2026-12-21:
# he said put it up now while the AdSense review runs; Google writes that long waits usually mean the code is not on
# pages people visit. Every page of this site comes through head(), and none is a search or error screen (Google does
# not allow ads on those, support.google.com/publisherpolicies/answer/11112688). site/check_adsense.py checks it.
AD_TAG = ('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-3454011844535656"'
          ' crossorigin="anonymous"></script>\n')


def head(title, desc, ld=None, lang="zh-Hant-TW", alts=(), css="", og=None):
    """og = (page url, picture url): the preview Facebook, Threads and LINE show when the link is shared (2026-12-17,
    only the New Year comparison page passes it, so every other page is written exactly as before)."""
    share = ("" if not og else
             '<meta property="og:type" content="website">\n<meta property="og:locale" content="zh_TW">\n'
             f'<meta property="og:title" content="{esc(title)}">\n<meta property="og:description" content="{esc(desc)}">\n'
             f'<meta property="og:url" content="{esc(og[0])}">\n<meta property="og:image" content="{esc(og[1])}">\n'
             '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
             '<meta name="twitter:card" content="summary_large_image">\n')
    return (f'<!doctype html>\n<html lang="{lang}"><head><meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">\n{AD_TAG}<title>{esc(title)}</title>\n'
            f'<meta name="description" content="{esc(desc)}">\n' + share
            + "".join(f'<link rel="alternate" hreflang="{h}" href="{esc(u)}">\n' for h, u in alts)
            + (f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n' if ld else "")
            + f"<style>{STYLE}{css}</style></head><body><main>\n")


def foot_links(lang="zh"):
    """About and Privacy, on every page (AdSense asks for clear navigation and a privacy policy)."""
    about, privacy = FOOT[lang]
    return f'<p><small><a href="{HOME}about/">{about}</a> · <a href="{HOME}privacy/">{privacy}</a></small></p>\n'


MORE_HEAD = {"zh": "其他店家的菜單", "en": "Other menus in English", "ja": "ほかのお店のメニュー", "ko": "다른 가게 메뉴"}


def more_links(lang, lst, slug, langs=()):
    """Links to the other pages of the same language, at the foot of a shop or chain page (2026-12-01). Google re-reads
    pages it already shows, but they linked only the list page, so it never met the newer pages (Search Console: no
    referring page, URL unknown to Google). lst is (slug, name) in the order that language's list page shows; langs are
    the languages with a list page, linked from the Chinese pages."""
    pre = f"{SITE_URL}/" + ("" if lang == "zh" else f"{lang}/")
    links = " · ".join(f'<a href="{pre}{s}/">{esc(n)}</a>' for s, n in lst if s != slug)
    if not links:
        return ""
    out = f"<h2>{MORE_HEAD[lang]}</h2>\n<p>{links}</p>\n"
    if langs:
        out += "<p>外語版：" + " · ".join(f'<a href="{SITE_URL}/{l}/">{LANG[l]}</a>' for l in langs) + "</p>\n"
    return out


def all_menus(n, langs):
    """At the foot of a Chinese page: the way to every other menu, without printing all their names on every page."""
    return (f'<p><a href="../">全部 {n} 家菜單，看兩個人各要花多少</a></p>\n'
            + (f'<p class="meta">外語版：{" · ".join(f"""<a href="../{l}/" hreflang="{l}" lang="{l}">{LANG[l]}</a>""" for l in langs)}</p>\n'
               if langs else ""))


def is_shop(rec):
    """A restaurant's own menu, either sent to us (store_provided), posted on its own social page (store_posted) or
    printed on its own website (official_site, typed out by hand from the menu page): one date, no daily re-check."""
    return rec.get("kind") in ("store_provided", "store_posted", "official_site")


def is_posted(rec):
    return rec.get("kind") == "store_posted"


def is_official(rec):
    return rec.get("kind") == "official_site"


def shop_dated(rec):
    """'店家 2026-10-25 提供' for a menu the shop sent us; '店家公布，2026-10-26 查證' for one it posted itself;
    '官網菜單，2026-12-02 查證' for one typed from its own website."""
    if is_official(rec):
        return f"官網菜單，{rec['checked']} 查證"
    return f"店家公布，{rec['checked']} 查證" if is_posted(rec) else f"店家 {rec['checked']} 提供"


def has_service(rec):
    return any(s.get("service") for s in rec["sections"])


OTHER_NAMES = (("name_en", "en", "英"), ("name_ja", "ja", "日"), ("name_ko", "ko", "韓"))

# Pages in a visitor's language: the shop's own name for each dish (name_en) or, where it has none, our translation
# (our_en, 2026-12-04); the page says whose words they are.
LANG = {"en": "English", "ja": "日本語", "ko": "한국어"}
CITY = {"台北": {"en": "Taipei", "ja": "台北", "ko": "타이베이"}, "台南": {"en": "Tainan", "ja": "台南", "ko": "타이난"},
        "花蓮": {"en": "Hualien", "ja": "花蓮", "ko": "화롄"}}
SIZE = {"en": {"大": "Large", "中": "Medium", "小": "Small"}, "ja": {"大": "大", "中": "中", "小": "小"},
        "ko": {"大": "대", "中": "중", "小": "소"}}
LANG_CSS = ("td:not(:first-child){white-space:normal} .zh{font-size:1.15rem;font-weight:600}"
            "main{padding-bottom:96px} [hidden]{display:none!important}"
            "button{font:inherit;color:var(--fg);background:var(--sec);border:1px solid var(--line);border-radius:6px;"
            "padding:6px 10px;cursor:pointer} button.add{display:block;margin:0 0 4px;white-space:nowrap}"
            "#bar{position:fixed;left:0;right:0;bottom:0;z-index:5;display:flex;flex-wrap:wrap;gap:8px;align-items:center;"
            "padding:10px 16px;background:var(--bg);border-top:1px solid var(--line)} #bar span{flex:1 1 auto}"
            "#card{position:fixed;inset:0;z-index:6;overflow:auto;padding:16px;background:var(--bg)}"
            ".big{font-size:1.7rem;font-weight:700;margin:.4em 0} #lines{list-style:none;padding:0}"
            "#lines li{display:grid;grid-template-columns:1fr auto auto auto;gap:8px;align-items:center;font-size:1.5rem;"
            "padding:8px 0;border-bottom:1px solid var(--line)} #lines .zhl{font-weight:700}"
            "#lines button{min-width:44px;min-height:44px}")

# The order screen: a visitor taps prices, then shows the staff their dishes in Chinese with the total.
ORDER = {
    "en": {"tap": "Tap a price to add the dish to your order. The order screen lists your dishes in Chinese, "
                  "ready to show the staff.",
           "bar": "Your order", "item": "item", "items": "items", "show": "Show the staff", "clear": "Clear",
           "hint": "Show this screen to the staff.", "close": "Back to the menu",
           "note": "The total adds up the prices on this page; the price at the shop is final.",
           "less": "One less", "more": "One more"},
    "ja": {"tap": "料金をタップすると注文リストに入ります。注文画面には料理名が中国語で出るので、そのまま店員に見せられます。",
           "bar": "注文リスト", "item": "品", "items": "品", "show": "店員に見せる", "clear": "クリア",
           "hint": "この画面を店員に見せてください。", "close": "メニューに戻る",
           "note": "合計はこのページの料金を足したものです。お店の表示価格が優先です。",
           "less": "1つ減らす", "more": "1つ増やす"},
    "ko": {"tap": "가격을 누르면 주문 목록에 들어갑니다. 주문 화면에는 메뉴 이름이 중국어로 나와서 그대로 직원에게 보여 줄 수 있습니다.",
           "bar": "주문 목록", "item": "개", "items": "개", "show": "직원에게 보여 주기", "clear": "지우기",
           "hint": "이 화면을 직원에게 보여 주세요.", "close": "메뉴로 돌아가기",
           "note": "합계는 이 페이지의 가격을 더한 것입니다. 가게에 표시된 가격이 우선입니다.",
           "less": "하나 빼기", "more": "하나 더"},
}
ORDER_JS = """(function () {
  var T = JSON.parse(document.getElementById("order-text").textContent), order = [];
  var bar = document.getElementById("bar"), sum = document.getElementById("sum"), card = document.getElementById("card");
  var lines = document.getElementById("lines"), tot = document.getElementById("tot");
  function draw() {
    var n = 0, s = 0;
    order = order.filter(function (o) { return o.q > 0; });
    lines.textContent = "";
    order.forEach(function (o) {
      n += o.q; s += o.q * o.p;
      var li = document.createElement("li"), name = document.createElement("span"), pr = document.createElement("span");
      name.className = "zhl"; name.lang = "zh-Hant"; name.textContent = o.zh + " \\u00d7 " + o.q;
      pr.textContent = o.q * o.p;
      li.appendChild(name); li.appendChild(pr);
      [["\\u2212", -1, T.less], ["+", 1, T.more]].forEach(function (b) {
        var btn = document.createElement("button");
        btn.type = "button"; btn.textContent = b[0]; btn.setAttribute("aria-label", b[2] + ": " + o.zh);
        btn.onclick = function () { o.q += b[1]; draw(); };
        li.appendChild(btn);
      });
      lines.appendChild(li);
    });
    tot.textContent = "\\u5408\\u8a08 " + s + " \\u5143";
    sum.textContent = T.bar + ": " + n + " " + (n === 1 ? T.item : T.items) + " \\u00b7 NT$ " + s;
    bar.hidden = n === 0;
    if (n === 0) card.hidden = true;
  }
  Array.prototype.forEach.call(document.querySelectorAll("button.add"), function (b) {
    b.onclick = function () {
      var o = order.filter(function (x) { return x.zh === b.getAttribute("data-zh"); })[0];
      if (o) o.q += 1; else order.push({zh: b.getAttribute("data-zh"), p: Number(b.getAttribute("data-p")), q: 1});
      draw();
    };
  });
  document.getElementById("show").onclick = function () { card.hidden = false; };
  document.getElementById("close").onclick = function () { card.hidden = true; };
  document.getElementById("clr").onclick = function () { order = []; draw(); };
})();"""


def lang_sections(rec, lang):
    """The sections a page in this language shows. A menu from the shop's own website: the sections whose every dish
    the shop itself named in that language (its foreign-language menu pages leave out what it sells only to people in
    Taiwan, such as home delivery); a section named for only some dishes is an error. Any other menu: all sections."""
    if not is_official(rec):
        return rec["sections"]
    out = []
    for s in rec["sections"]:
        named = [bool(it.get(f"name_{lang}")) for it in s["items"]]
        if all(named):
            out.append(s)
        elif any(named):
            raise ValueError(f"{rec['slug']}: section {s['name']!r} has {lang} names for only some dishes")
    return out


def dish(it, lang):
    """(name, ours): the shop's own name for the dish in that language, or our translation where it has none."""
    return (it[f"name_{lang}"], False) if it.get(f"name_{lang}") else (it.get(f"our_{lang}"), True)


def page_langs(rec):
    """Languages every dish has a name in (the shop's or ours), for shops whose name and city we have in that language."""
    return [l for l in LANG if is_shop(rec) and rec.get(f"name_{l}") and rec["city"] in CITY and lang_sections(rec, l)
            and all(dish(it, l)[0] for s in lang_sections(rec, l) for it in s["items"])]


def whose(rec, lang):
    """Whose words the dish names on the page in this language are: 'shop', 'ours', or 'both' (ours are marked *)."""
    ours = {dish(it, lang)[1] for s in lang_sections(rec, lang) for it in s["items"]}
    return "both" if len(ours) == 2 else "ours" if True in ours else "shop"


# The same three cases in the sentences of the pages.
WHOSE_ZH = {"shop": "店家自己的外文菜單", "both": "外文菜單（菜名照店家自己寫的，店家沒寫的我們補翻，頁上有標）",
            "ours": "外文頁（菜名是我們翻的）"}
WHOSE_LLMS = {"shop": "店家自己的{l}菜單", "both": "{l}菜單，菜名照店家寫的，店家沒寫的由 Menu Check 補翻",
              "ours": "{l}菜單，菜名由 Menu Check 翻譯"}
WHOSE = {
    "en": {"shop": {"title": "the shop's own English menu", "desc": "the shop's own English menu with prices in NT$ ({n} items), typed out as text",
                    "src": "The English dish names are the shop's own.", "th": "the shop's English"},
           "both": {"title": "the shop's menu in English",
                    "desc": "the shop's menu with prices in NT$ ({n} items), in the shop's own English and, where it has none, ours",
                    "src": "The English dish names are the shop's own; the ones marked * are our translation.", "th": "the shop's English, * ours"},
           "ours": {"title": "the menu in English", "desc": "the shop's menu with prices in NT$ ({n} items), dish names translated into English by us",
                    "src": "The shop's menu is in Chinese; the English dish names are our translation.", "th": "our English"}},
    "ja": {"shop": {"title": "お店の日本語メニュー", "desc": "お店自身の日本語メニューと料金（台湾ドル・{n}品）を文字にしました",
                    "src": "日本語の料理名はお店自身の翻訳です。", "th": "お店の日本語"},
           "both": {"title": "日本語メニュー", "desc": "お店のメニューと料金（台湾ドル・{n}品）。料理名はお店の日本語、ないものは当サイトの訳です",
                    "src": "日本語の料理名はお店自身の翻訳で、＊印は当サイトの訳です。", "th": "お店の日本語、＊は当サイトの訳"},
           "ours": {"title": "日本語訳つきメニュー", "desc": "お店のメニューと料金（台湾ドル・{n}品）に日本語訳をつけました",
                    "src": "お店のメニューは中国語で、日本語の料理名は当サイトの訳です。", "th": "当サイトの日本語訳"}},
    "ko": {"shop": {"title": "가게의 한국어 메뉴", "desc": "가게가 직접 만든 한국어 메뉴와 가격(대만 달러, {n}개)을 글자로 옮겼습니다",
                    "src": "한국어 메뉴 이름은 가게가 직접 번역한 것입니다.", "th": "가게의 한국어"},
           "both": {"title": "한국어 메뉴", "desc": "가게 메뉴와 가격(대만 달러, {n}개). 메뉴 이름은 가게의 한국어이고, 없는 것은 저희가 번역했습니다",
                    "src": "한국어 메뉴 이름은 가게가 직접 번역한 것이고, * 표시는 저희가 번역한 것입니다.", "th": "가게의 한국어, *는 저희 번역"},
           "ours": {"title": "한국어 번역 메뉴", "desc": "가게 메뉴와 가격(대만 달러, {n}개)에 한국어 번역을 붙였습니다",
                    "src": "가게 메뉴는 중국어이며, 한국어 메뉴 이름은 저희가 번역한 것입니다.", "th": "저희 한국어 번역"}},
}
STAR = {"en": "* ", "ja": "＊", "ko": "* "}
ASK = {"zh": "時價", "en": "market price (ask)", "ja": "時価", "ko": "시가"}  # a dish whose menu line says 時價
SAY = {"zh": "店家菜單上寫", "en": "On the shop's menu", "ja": "お店のメニューの記載", "ko": "가게 메뉴 안내"}
QUOTE = {"zh": "「{q}」", "en": "“{q}”", "ja": "「{q}」", "ko": "“{q}”"}


def say_line(rec, lang):
    """A notice the shop prints on its menu ('minimum of NT$300 per person'), in the shop's words for that language."""
    q = rec.get(f"say_{lang}")
    return f'<p class="meta">{esc(SAY[lang])}{"：" if lang in ("zh", "ja") else ": "}{esc(QUOTE[lang].format(q=q))}</p>\n' if q else ""


def alts(rec):
    """hreflang links between a shop's Chinese page and its pages in other languages (none if it has none)."""
    langs = page_langs(rec)
    return ((("zh-Hant-TW", f"{SITE_URL}/{rec['slug']}/"),) + tuple((l, f"{SITE_URL}/{l}/{rec['slug']}/") for l in langs)
            if langs else ())


def cell_lang(p, lang):
    """{'大': 70, '小': 35} -> 'Large 70 / Small 35'; {'10個': 70, '1個': 7} -> '70 (10 pcs) / 7 (1 pc)';
    {'1人份': 150, '5人以上': 600} -> '150 (for 1) / 600 (for 5 or more)'."""
    if not p:
        return "—"
    out = []
    for k, v in p.items():
        n, who = re.fullmatch(r"(\d+)個", k), re.fullmatch(r"(\d+)人(份|以上)", k)
        if k == "單價":
            out.append(f"{v}")
        elif k == "起":
            out.append({"en": f"from {v}", "ja": f"{v}から", "ko": f"{v}부터"}[lang])
        elif k in SIZE[lang]:
            out.append(f"{SIZE[lang][k]} {v}")
        elif n:
            count = {"en": f"{n.group(1)} pc" + ("" if n.group(1) == "1" else "s"), "ja": f"{n.group(1)}個",
                     "ko": f"{n.group(1)}개"}[lang]
            out.append(f"{v} ({count})")
        elif who:
            x, more = who.group(1), who.group(2) == "以上"
            out.append({"en": f"{v} (for {x}" + (" or more)" if more else ")"), "ja": f"{v}（{x}人" + ("以上）" if more else "前）"),
                        "ko": f"{v} ({x}인" + (" 이상)" if more else "분)")}[lang])
        else:
            raise ValueError(f"no {lang} label for the price {k!r} in {p}")
    return " / ".join(out)


def price_buttons(p, lang, zh):
    """One button per price, labelled as cell_lang writes it ('+ Large 70'); data-zh is what the order screen
    shows the staff ('牛肉麵（大）')."""
    if not p:
        return "—"
    return "".join(f'<span>{esc(cell_lang({k: v}, lang))}</span>' if k == "起"  # a starting price is not an order line
                   else f'<button type="button" class="add" data-zh="{esc(zh if k == "單價" else f"{zh}（{k}）")}" '
                   f'data-p="{v}">+ {esc(cell_lang({k: v}, lang))}</button>' for k, v in p.items())


# The shop's service charge, worked out for each price of a section the shop says it applies to (2026-12-02).
SVC = {"zh": "含服務費約 {n:,} 元", "en": "≈ NT${n:,} with the {pct}% service charge",
       "ja": "サービス料{pct}%込みで約{n:,}台湾ドル", "ko": "서비스 요금 {pct}% 포함 약 {n:,} 대만 달러"}
# What the daily bot does with a menu from the shop's own website (update.py: OFFICIAL re-reads it, WATCHED compares).
AUTO = {"parse": {"zh": "本頁每天自動對官網重讀一次，價錢變了會跟著改；讀不到時保留上一次的資料，查證日期也不動。",
                  "en": "We re-read the shop's website every day and follow its price changes; on a day it cannot be "
                        "read, the last data and its check date stay.",
                  "ja": "お店のサイトを毎日読み直し、料金が変われば反映します。読めなかった日は前回のデータと確認日のままです。",
                  "ko": "가게 사이트를 매일 다시 읽고 가격이 바뀌면 반영합니다. 읽지 못한 날은 이전 데이터와 확인 날짜가 그대로입니다."},
        "watch": {"zh": "本頁每天自動確認官網的菜單圖有沒有換；換了要人重新看圖抄，在那之前保留上一次的資料，查證日期也不動。"}}
OWN_PAGE = {"en": "The shop's own English menu page", "ja": "お店の日本語メニューページ", "ko": "가게의 한국어 메뉴 페이지"}
SVC_QUOTE = {"en": ". It says: “{q}”", "ja": "。お店のページの記載：「{q}」", "ko": ". 가게 페이지 안내: “{q}”"}
SVC_CARD = {"en": "The shop adds a {pct}% service charge to the dishes marked with it on the menu.",
            "ja": "メニューでサービス料の表示がある料理には、お店が{pct}%のサービス料を加えます。",
            "ko": "메뉴에 서비스 요금이 표시된 메뉴에는 가게가 {pct}% 서비스 요금을 더합니다."}


def service_line(p, pct, lang, short=False):
    """'<br><small>含服務費約 505 元</small>' under the prices of a section with a service charge; '' otherwise. short: the
    amounts of several sizes in one phrase ('含服務費約 495／990 元'), for menus where every dish has the charge."""
    vals = [v for k, v in (p or {}).items() if k not in ("加價", "起")]
    if not pct or not vals:
        return ""
    if short:
        n = ("／" if lang == "zh" else " / NT$" if lang == "en" else " / ").join(f"{with_service(v, pct):,}" for v in vals)
        return f"<br><small>{esc(SVC[lang].replace('{n:,}', '{n}').format(n=n, pct=pct))}</small>"
    return "<br><small>" + " ／ ".join(esc(SVC[lang].format(n=with_service(v, pct), pct=pct)) for v in vals) + "</small>"


def branch_list(rec, lang):
    """Each branch: its name, its address in Chinese, phone and (on the Chinese page) opening hours, as the shop's
    own website gives them."""
    lab = {"zh": None, "en": ("Address in Chinese (show it to your driver)", "Phone"),
           "ja": ("住所（中国語。タクシーで見せる用）", "電話"), "ko": ("주소(중국어, 택시 기사에게 보여 주세요)", "전화")}[lang]
    out = []
    for b in rec["branches"]:
        if lang == "zh":
            out.append("．".join([f"{b['name_zh']}：{b['address']}"] + ([f"電話 {b['phone']}"] if b.get("phone") else [])
                                + ([b["hours"]] if b.get("hours") else [])))
        else:
            out.append(f"{b[f'name_{lang}']} · {b['name_zh']} · {lab[0]}: {b['address']}"
                       + (f" · {lab[1]}: {b['phone']}" if b.get("phone") else ""))
    return '<ul class="meta">' + "".join(f"<li>{esc(x)}</li>" for x in out) + "</ul>\n"


def lang_text(lang, rec, n):
    """The fixed sentences of a shop page in a visitor's language."""
    name, zh, city, day = rec[f"name_{lang}"], rec["name_zh"], CITY[rec["city"]][lang], rec["checked"]
    addr, posted, official = rec.get("address", ""), is_posted(rec), is_official(rec)
    one = not rec.get("branches")  # a shop with branches lists each branch's address under this line
    w = WHOSE[lang][whose(rec, lang)]
    if lang == "en":
        return {"title": f"{name} menu & prices {day[:4]}, {city} ({w['title']}) | Menu Check",
                "desc": f"{name} ({zh}), {city}: {w['desc'].format(n=n)}. Checked {day}.",
                "h1": f"{name} menu & prices",
                "where": f"{zh} · {city}" + (f" · Address in Chinese (show it to your driver): {addr}" if one else ""),
                "phone": "Phone",
                "src": (f"From the menu page on the shop's own website, typed out as text (checked {day})." if official
                        else f"From the menu the shop posted on its own Facebook page, typed out as text (checked {day})."
                        if posted else f"From the menu the shop gave us on {day}, typed out as text.")
                       + f" {w['src']} Prices in NT$; the price at the shop is final.",
                "th": (f"Dish ({w['th']}; show the staff the Chinese under it)", "Price (NT$)"),
                "foot": f"Text only, no photos. Menu Check is not the official site of {name} "
                        "and has no connection with the shop.",
                "menu": f"{name} menu"}
    if lang == "ja":
        return {"title": f"{name}のメニューと料金 {day[:4]}（{city}・{w['title']}）｜Menu Check",
                "desc": f"{city}の{name}：{w['desc'].format(n=n)}。{day}確認。",
                "h1": f"{name} メニューと料金",
                "where": f"{zh}・{city}" + (f"・住所（中国語。タクシーで見せる用）：{addr}" if one else ""), "phone": "電話",
                "src": (f"お店の公式サイトのメニューページを文字にしました（{day}確認）。" if official
                        else f"お店が自分のFacebookページに載せたメニューを文字にしました（{day}確認）。"
                        if posted else f"{day}にお店からもらったメニューを文字にしました。")
                       + f"{w['src']}料金は台湾ドル（NT$）で、お店の表示価格が優先です。",
                "th": (f"料理（{w['th']}。注文時は下の中国語を指さし）", "料金（NT$）"),
                "foot": f"写真はなく、文字だけです。Menu Checkは{name}の公式サイトではなく、お店とは関係ありません。",
                "menu": f"{name} メニュー"}
    return {"title": f"{name} 메뉴와 가격 {day[:4]} ({city}, {w['title']}) | Menu Check",
            "desc": f"{city} {name}: {w['desc'].format(n=n)}. {day} 확인.",
            "h1": f"{name} 메뉴와 가격",
            "where": f"{zh} · {city}" + (f" · 주소(중국어, 택시 기사에게 보여 주세요): {addr}" if one else ""), "phone": "전화",
            "src": (f"가게 공식 사이트의 메뉴 페이지를 글자로 옮겼습니다({day} 확인). " if official
                    else f"가게가 자기 페이스북 페이지에 올린 메뉴를 글자로 옮겼습니다({day} 확인). "
                    if posted else f"{day}에 가게에서 받은 메뉴를 글자로 옮겼습니다. ")
                   + f"{w['src']} 가격은 대만 달러(NT$)이며, 가게에 표시된 가격이 우선입니다.",
            "th": (f"메뉴({w['th']}, 주문할 때 아래 중국어를 가리키세요)", "가격(NT$)"),
            "foot": f"사진 없이 글자만 있습니다. Menu Check는 {name}의 공식 사이트가 아니며 가게와 관련이 없습니다.",
            "menu": f"{name} 메뉴"}


LANG_INDEX = {
    "en": {"title": "Taiwan restaurant menus in English, from the shops | Menu Check",
           "h1": "Taiwan restaurant menus in English",
           "intro": "Menus the restaurants sent us or posted themselves, typed out as text, with prices in NT$. Dish names are "
                    "the shop's own English where it has one and our translation where it has none; each page says "
                    "which, where the menu came from and when we checked it.",
           "item": lambda zh, city, n: f"({zh}, {city}, {n} items)", "nav": "Taiwan",
           "order": "On each page, tap the prices of what you want: the order screen lists it in Chinese with the total, "
                    "ready to show the staff.",
           "foot": "Menu Check is not the official site of these restaurants and has no connection with them."},
    "ja": {"title": "台湾の飲食店メニュー（日本語）｜Menu Check",
           "h1": "台湾の飲食店メニュー（日本語）",
           "intro": "お店から送ってもらった、またはお店が自分で載せたメニューを、台湾ドルの料金つきで文字にしました。料理名はお店の"
                    "日本語があればそのまま、なければ当サイトの訳です。どちらか、出所、確認日を各ページに書いています。",
           "item": lambda zh, city, n: f"（{zh}・{city}・{n}品）", "nav": "台湾",
           "order": "各ページで料金をタップすると注文リストに入り、注文画面に料理名が中国語で合計と一緒に出るので、そのまま店員に見せられます。",
           "foot": "Menu Checkはこれらのお店の公式サイトではなく、お店とは関係ありません。"},
    "ko": {"title": "대만 식당 메뉴 (한국어) | Menu Check",
           "h1": "대만 식당 메뉴 (한국어)",
           "intro": "가게가 보내 주거나 직접 올린 메뉴를 대만 달러 가격과 함께 글자로 옮겼습니다. 메뉴 이름은 가게의 한국어가 "
                    "있으면 그대로, 없으면 저희가 번역했습니다. 어느 쪽인지, 출처와 확인 날짜를 각 페이지에 적었습니다.",
           "item": lambda zh, city, n: f"({zh}, {city}, {n}개)", "nav": "대만",
           "order": "각 페이지에서 가격을 누르면 주문 목록에 들어가고, 주문 화면에 메뉴 이름이 중국어로 합계와 함께 나와서 그대로 직원에게 보여 줄 수 있습니다.",
           "foot": "Menu Check는 이 가게들의 공식 사이트가 아니며 가게와 관련이 없습니다."},
}


def shop_page(rec, more="", line="", lead="", top="", below="", cost=""):
    """The menu typed from what the restaurant sent, with the names it prints in other languages; no photo."""
    name, day = rec["name_zh"], rec["checked"]
    items = [it for s in rec["sections"] for it in s["items"]]
    langs = [zh for k, _, zh in OTHER_NAMES if any(it.get(k) for it in items)]
    svc = rec.get("service") or {}
    if is_official(rec):
        offer_note = f"店家官網的菜單價格（{day} 查證）"
        desc_src = f"照店家官網的菜單頁抄成文字，{day} 查證"
        title_src = f"官網菜單{'＋含服務費價' if has_service(rec) else ''}，{day} 查證"
        foot = f"本頁照店家官網的菜單頁抄成文字，{day} 查證；只放文字，不放店家照片。"
    elif is_posted(rec):
        offer_note = f"店家公布的菜單價格（{day} 查證）"
        desc_src, title_src = f"照店家自己在粉專公布的菜單抄成文字，{day} 查證", f"店家公布，{day} 查證"
        foot = f"本頁照店家自己在粉專公布的菜單抄成文字，{day} 查證；只放文字，不放店家照片。"
    else:
        offer_note = f"店家 {day} 提供的菜單價格"
        desc_src, title_src = f"店家 {day} 傳來的菜單，抄成文字", f"店家 {day} 提供"
        foot = f"本頁照店家傳來的菜單抄成文字，寫的是店家 {day} 提供的價格；只放文字，不放店家照片。"
    rows, offers = [], []
    for s in rec["sections"]:
        rows.append(f'<tr class="sec"><th colspan="2">{esc(s["name"])}</th></tr>')
        pct = svc.get("pct") if s.get("service") else None
        for it in s["items"]:
            other = "".join(f'<br><small lang="{lang}">{esc(it[k])}</small>' for k, lang, _ in OTHER_NAMES if it.get(k))
            note = f"<br><small>{esc(it['note'])}</small>" if it.get("note") else ""
            pick = "＊" if it.get("pick") else ""
            rows.append(f"<tr><td>{pick}{esc(it['name_zh'])}{note}{other}</td>"
                        f"<td>{ASK['zh'] if it.get('ask') else esc(cell(it.get('prices')))}{service_line(it.get('prices'), pct, 'zh', not is_official(rec))}</td></tr>")
            for size, price in (it.get("prices") or {}).items():
                offers.append({"@type": "MenuItem", "name": it["name_zh"] if size in ("單價", "起") else f"{it['name_zh']}（{size}）",
                               "offers": {"@type": "Offer", "price": price, "priceCurrency": "TWD",
                                          "description": offer_note + ("；價錢是起價" if size == "起" else "")
                                          + (f"；另加 {pct}% 服務費" if pct else "")}})
    ld = {"@context": "https://schema.org", "@type": "Menu", "name": f"{name} 菜單", "inLanguage": "zh-TW",
          "url": f"{SITE_URL}/{rec['slug']}/", "hasMenuItem": offers}
    also = f"，附店家自己寫的{'、'.join(langs)}文菜名" if langs else ""
    city = rec["city"]
    rng = price_range(it.get("prices") for it in items)
    span = f"，{rng[0]:,}–{rng[1]:,} 元" if rng else ""
    with_svc = f"，內用價另列含 {svc['pct']}% 服務費的金額" if has_service(rec) else ""
    desc = f"{city}{name}最新菜單價格（{len(items)} 品項{span}）{f'，{cost}' if cost else ''}：{desc_src}{with_svc}{also}。"
    where = f"{esc(rec['address'])}．" if rec.get("address") else ""
    # Hours and phone as the shop's own Facebook page (or, for official_site, its website) shows them, left out when
    # it shows none we trust.
    info = "．".join(f"{label}：{esc(rec[k])}" for label, k in (("營業時間", "hours"), ("電話", "phone")) if rec.get(k))
    info_src = "店家官網" if is_official(rec) else "店家臉書粉專"
    info = (f'<p class="meta">{info}（照{info_src}，{rec["info_checked"]} 看；臨時公休或異動以店家公告為準）</p>\n'
            if info else "")
    if rec.get("branches"):
        info += (branch_list(rec, "zh") + f'<p class="meta">（分店地址、電話、營業時間照店家官網，{rec["info_checked"]} 看；'
                 "臨時公休或異動以店家公告為準）</p>\n")
    other = " · ".join(f'<a href="../{l}/{rec["slug"]}/" hreflang="{l}" lang="{l}">{LANG[l]}</a>' for l in page_langs(rec))
    by = {whose(rec, l) for l in page_langs(rec)}
    other = f'<p class="meta">{WHOSE_ZH[by.pop() if len(by) == 1 else "both"]}：{other}</p>\n' if other else ""
    sized = any(len([k for k in (it.get("prices") or {}) if k != "加價"]) > 1 for it in items)
    summary = (f"這份菜單共 {len(items)} 個品項" + (f"，價錢從 {rng[0]:,} 元到 {rng[1]:,} 元" if rng else "")
               + ("，有些品項分不同份量" if sized else "") + "。"
               + (f"店家自己的菜單上有{'、'.join(langs)}文菜名，表格裡一併列出。" if langs else "")
               + (f"{'官網' if is_official(rec) else '店家菜單'}寫{svc['where_zh']}「{svc['quote_zh']}」，表格裡「含服務費約」是我們照 {svc['pct']}% 算到元的金額，"
                  "實收以店內為準。" if has_service(rec) else ""))
    source = (f'照<a href="{esc(rec["source_url"])}" rel="nofollow">店家官網的菜單頁</a>抄成文字，{day} 查證．'
              if is_official(rec) else "")
    return (head(f"{city}美食》{name}最新菜單價格 {day[:4]}（{title_src}）| Menu Check", desc, ld, alts=alts(rec))
            + f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../">台灣菜單</a></p>\n<h1>{esc(name)} 最新菜單價格</h1>\n' + lead
            + f'<p class="meta">{where}{source}{esc(rec["provided"])}．價格以店內為準</p>\n' + say_line(rec, "zh") + info + other + line
            + top + ('<h2 id="menu">整份菜單和價錢</h2>\n' if top else "") + f"<p>{esc(summary)}</p>\n"
            + '<div class="wrap"><table style="min-width:0">\n<thead><tr><th>品項'
            + (f"（店家寫的{'、'.join(langs)}文）" if langs else "") + "</th><th>價格（新台幣）</th></tr></thead>\n<tbody>"
            + "".join(rows) + "</tbody></table></div>\n" + below
            + f"<p><small>{foot}</small></p>\n"
            + (f"<p><small>{esc(AUTO[rec['auto']]['zh'])}</small></p>\n" if rec.get("auto") else "")
            + f"<p><small>Menu Check 不是{esc(name)}的官方網站，跟店家沒有合作關係。</small></p>\n"
            + more + foot_links() + f"</main>{GOAT}</body></html>\n")


def shop_page_lang(rec, lang, more=""):
    """The same menu in a visitor's language: the dish name (the shop's own or ours), the Chinese to point at, the price."""
    sections = lang_sections(rec, lang)
    items = [it for s in sections for it in s["items"]]
    t, slug = lang_text(lang, rec, len(items)), rec["slug"]
    svc, mixed = rec.get("service") or {}, whose(rec, lang) == "both"
    rows, offers = [], []
    for s in sections:
        rows.append(f'<tr class="sec"><th colspan="2">{esc(s.get(f"name_{lang}") or s["name"])}</th></tr>')
        pct = svc.get("pct") if s.get("service") else None
        for it in s["items"]:
            note = f"<br><small>{esc(it[f'note_{lang}'])}</small>" if it.get(f"note_{lang}") else ""
            dname, ours = dish(it, lang)
            star = STAR[lang] if ours and mixed else ""
            rows.append(f"<tr><td>{star}{esc(dname)}{note}<br><span lang=\"zh-Hant\" class=\"zh\">{esc(it['name_zh'])}</span>"
                        f"</td><td>{ASK[lang] if it.get('ask') else price_buttons(it.get('prices'), lang, it['name_zh'])}"
                        f"{service_line(it.get('prices'), pct, lang, not is_official(rec))}</td></tr>")
            for size, price in (it.get("prices") or {}).items():
                offers.append({"@type": "MenuItem", "name": dname, "alternateName": it["name_zh"],
                               "offers": {"@type": "Offer", "price": price, "priceCurrency": "TWD",
                                          "description": cell_lang({size: price}, lang)
                                          + ({"en": f" + {pct}% service charge", "ja": f"＋サービス料{pct}%",
                                              "ko": f" + 서비스 요금 {pct}%"}[lang] if pct else "")}})
    ld = {"@context": "https://schema.org", "@type": "Menu", "name": t["menu"], "inLanguage": lang,
          "url": f"{SITE_URL}/{lang}/{slug}/", "hasMenuItem": offers}
    others = " · ".join([f'<a href="../../{slug}/" hreflang="zh-Hant-TW" lang="zh-Hant-TW">中文</a>']
                        + [f'<a href="../../{l}/{slug}/" hreflang="{l}" lang="{l}">{LANG[l]}</a>'
                           for l in page_langs(rec) if l != lang])
    phone = f" · {t['phone']}: {esc(rec['phone'])}" if rec.get("phone") else ""
    rng = price_range(it.get("prices") for it in items)
    summary = ({"en": "This menu has {n} dishes, from NT${lo:,} to NT${hi:,}.",
                "ja": "このメニューは{n}品、料金は{lo:,}〜{hi:,}台湾ドルです。",
                "ko": "이 메뉴는 {n}개이며, 가격은 {lo:,}~{hi:,} 대만 달러입니다."}[lang].format(n=len(items), lo=rng[0], hi=rng[1])
               if rng else "")
    o = ORDER[lang]
    order = (f'<div id="card" hidden role="dialog" aria-modal="true" aria-labelledby="card-h">'
             f'<p class="meta" id="card-h">{esc(o["hint"])}</p>\n<p class="big" lang="zh-Hant">你好，我要點：</p>\n'
             f'<ul id="lines"></ul>\n<p class="big" id="tot" lang="zh-Hant"></p>\n'
             f'<p lang="zh-Hant"><small>照網頁上的價錢算，以店內為準</small></p>\n<p><small>{esc(o["note"])}</small></p>\n'
             + (f'<p><small>{esc(SVC_CARD[lang].format(pct=svc["pct"]))}</small></p>\n' if has_service(rec) else "")
             + f'<button type="button" id="close">{esc(o["close"])}</button></div>\n'
             f'<div id="bar" hidden><span id="sum" aria-live="polite"></span>'
             f'<button type="button" id="show">{esc(o["show"])}</button><button type="button" id="clr">{esc(o["clear"])}</button></div>\n'
             f'<script type="application/json" id="order-text">'
             + json.dumps(o, ensure_ascii=False).replace("</", "<\\/") + f"</script>\n<script>{ORDER_JS}</script>\n")
    return (head(t["title"], t["desc"], ld, lang, alts(rec), LANG_CSS)
            + f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../">{esc(LANG_INDEX[lang]["nav"])}</a> · {others}</p>\n'
            + f'<h1>{esc(t["h1"])}</h1>\n'
            + f'<p class="meta">{esc(t["where"])}{phone}</p>\n'
            + (branch_list(rec, lang) if rec.get("branches") else "")
            + f'<p class="meta">{esc(t["src"])}</p>\n' + say_line(rec, lang)
            + (f'<p class="meta"><a href="{esc(rec[f"source_url_{lang}"])}" rel="nofollow">{esc(OWN_PAGE[lang])}</a>'
               + (esc(SVC_QUOTE[lang].format(q=svc[f"quote_{lang}"])) if has_service(rec) else "") + "</p>\n"
               if is_official(rec) else "")
            + (f"<p>{esc(summary)}</p>\n" if summary else "")
            + f'<p class="meta">{esc(o["tap"])}</p>\n'
            + '<div class="wrap"><table style="min-width:0">\n<thead><tr>'
            + "".join(f"<th>{esc(h)}</th>" for h in t["th"]) + "</tr></thead>\n<tbody>" + "".join(rows)
            + "</tbody></table></div>\n"
            + f"<p><small>{esc(t['foot'])}</small></p>\n"
            + (f"<p><small>{esc(AUTO[rec['auto']][lang])}</small></p>\n" if rec.get("auto") else "")
            + more + foot_links(lang) + f"</main>{order}{GOAT}</body></html>\n")


def lang_index(lang, recs):
    """The list of shops that have a page in this language."""
    t = LANG_INDEX[lang]
    items = "".join(f'<li><a href="{esc(r["slug"])}/">{esc(r[f"name_{lang}"])}</a> <small>'
                    + esc(t["item"](r["name_zh"], CITY[r["city"]][lang], sum(len(s["items"]) for s in lang_sections(r, lang))))
                    + "</small></li>" for r in recs)
    return (head(t["title"], t["intro"], lang=lang)
            + f'<p class="meta"><a href="{HOME}">Menu Check</a> › '
            + '<a href="../" hreflang="zh-Hant-TW" lang="zh-Hant-TW">台灣菜單（中文）</a></p>\n'
            + f'<h1>{esc(t["h1"])}</h1>\n<p class="meta">{esc(t["intro"])}</p>\n<p>{esc(t["order"])}</p>\n<ul>{items}</ul>\n'
            + f"<p><small>{esc(t['foot'])}</small></p>\n" + foot_links(lang) + f"</main>{GOAT}</body></html>\n")


def chain_page(rec, more="", line="", lead="", top="", below="", cost=""):
    if is_shop(rec):
        return shop_page(rec, more, line, lead, top, below, cost)
    lists, name, day = rec["price_lists"], rec["name_zh"], rec["checked"]
    items = [it for s in rec["sections"] for it in s["items"]]
    has_nut = any(it.get("nutrition") for it in items)
    has_note = any(it.get("note") for it in items)
    cols = 1 + len(lists) + has_nut + has_note
    rows, offers = [], []
    for s in rec["sections"]:
        src = f' <small><a href="{esc(s["source"])}" rel="nofollow">官網這一頁</a></small>' if s.get("source") else ""
        rows.append(f'<tr class="sec"><th colspan="{cols}">{esc(s["name"])}{src}</th></tr>')
        for it in s["items"]:
            en = f'<br><small>{esc(it["name_en"])}</small>' if it.get("name_en") else ""
            row = ("<tr><td>" + esc(it["name_zh"]) + en + "</td>"
                   + "".join(f"<td>{esc(cell(it['prices_by_list'].get(l)))}</td>" for l in lists))
            if has_nut:
                nut = nutrition(it.get("nutrition", []))
                row += "<td>" + esc((f"{nut[2]} kcal / 糖 {nut[1]} g" + ("" if nut[0] == "大杯" else "（中杯）")) if nut else "—") + "</td>"
            if has_note:
                row += f"<td>{esc(it.get('note') or '')}</td>"
            rows.append(row + "</tr>")
            for size, price in (it["prices_by_list"].get(lists[0]) or {}).items():
                offers.append({"@type": "MenuItem", "name": it["name_zh"] if size == "單價" else f"{it['name_zh']}（{size}）",
                               "offers": {"@type": "Offer", "price": price, "priceCurrency": "TWD",
                                          "description": f"{lists[0]}價格" if len(lists) > 1 else "官網價格"}})
    ld = {"@context": "https://schema.org", "@type": "Menu", "name": f"{name} 菜單", "inLanguage": "zh-TW",
          "url": f"{SITE_URL}/{rec['slug']}/", "hasMenuItem": offers}
    areas = "".join(f"<li><b>{esc(l)}</b>：{esc(rec['areas'].get(l, ''))}</li>" for l in lists)
    notes = "".join(f"<li>{esc(n.lstrip('• '))}</li>" for n in rec.get("notes_official", []))
    changed = f"．價錢上次變動 {rec['changed']}" if rec.get("changed") and rec["changed"] != rec.get("first_seen") else ""
    rng = price_range(it["prices_by_list"].get(l) for it in items for l in lists)
    summary = f"官網列出 {len(items)} 個品項" + (f"，價錢從 {rng[0]:,} 元到 {rng[1]:,} 元" if rng else "") + "。"
    desc = (f"{name}全品項價格：{'、'.join(lists)}分開列" if len(lists) > 1 else f"{name}全品項價格（{len(items)} 品項）") \
        + ("，附官網標示的熱量與糖量" if has_nut else "") + (f"，{cost}" if cost else "") + f"。照官網菜單頁原文整理，{day} 查證。"
    return (head(f"{name}菜單價格 {day[:4]}（官網原文，{day} 查證）| Menu Check", desc, ld)
            + f'<p class="meta"><a href="{HOME}">Menu Check</a> › <a href="../">台灣菜單</a></p>\n<h1>{esc(name)} 菜單價格</h1>\n' + lead
            + f'<p class="meta">照<a href="{esc(rec["source_url"])}" rel="nofollow">官網菜單頁</a>原文整理．{day} 查證{changed}．價格以門市為準</p>\n'
            + top + ('<h2 id="menu">整份菜單和價錢</h2>\n' if top else "") + f"<p>{esc(summary)}</p>\n"
            + (f"<p>{esc(name)}有{len(lists)}種價目，看你在哪裡買：</p>\n<ul>{areas}</ul>\n" if len(lists) > 1 else "")
            + '<div class="wrap"><table>\n<thead><tr><th>品項</th>'
            + "".join(f"<th>{esc(l)}</th>" for l in lists)
            + ("<th>熱量／糖量（官網標示，大杯）</th>" if has_nut else "") + ("<th>官網標示</th>" if has_note else "")
            + "</tr></thead>\n<tbody>" + "".join(rows) + "</tbody></table></div>\n" + below
            + f"<h2>官網上的其他說明</h2><ul>{notes}</ul>\n<p><small>{esc(rec.get('notes_zh', ''))}</small></p>\n"
            + "<p><small>本頁每天自動對官網重查一次；只轉成文字，不放店家照片。發現價格跟門市不同，歡迎告訴我們。</small></p>\n"
            + f"<p><small>Menu Check 不是{esc(name)}的官方網站，跟品牌沒有合作關係。</small></p>\n"
            + more + foot_links() + f"</main>{GOAT}</body></html>\n")


def build(root):
    from tw import buffet, guide, newyear  # they use this module's head, foot and styles
    root = Path(root)
    docs = root / "docs"
    ny, bf = newyear.load(root), buffet.load(root)
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((root / "data").glob("*.json"))]
    guides, same = guide.load(root, recs)
    by_lang = {l: [r for r in recs if l in page_langs(r)] for l in LANG}
    zh_list, with_list = [(r["slug"], r["name_zh"]) for r in recs], [l for l in LANG if by_lang[l]]
    for rec in recs:
        out = docs / rec["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        g = guides.get(rec["slug"])
        out.write_text(chain_page(rec, all_menus(len(recs), with_list), newyear.shop_line(rec, ny), guide.lead(rec, g), guide.top(rec, g),
                                  guide.below(rec, guides, same, recs), guide.short(rec, g)), encoding="utf-8", newline="\n")
    for lang, lrecs in by_lang.items():
        l_list = [(r["slug"], r[f"name_{lang}"]) for r in lrecs]
        for rec in lrecs:
            out = docs / lang / rec["slug"] / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(shop_page_lang(rec, lang, more_links(lang, l_list, rec["slug"])), encoding="utf-8", newline="\n")
        if lrecs:
            (docs / lang / "index.html").write_text(lang_index(lang, lrecs), encoding="utf-8", newline="\n")
    lang_links = " · ".join(f'<a href="{l}/" hreflang="{l}" lang="{l}">{LANG[l]}</a>' for l in LANG if by_lang[l])
    lang_links = (f'<p class="meta">外文菜單：{lang_links}</p>\n'
                  "<p>有些店另外有英文、日文或韓文頁：菜名照店家自己寫的，店家沒寫的由我們翻，頁上會寫清楚。外國旅客在外文頁上按價錢點菜，"
                  "畫面會變成大字的中文點餐單和總價，可以直接拿給店員看。</p>\n") if lang_links else ""
    items = guide.home(recs, guides, lambda r: f'{sum(len(s["items"]) for s in r["sections"])} 品項，'
                       + (esc(shop_dated(r)) if is_shop(r) else f'官網，{esc(r["checked"])} 查證'))
    shops = any(is_shop(r) for r in recs)  # the wording only changes once a page from a restaurant's own menu exists
    own = "店家傳來或自己公布的菜單" if any(is_posted(r) for r in recs) else "店家自己傳來的菜單"
    crumb = f'<p class="meta"><a href="{HOME}">Menu Check</a> › 台灣</p>\n'
    top = (head("台灣餐廳與連鎖店菜單價格（官網原文、店家提供）| Menu Check",
                f"台灣 {len(recs)} 家餐廳與連鎖店的菜單價格，兩個人去吃要花多少先算好，服務費也加進去。連鎖店照官網原文每天自動重查，"
                f"其他店用{own}抄成文字，每頁寫出處和日期。")
           + crumb + "<h1>台灣餐廳與連鎖店菜單價格</h1>\n<p>每家店兩個人去吃要花多少，我們照店家自己的菜單配好、算好，服務費也加進去。"
           "點進去是整份菜單，還有點之前要知道的事、同一道菜別家賣多少。</p>\n<p class=\"meta\">連鎖店照官網原文整理、每天自動重查；"
           + f"其他店用{own}抄成文字。每一頁都寫出處和日期。</p>\n") if shops else (
        head("台灣連鎖店菜單價格（官網原文，每天查證）| Menu Check",
             "台灣連鎖飲料店與餐廳的官方菜單價格，照官網原文整理、分地區價目、每天自動重查。")
        + crumb + "<h1>台灣連鎖店菜單價格</h1>\n<p class=\"meta\">每一頁都照該品牌官網原文整理，寫出處和查證日期，每天自動重查。</p>\n")
    who = "店家" if shops else "品牌"
    (docs / "index.html").write_text(
        top + lang_links + newyear.home_line(ny) + buffet.home_line(bf) + f"{items}<p><small>Menu Check 不是這些{who}的官方網站，跟{who}沒有合作關係。</small></p>\n"
        + foot_links() + f"</main>{GOAT}</body></html>\n", encoding="utf-8", newline="\n")
    urls = [(f"{SITE_URL}/", max(r["checked"] for r in recs))] + [(f"{SITE_URL}/{r['slug']}/", r["checked"]) for r in recs]
    for lang, lrecs in by_lang.items():
        if lrecs:
            urls += [(f"{SITE_URL}/{lang}/", max(r["checked"] for r in lrecs))]
            urls += [(f"{SITE_URL}/{lang}/{r['slug']}/", r["checked"]) for r in lrecs]
    urls += newyear.build(docs, ny, {r["slug"] for r in recs})
    urls += buffet.build(docs, bf)
    (docs / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n",
        encoding="utf-8", newline="\n")
    (docs / "llms.txt").write_text(
        ("# Menu Check 台灣\n\n台灣餐廳與連鎖店的菜單價格（新台幣）：連鎖店照官網原文整理、每天自動重查；"
         f"其他店用{own}抄成文字。每頁寫出處與日期。\n\n" if shops else
         "# Menu Check 台灣\n\n台灣連鎖店的官方菜單價格（新台幣），照官網原文整理，每天自動重查；每頁寫出處網址與查證日期。\n\n")
        + "".join(f"- [{r['name_zh']}]({SITE_URL}/{r['slug']}/): "
                  + (f"店家官網的菜單（{r['checked']} 查證）：{r['source_url']}" if is_official(r) else
                     (f"店家公布的菜單（{r['checked']} 查證）" if is_posted(r) else f"店家提供的菜單（{r['checked']}）")
                     if is_shop(r) else r["source_url"]) + "\n" for r in recs)
        + "".join(f"- [{r[f'name_{l}']}]({SITE_URL}/{l}/{r['slug']}/): {r['name_zh']}，{WHOSE_LLMS[whose(r, l)].format(l=LANG[l])}（{r['checked']}）\n"
                  for l, lrecs in by_lang.items() for r in lrecs) + newyear.llms(ny) + buffet.llms(bf),
        encoding="utf-8", newline="\n")
    return [u for u, _ in urls]
