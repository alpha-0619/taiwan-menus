"""雙連圓仔湯: the shop's menu is 3 order-sheet images on its own site (typed out by a person on 2026-12-02), so the bot
cannot read prices; it only watches for a new menu. WATCH is the menu page (its text and the list of images it shows)
and the 3 images; if every one is byte-for-byte what was there when the sheets were typed out, the check date moves;
if any changed, the old data stays and a person has to read the new images."""
import hashlib
import re

from tw.text import page_text

SLUG = "shuang-lian-sweet-rice-ball"
BASE = "https://www.sweetriceball.tw/"
WATCH = [BASE + "menu.html"] + [BASE + "assets/images/" + n for n in
                                ("s-101556496-558x1196.jpg", "s-101556497-560x1193.jpg", "s-101556498-560x1200.jpg")]


def digest(url, raw):
    """The menu page: its text plus the images it shows (a new sheet usually comes with a new file name);
    an image: its bytes."""
    if url.endswith(".html"):
        imgs = sorted(set(re.findall(r"<img[^>]+src=\"([^\"]+)\"", raw.decode("utf-8", "replace"))))
        return hashlib.sha256((page_text(raw) + "\n" + "\n".join(imgs)).encode("utf-8")).hexdigest()
    return hashlib.sha256(raw).hexdigest()
