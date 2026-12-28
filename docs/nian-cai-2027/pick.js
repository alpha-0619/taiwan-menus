(function () {
  var f = document.getElementById("pick"), out = document.getElementById("pick-out"), say = document.getElementById("pick-say");
  var more = document.getElementById("pick-more"), base = f.getAttribute("data-base"), D = null, show = 15;
  function el(id) { return document.getElementById(id); }
  function n(x) { return String(x).replace(/\B(?=(\d{3})+$)/g, ","); }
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
