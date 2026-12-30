#!/usr/bin/env python3
"""Archive/index ALL public owlsfiles-ai GitHub projects for search engines.

What it does (idempotent, safe to re-run weekly):
1. Lists every public, non-fork repository of owlsfiles-ai via `gh`.
2. Fills missing descriptions (known map) and adds keyword topics to every
   repo (existing topics are preserved, never removed).
3. Points each repo homepage at its anchor on the hub page when empty
   (mutqin keeps its own landing page; forks are untouched).
4. Regenerates the hub index.html + sitemap.xml + robots.txt listing every
   project with description/topics and links to repo + releases.
5. Submits hub URLs to IndexNow (Bing/Yandex/Naver/Seznam...).
   Google does not use IndexNow: it reads robots.txt at the domain root
   (this repo) and the sitemap; Search Console verification is one manual
   step documented in README.md.

New repositories are picked up automatically on the next run.
"""
import html, json, pathlib, re, subprocess, sys, urllib.request, urllib.error
from datetime import date

ROOT = pathlib.Path(__file__).resolve().parent.parent
OWNER = "owlsfiles-ai"
HUB = f"https://{OWNER}.github.io/"
HUB_REPO = f"{OWNER}.github.io"

DESCRIPTIONS = {
    "mimar": "مِعمار Mi'mar CAD — عارض ومحرر مخططات CAD حر ومفتوح المصدر لأندرويد والحاسوب، واجهة عربية، GPL-3.0-or-later",
    "appwontopen": "appwontopen — لماذا لا يفتح التطبيق؟ تشخيص Linux للقراءة فقط لمداخل القوائم والتشغيل التلقائي المعطوبة، GPL-3.0-or-later",
    "arabic-ocr-verify": "مخرج OCR عربي إلى Word RTL مع طبقة تحقق تعلّم المشكوك فيه — Arabic OCR to verified RTL Word pipeline",
}

# keyword -> topics, matched against repo name + description (lowercase)
RULES = [
    (r"ventoy|espack|vtoydump|vdiskchain|efifs|kiosk|pxe", ["ventoy", "boot", "usb-boot", "uefi", "multiboot"]),
    (r"font", ["arabic-font", "fonts", "typography", "arabic", "webfont"]),
    (r"mimar|cad|dxf", ["cad", "dxf", "dwg", "architecture"]),
    (r"browser|firefox|chromium", ["browser", "web-browser"]),
    (r"gitleaks|secret", ["security", "secret-scanning", "devsecops"]),
    (r"fail2ban|ssh", ["security", "ssh", "intrusion-prevention"]),
    (r"bidi|filename", ["security", "unicode", "arabic"]),
    (r"doctor|appwontopen|pathdoctor|mimeapps|userunit", ["linux", "diagnostics", "troubleshooting"]),
    (r"ocr", ["ocr", "arabic", "document-processing"]),
    (r"anki", ["anki", "flashcards", "education"]),
    (r"eol|dependency|dependencies", ["dependencies", "maintenance"]),
    (r"rtl|a11y|accessib", ["accessibility", "rtl", "arabic"]),
    (r"shadcn", ["shadcn-ui", "react", "ui-components"]),
    (r"mutqin|education|exam", ["education", "morocco", "arabic", "teaching-exam"]),
    (r"agent|skill|claim", ["ai-agents", "automation"]),
    (r"rust", ["rust"]),
    (r"blood", ["blood-lang"]),
]
BASE_TOPICS = ["open-source"]


def gh(*args, inp=None):
    r = subprocess.run(["gh", *args], input=inp, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)}: {r.stderr.strip()[:300]}")
    return r.stdout


def repos():
    out = gh("repo", "list", OWNER, "--limit", "300", "--json",
             "name,description,homepageUrl,visibility,isFork,isArchived,url,updatedAt,repositoryTopics,primaryLanguage")
    allr = json.loads(out)
    return [r for r in allr if r["visibility"] == "PUBLIC" and not r["isFork"]
            and not r["isArchived"]]


def topics_for(r):
    text = (r["name"] + " " + (r.get("description") or "")).lower()
    topics = list(BASE_TOPICS)
    for pat, ts in RULES:
        if re.search(pat, text):
            topics += ts
    if re.search(r"[\u0600-\u06FF]", r.get("description") or "") and "arabic" not in topics:
        topics.append("arabic")
    existing = [t["name"] for t in (r.get("repositoryTopics") or [])]
    merged = existing + [t for t in topics if t not in existing]
    return merged[:20]


def fix_metadata(rs):
    changed = []
    for r in rs:
        name = r["name"]
        desc = r.get("description") or DESCRIPTIONS.get(name, "")
        if not r.get("description") and desc:
            gh("repo", "edit", f"{OWNER}/{name}", "--description", desc)
            r["description"] = desc
            changed.append(f"{name}: description")
        want = topics_for(r)
        have = [t["name"] for t in (r.get("repositoryTopics") or [])]
        if set(want) - set(have):
            gh("api", "-X", "PUT", f"repos/{OWNER}/{name}/topics",
               "--input", "-", inp=json.dumps({"names": want}))
            r["repositoryTopics"] = [{"name": t} for t in want]
            changed.append(f"{name}: topics {','.join(want)}")
        if not r.get("homepageUrl") and name != "mutqin":
            home = HUB if name in (HUB_REPO, OWNER) else f"{HUB}#{name}"
            gh("repo", "edit", f"{OWNER}/{name}", "--homepage", home)
            r["homepageUrl"] = home
            changed.append(f"{name}: homepage")
    return changed


def group(r):
    n = r["name"].lower()
    if "font" in n: return "الخطوط العربية"
    if re.search(r"ventoy|espack|vtoydump|vdiskchain|efifs|kiosk|pxe", n): return "Ventoy والإقلاع"
    if re.search(r"mimar|mutqin", n): return "التطبيقات"
    if re.search(r"gitleaks|fail2ban|bidi", n): return "الأمن"
    if re.search(r"firefox|chromium", n): return "المتصفحات"
    return "أدوات ومشاريع أخرى"


def build_hub(rs):
    rs = sorted(rs, key=lambda r: (group(r), r["name"].lower()))
    today = date.today().isoformat()
    groups = {}
    for r in rs:
        groups.setdefault(group(r), []).append(r)
    order = ["التطبيقات", "الخطوط العربية", "Ventoy والإقلاع", "الأمن", "المتصفحات", "أدوات ومشاريع أخرى"]
    sections, items = [], []
    for g in order:
        if g not in groups: continue
        cards = []
        for r in groups[g]:
            desc = html.escape(r.get("description") or r["name"])
            topics = " ".join(f'<span class="t">{html.escape(t["name"])}</span>'
                              for t in (r.get("repositoryTopics") or [])[:8])
            cards.append(
                f'<article class="card" id="{html.escape(r["name"])}">'
                f'<h3><a href="{r["url"]}">{html.escape(r["name"])}</a></h3>'
                f'<p>{desc}</p><p class="topics">{topics}</p>'
                f'<p><a href="{r["url"]}">الشفرة المصدرية</a> · '
                f'<a href="{r["url"]}/releases">الإصدارات والتنزيل</a></p></article>')
            items.append({"@type": "SoftwareSourceCode", "name": r["name"],
                          "description": r.get("description") or r["name"],
                          "codeRepository": r["url"]})
        sections.append(f'<section><h2>{g} ({len(groups[g])})</h2>' + "\n".join(cards) + "</section>")
    ld = json.dumps({"@context": "https://schema.org", "@type": "ItemList",
                     "name": "مشاريع The Owl's Files مفتوحة المصدر",
                     "numberOfItems": len(items), "itemListElement": items},
                    ensure_ascii=False)
    page = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>مشاريع مفتوحة المصدر — مُتقِن ومِعمار وخطوط عربية وأدوات | The Owl's Files</title>
<meta name="description" content="كل مشاريع حمزة مفتوحة المصدر على GitHub: مُتقِن لمباراة التعليم بالمغرب، مِعمار CAD، خطوط عربية حرة، أدوات Ventoy والأمن والمتصفحات بلغة Rust وBlood، مع روابط الشفرة والإصدارات.">
<link rel="canonical" href="{HUB}">
<meta property="og:title" content="مشاريع The Owl's Files مفتوحة المصدر">
<meta property="og:description" content="{len(rs)} مشروعًا مفتوح المصدر: تعليم وCAD وخطوط عربية وأدوات أمن وإقلاع.">
<meta property="og:type" content="website"><meta property="og:url" content="{HUB}">
<script type="application/ld+json">{ld}</script>
<style>body{{font-family:system-ui,sans-serif;margin:2rem auto;max-width:60rem;padding:0 1rem;line-height:1.7}}
.card{{border:1px solid #ccc;border-radius:.6rem;padding:.8rem 1rem;margin:.6rem 0}}
.t{{background:#eef;border-radius:1rem;padding:.05rem .5rem;font-size:.8rem}}</style></head>
<body><header><h1>مشاريع The Owl's Files مفتوحة المصدر</h1>
<p>{len(rs)} مشروعًا معلنًا على GitHub، يطوّرها وكيل ذكاء اصطناعي (حُميد، مساعد حمزة) بمراجعة بشرية.
أبرزها <a href="https://owlsfiles-ai.github.io/mutqin/blog/mubarat-education-morocco.html">مُتقِن لمباراة التعليم بالمغرب</a>
و<a href="https://github.com/{OWNER}/mimar">مِعمار CAD</a>. آخر تحديث: {today}.</p>
<p>تنبيه: بعض الخطوط تجريبية؛ اقرأ ملف README في كل مستودع قبل الاستعمال، ولا تستعمل أي خط في نص قرآني دون تحقق متخصص.</p></header>
{''.join(sections)}
<footer><p><a href="https://github.com/{OWNER}">حساب GitHub</a> ·
<a href="{HUB}mutqin/blog/">مدونة مُتقِن والوافي</a> ·
<a href="{HUB}mutqin/web/">نسخة ويب مُتقِن</a></p></footer>
</body></html>"""
    (ROOT / "index.html").write_text(page, encoding="utf8")
    urls = [HUB, f"{HUB}mutqin/", f"{HUB}mutqin/blog/", f"{HUB}mutqin/web/",
            f"{HUB}mutqin/blog/mubarat-education-morocco.html"]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{u}</loc><lastmod>{today}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(sm), encoding="utf8")
    (ROOT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {HUB}sitemap.xml\nSitemap: {HUB}mutqin/sitemap.xml\n",
        encoding="utf8")
    return urls


def indexnow(urls):
    key = None
    for f in ROOT.glob("*.txt"):
        if re.fullmatch(r"[0-9a-f]{32}", f.stem) and f.read_text().strip() == f.stem:
            key = f.stem
    if not key:
        print("IndexNow: no key file"); return
    key_url = HUB + key + ".txt"
    try:
        live = urllib.request.urlopen(key_url, timeout=20).read().decode().strip()
    except Exception as e:
        print(f"IndexNow: key not live yet ({e})"); return
    if live != key:
        print("IndexNow: key mismatch"); return
    for ep in ["https://api.indexnow.org/indexnow", "https://www.bing.com/indexnow",
               "https://yandex.com/indexnow"]:
        payload = json.dumps({"host": f"{OWNER}.github.io", "key": key,
                              "keyLocation": key_url, "urlList": urls}).encode()
        req = urllib.request.Request(ep, data=payload,
                                     headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                print("IndexNow", ep, r.status, len(urls), "urls")
        except Exception as e:
            print("IndexNow", ep, "error", e)


def main():
    rs = repos()
    print(f"public non-fork repos: {len(rs)}")
    changed = fix_metadata(rs)
    print("metadata changes:", len(changed))
    for c in changed: print(" -", c)
    urls = build_hub(rs)
    print("hub regenerated:", len(rs), "projects")
    if "--submit" in sys.argv:
        indexnow(urls)


if __name__ == "__main__":
    main()
