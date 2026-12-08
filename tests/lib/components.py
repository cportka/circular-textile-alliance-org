"""Guards for specific UI regressions that shipped once and must not return.

Each block names the bug it prevents. These are structural assertions rather
than rendered proof: they pin the rule, the selector or the geometry whose
absence caused the bug, so the edit that would silently reintroduce it fails
here. Confirming how the result actually looks is a matter of opening the page.
"""

import os
import re
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from sitecheck import ROOT, Document, check, read, report  # noqa: E402

css = read("assets/css/site.css")
doc = Document("index.html")

# --- Header CTA hover -------------------------------------------------------
# Bug: `.site-header.is-scrolled .btn--outline-ink { color: var(--ink) }` is more
# specific than `.btn--outline-ink:hover`, so hovering filled the button with
# --ink while the label stayed --ink — invisible text. Every header state that
# sets a resting colour needs its own hover rule at matching specificity, and
# there are three of them now: over a dark hero, scrolled, and solid (a page
# with no dark hero to sit over).
_code = re.sub(r"/\*.*?\*/", "", css, flags=re.S)

def rule_body(selector):
    """The declarations of the rule whose selector list contains `selector`."""
    for m in re.finditer(r"([^{}]+)\{([^}]*)\}", _code):
        if selector in [x.strip() for x in m.group(1).split(",")]:
            return m.group(2)
    return None

for selector, fill, label in (
    (".site-header .btn--outline-ink:hover", "var(--cream)", "var(--ink)"),
    (".site-header.is-scrolled .btn--outline-ink:hover", "var(--ink)", "var(--cream)"),
    (".site-header--solid .btn--outline-ink:hover", "var(--ink)", "var(--cream)"),
):
    body = rule_body(selector)
    if check(body is not None,
             "missing state-specific hover rule %r — the header's resting-colour "
             "rules outrank the generic .btn--outline-ink:hover, so the label goes "
             "invisible" % selector):
        check("background: %s" % fill in body and "color: %s" % label in body,
              "%s must pair a %s fill with a %s label; got: %s"
              % (selector, fill, label, " ".join(body.split())))

# The solid state exists so a page that does not open on a dark hero still shows
# its wordmark: publications.html painted cream on cream until it did.
for selector in (".site-header--solid",
                 ".site-header--solid .brand__name",
                 ".site-header--solid .nav__link",
                 ".site-header--solid .nav-toggle__bar"):
    check(rule_body(selector) is not None,
          "%r has no rule — a page using .site-header--solid would fall back to "
          "the over-hero treatment and lose that text against a light ground"
          % selector)
for page in ("publications.html", "news.html"):
    check('class="site-header site-header--solid"' in read(page),
          "%s opens on a cream section, so its header must carry "
          ".site-header--solid or the wordmark is cream on cream" % page)

# --- Mobile disclosure ------------------------------------------------------
# It is a panel hung off the right of the bar, not a full-bleed sheet, so it
# needs to be positioned, bounded, right-aligned — and dismissable by a click
# beside it, which a full-width sheet never needed.
nav_mobile = rule_body(".nav-mobile")
if check(nav_mobile is not None, ".nav-mobile rule not found"):
    for prop in ("position: absolute", "text-align: right", "width: min("):
        check(prop in nav_mobile,
              ".nav-mobile is missing %r — it would go back to a full-width sheet"
              % prop)
    # The panel reaches up around the toggle rather than hanging below it, so
    # its top padding has to clear the icon or the first link lands under it.
    check("top: 100%" not in nav_mobile,
          ".nav-mobile hangs below the bar again — it should start at the top so "
          "the toggle sits inside it")
    check(re.search(r"padding:\s*[3-9]", nav_mobile),
          ".nav-mobile needs enough top padding to clear the toggle overlapping it")
    check("transition:" in nav_mobile,
          ".nav-mobile lost its open/close transition")
check("@starting-style" in css,
      "no @starting-style, so the menu appears without animating in")
check("allow-discrete" in css,
      "without transition-behavior: allow-discrete the menu vanishes on close "
      "instead of animating out")
check(rule_body(".nav-toggle") and "z-index" in rule_body(".nav-toggle"),
      ".nav-toggle must be lifted above .nav-mobile or the panel paints over it")
check(rule_body('.nav-toggle[aria-expanded="true"] .nav-toggle__bar') is not None,
      "the open toggle needs its own bar colour — the panel is cream, and over "
      "the hero the header's bars are cream too, so the X would be invisible")
js = read("assets/js/site.js")
check("#nav-mobile, #nav-toggle" in js,
      "site.js no longer dismisses the menu on an outside click, which a small "
      "dropdown needs and a full-width sheet did not")

# --- The menu's CTA button --------------------------------------------------
# `.nav-mobile a` matched "Become a Member" as well as the links, and at (0,1,1)
# it outranked `.btn--outline-ink` at (0,1,0): the button took the divider's
# 1px --border-soft bottom edge in place of its own. Separately,
# `.site-header .btn--outline-ink` at (0,2,0) painted it --cream for the
# over-hero header — cream on a cream panel, so the whole button vanished.
check(rule_body(".nav-mobile a") is None,
      "`.nav-mobile a` is back — it also matches the CTA button and outranks "
      ".btn--outline-ink, replacing its bottom border with the link divider. "
      "Scope it to `.nav-mobile nav a`")
check(rule_body(".nav-mobile nav a") is not None,
      "the menu's link styling must be scoped to `.nav-mobile nav a`")
cta = rule_body(".site-header .nav-mobile .btn--outline-ink")
check(cta is not None and "color: var(--ink)" in cta,
      "the menu's CTA button needs an --ink label at a specificity above "
      "`.site-header .btn--outline-ink`, or it is cream on a cream panel "
      "whenever the header is in its over-hero state")
check(rule_body(".site-header .nav-mobile .btn--outline-ink:hover") is not None,
      "and its own hover pair, for the same reason")

# --- Policy dialogs ---------------------------------------------------------
# Each footer policy opens a real <dialog>; showModal() supplies the centring,
# backdrop, focus containment and Escape, so only the wiring is ours to check.
for page in ("index.html", "publications.html", "news.html"):
    d = Document(page)
    ids = d.ids()
    dialogs = d.find("dialog")
    openers = [el for el in d.elements if "policy-open" in el.classes()]
    check(len(dialogs) == 3, "[%s] expected 3 policy dialogs, found %d" % (page, len(dialogs)))
    check(len(openers) == 3, "[%s] expected 3 policy buttons, found %d" % (page, len(openers)))
    for el in openers:
        target = el.get("data-policy")
        check(target and target in ids,
              "[%s] a policy button points at %r, which is not on the page" % (page, target))
        check(el.get("type") == "button",
              "[%s] a policy button has no type=button and would submit a form" % page)
    for dlg in dialogs:
        check((dlg.get("aria-labelledby") or "") in ids,
              "[%s] a dialog's aria-labelledby does not resolve" % page)

js = read("assets/js/site.js")
check("showModal" in js, "site.js no longer opens the policy dialogs")
check("event.target === dialog" in js,
      "clicking the backdrop no longer closes a policy dialog")
for token in ("@starting-style", "allow-discrete"):
    check(token in css, "policy dialogs need %s to animate in and out" % token)

# --- Scroll containers keep their closing space ------------------------------
# A scroll container's bottom padding is not part of its scrollable overflow in
# every engine. The disclosure panel lost the bottom border of "Become a Member"
# to exactly that, so both scrollers put the space on their last child instead.
nav_rule = rule_body(".nav-mobile") or ""
check(re.search(r"padding:[^;]*\s0;", nav_rule),
      ".nav-mobile has bottom padding again — it scrolls, so that space can be "
      "dropped and clip the last item's border")
check(rule_body(".nav-mobile > :last-child") is not None,
      ".nav-mobile needs the closing space as a margin on its last child")
policy_rule = rule_body(".policy") or ""
check("overflow-y: auto" in policy_rule,
      ".policy must scroll — a long policy would otherwise overflow the viewport")
check(rule_body(".policy__inner") and "2rem 2rem 0" in rule_body(".policy__inner"),
      ".policy__inner must leave its bottom space to .policy__close's margin, "
      "for the same reason .nav-mobile does")

# --- Footer -----------------------------------------------------------------
for page in ("index.html", "publications.html", "news.html"):
    d = Document(page)
    cols = [el for el in d.elements if "footer-col" in el.classes()]
    check(len(cols) == 2, "[%s] expected 2 footer columns, found %d" % (page, len(cols)))

# --- Images are the shape they say they are ----------------------------------
# width/height reserve the image's box before it loads. When a file is replaced
# at a different aspect ratio — textile-recovery-infrastructure.webp went from
# 1420x1068 to 3000x2400 — stale attributes reserve the wrong shape and the page
# jumps as it loads. Read each file's real size and hold the markup to it.
import struct  # noqa: E402

def intrinsic(path):
    data = open(os.path.join(ROOT, path), "rb").read()
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        kind = data[12:16]
        if kind == b"VP8 ":
            w, h = struct.unpack("<HH", data[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if kind == b"VP8L":
            v = struct.unpack("<I", data[21:25])[0]
            return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
        if kind == b"VP8X":
            return (1 + int.from_bytes(data[24:27], "little"),
                    1 + int.from_bytes(data[27:30], "little"))
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if path.endswith(".svg"):
        vb = re.search(rb'viewBox="\s*[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)', data)
        if vb:
            return float(vb.group(1)), float(vb.group(2))
    return None

for page in ("index.html", "publications.html", "news.html"):
    for img in Document(page).find("img"):
        src, w, h = img.get("src") or "", img.get("width"), img.get("height")
        if src.startswith("http") or not (w and h):
            continue
        real = intrinsic(src)
        if check(real is not None, "[%s] cannot read the size of %s" % (page, src)):
            declared, actual = int(w) / int(h), real[0] / real[1]
            check(abs(declared - actual) / actual < 0.02,
                  "[%s] %s declares %sx%s but the file is %gx%g — the reserved box is "
                  "the wrong shape until it loads" % (page, src, w, h, real[0], real[1]))
            # A raster has one true size, so hold it to that exactly — a stale
            # 3000x2400 on a 1600x1280 file passes the ratio test above but is
            # still a lie about the file. SVGs scale, so only their ratio counts.
            if not src.endswith(".svg"):
                check((int(w), int(h)) == (int(real[0]), int(real[1])),
                      "[%s] %s declares %sx%s but the file is %dx%d — update the "
                      "attributes to match" % (page, src, w, h, real[0], real[1]))

# --- Two newsletters on the home page ----------------------------------------
# One after Who We Are, one closing News. Each finds its own field and status
# from inside its form, so neither depends on a page-wide id.
forms = [el for el in doc.elements if "newsletter__form" in el.classes()]
check(len(forms) == 2, "expected 2 newsletter forms on the home page, found %d" % len(forms))
for form in forms:
    def inside(el, cls):
        stack = list(el.children)
        while stack:
            node = stack.pop()
            if cls in node.classes():
                return node
            stack.extend(node.children)
    field, label = inside(form, "newsletter__input"), None
    stack = list(form.children)
    while stack:
        node = stack.pop()
        if node.tag == "label":
            label = node
        stack.extend(node.children)
    check(field is not None and label is not None and label.get("for") == field.get("id"),
          "a newsletter form's label does not point at its own email field")
    check(inside(form, "newsletter__status") is not None,
          "a newsletter form has no status line of its own")
js = read("assets/js/site.js")
check("querySelectorAll('.newsletter__form')" in js,
      "site.js must wire every newsletter form, not one by id")
check("getElementById('newsletter-" not in js,
      "site.js looks a newsletter up by id again — the second form would be ignored")

# --- Mailchimp signup ----------------------------------------------------------
# Both forms post to the alliance's Mailchimp audience, carry its bot trap, and
# work without script (a native post in a new tab); site.js upgrades them to
# JSONP. The audience lives in three places that must agree: the form action,
# the trap's name, and index.html's CSP (held in html_structure).
MC_HOST = "https://circulartextilealliance.us16.list-manage.com"
MC_U, MC_ID, MC_FID = "ea29d1a908ff6356342abbd84", "81fed3ffc1", "00fcc2e1f0"
MC_ACTION = "%s/subscribe/post?u=%s&id=%s&f_id=%s" % (MC_HOST, MC_U, MC_ID, MC_FID)
for form in forms:
    fid = form.get("id")
    check(form.get("action") == MC_ACTION,
          "[%s] posts to %r, not the alliance's Mailchimp audience" % (fid, form.get("action")))
    check((form.get("method") or "").lower() == "post", "[%s] must use method=post" % fid)
    check(form.get("target") == "_blank" and "noopener" in (form.get("rel") or ""),
          "[%s] should open Mailchimp's page in a new tab with rel=noopener" % fid)
    # The script switches validation off once it is there to do it itself;
    # baked into the markup, it would leave no-script visitors with none.
    check(form.get("novalidate") is None,
          "[%s] has novalidate in the markup — no-script visitors lose validation" % fid)
    inputs, stack = [], list(form.children)
    while stack:
        node = stack.pop()
        if node.tag == "input":
            inputs.append(node)
        stack.extend(node.children)
    emails = [i for i in inputs if "newsletter__input" in i.classes()]
    check(len(emails) == 1 and emails[0].get("name") == "EMAIL",
          "[%s] the address field must be named EMAIL for Mailchimp" % fid)
    traps = [i for i in inputs if i.get("name") == "b_%s_%s" % (MC_U, MC_ID)]
    check(len(traps) == 1, "[%s] lost Mailchimp's bot-trap field" % fid)
    if traps:
        trap = traps[0]
        check(trap.get("tabindex") == "-1" and trap.get("value") == ""
              and trap.get("autocomplete") == "off",
              "[%s] the bot trap must be empty, untabbable and never autofilled" % fid)
        wrapper = trap.parent
        check(wrapper is not None and "newsletter__trap" in wrapper.classes()
              and wrapper.get("aria-hidden") == "true",
              "[%s] the bot trap must sit in an aria-hidden .newsletter__trap" % fid)
    check(len(inputs) == 2, "[%s] has %d inputs; Mailchimp only takes EMAIL and the trap"
          % (fid, len(inputs)))

trap_rule = rule_body(".newsletter__trap") or ""
check("position: absolute" in trap_rule and re.search(r"left:\s*-\d", trap_rule),
      ".newsletter__trap must move the bot trap off-canvas (not display:none, "
      "which bots check for)")

# The JSONP runs only in the sandboxed relay. site.js frames it with scripts
# allowed and nothing else — allow-same-origin would hand the reply this
# origin — and trusts a message only from that frame.
relay_js = read("assets/js/newsletter-frame.js")
js_code = re.sub(r"(?m)^\s*//.*$", "", re.sub(r"/\*.*?\*/", "", js, flags=re.S))
check("setAttribute('sandbox', 'allow-scripts')" in js_code and "allow-same-origin" not in js_code,
      "site.js must frame the relay with sandbox=\"allow-scripts\" and nothing more")
check("frame.src = 'newsletter-frame.html'" in js, "site.js no longer uses the relay frame")
check("event.source !== frame.contentWindow" in js,
      "site.js must ignore messages that do not come from its own relay frame")
check("document.createElement('script')" not in js,
      "site.js injects a script itself — the JSONP belongs in the sandboxed relay")
check("url.pathname = '/subscribe/post-json'" in relay_js
      and "url.pathname !== '/subscribe/post'" in relay_js,
      "the relay must accept only the hosted signup and turn it into post-json")
check("url.searchParams.set('c', name)" in relay_js, "the relay no longer names a JSONP callback")
check("event.source !== window.parent" in relay_js,
      "the relay must take requests only from the page that framed it")
check("Subscriptions aren’t live yet" not in js, "the not-live-yet guard is back in site.js")
# Nothing Mailchimp says is ever parsed as HTML, by either script.
for name, source in (("site.js", js), ("newsletter-frame.js", relay_js)):
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
                 "new Function", "createContextualFragment", "setHTMLUnsafe",
                 "parseHTMLUnsafe", "srcdoc", "DOMParser"):
        check(sink not in source, "%s uses %s — Mailchimp's reply must never be "
              "parsed as markup" % (name, sink))

# The footer and the three policy dialogs are copied into every page with a
# footer. Nothing builds them from one source, so hold the copies together:
# the dialogs byte for byte, the footer apart from the secondary pages'
# index.html prefix on its in-page links.
copies = {}
for page in ["index.html", "publications.html", "news.html"]:
    text = Document(page).source
    dialogs = text[text.find("<dialog"):text.rfind("</dialog>") + len("</dialog>")]
    footer = text[text.find("<footer"):text.find("</footer>")]
    copies[page] = (dialogs, footer.replace('href="index.html#', 'href="#'))
for page in ("publications.html", "news.html"):
    check(copies[page][0] == copies["index.html"][0],
          "[%s] its policy dialogs differ from index.html's — edit all three copies" % page)
    check(copies[page][1] == copies["index.html"][1],
          "[%s] its footer differs from index.html's (beyond the index.html# prefix)" % page)

# Every page's privacy text says where a newsletter address goes.
for page in ["index.html", "publications.html", "news.html"]:
    text = Document(page).source
    privacy = text[text.find('id="policy-privacy"'):text.find('id="policy-terms"')]
    check("Mailchimp" in privacy,
          "[%s] the privacy policy does not say that signups go to Mailchimp" % page)
    check("not connected to anything" not in privacy,
          "[%s] the privacy policy still says the newsletter is not connected" % page)

# Both newsletter fields carry the same US-spelled placeholder.
for form in forms:
    stack, field = list(form.children), None
    while stack:
        node = stack.pop()
        if "newsletter__input" in node.classes():
            field = node
        stack.extend(node.children)
    check(field is not None and field.get("placeholder") == "your@organization.org",
          "a newsletter field's placeholder should read your@organization.org, found %r"
          % (field and field.get("placeholder")))

# --- Contribute lives in Our Approach -----------------------------------------
contribute_copy = re.sub(r"\s+", " ", doc.source[doc.source.index('id="contribute"'):doc.source.index('Donate via Givebutter')])
check("This is a community led effort and every bit helps our drive to help lead the way in "
      "textile circularity become a reality. Join in!" in contribute_copy,
      "the Contribute block lost its invitation copy, or it no longer sits before the Donate button")
src = doc.source
approach = src[src.index('id="approach"'):src.index('id="programs"')]
check('id="contribute"' in approach,
      "the Contribute block belongs at the end of Our Approach")
check(src.count('id="contribute"') == 1, "the Contribute block exists more than once")
check("Donate via Givebutter" in approach and "Give via" not in src,
      "the Givebutter button should read 'Donate via Givebutter'")
# Get Involved ends with a Connect button styled like Donate, opening a
# membership email.
src_members = src[src.index('id="members"'):src.index('id="publications"')]
involved = src_members[src_members.index("Get Involved"):]
connect = [el for el in doc.elements if el.tag == "a" and el.all_text() == "Connect with Us"]
check(len(connect) == 1
      and connect[0].get("href") == "mailto:hello@circulartextile.org?subject=CTA%20Membership"
      and "btn--primary" in connect[0].classes(),
      "Connect with Us must be a btn--primary mailto: hello@circulartextile.org, subject CTA Membership")
check("Connect with Us" in involved and involved.index("Connect with Us") > involved.rindex("circular textile economy"),
      "Connect with Us must sit at the bottom of Get Involved")

# The Donate button is a plain link to the hosted campaign page: no Givebutter
# widget script (third-party code with full page rights) on the site.
donate = [el for el in doc.elements if el.tag == "a" and "Donate via Givebutter" in el.all_text()]
check(len(donate) == 1 and donate[0].get("href") == "https://givebutter.com/CTA-campaign"
      and "btn--primary" in donate[0].classes() and "ph" not in donate[0].classes(),
      "Donate via Givebutter must be a live btn--primary link to givebutter.com/CTA-campaign")
check(donate and donate[0].get("target") == "_blank" and "noopener" in (donate[0].get("rel") or ""),
      "the Donate link opens a new tab and must carry rel=noopener")
check("givebutter.com" not in "".join(el.get("src") or "" for el in doc.find("script")),
      "a Givebutter script is back on the page — the Donate link needs none")
check("Explore our programs" not in src,
      "'Explore our programs' was replaced by the Contribute block")

# --- Socials -------------------------------------------------------------------
for page in ("index.html", "publications.html", "news.html"):
    d = Document(page)
    social = next((el for el in d.elements if "social" in el.classes()), None)
    names = [c.text.strip() for c in social.children] if social else []
    check(names == ["LinkedIn", "Instagram"],
          "[%s] socials should be LinkedIn and Instagram, found %s" % (page, names))
    links = [(c.tag, c.get("href"), c.get("target"), c.get("rel")) for c in social.children] if social else []
    check(links == [("a", "https://www.linkedin.com/company/110528108/", "_blank", "noopener"),
                    ("a", "https://www.instagram.com/circular_textile_alliance/", "_blank", "noopener")],
          "[%s] socials should link to the LinkedIn and Instagram accounts in a new tab "
          "with noopener, found %s" % (page, links))

# --- Spelling ---------------------------------------------------------------
# The Figma used the British "Programmes"; the alliance uses "Programs".
for page in ("index.html", "publications.html", "news.html", "404.html"):
    check("rogramme" not in read(page),
          "%s still says 'Programme' somewhere" % page)

# --- Markup and stylesheet agree -------------------------------------------
# 0.4.0 deleted .hero__lede along with the hero paragraph it styled, but
# 404.html still carried the class on its lede — which silently lost its type
# size, line height and colour. Nothing caught it, because every check looked
# the other way: CSS that nothing uses. This looks for markup that nothing
# styles.
STRUCTURAL = {
    # Applied by assets/js/site.js, so it never appears in the markup.
    "is-scrolled",
}
code = re.sub(r"/\*.*?\*/", "", css, flags=re.S)   # a name in a comment is not a rule
used = set()
for page in ("index.html", "404.html", "publications.html"):
    for attr in re.findall(r'class="([^"]+)"', read(page)):
        used.update(attr.split())
for name in sorted(used - STRUCTURAL):
    check(re.search(r"\.%s\b" % re.escape(name), code) is not None,
          "class %r is used in the markup but has no rule in site.css — either it "
          "lost its styling to a deletion, or it should come out of the markup" % name)

# --- Board ------------------------------------------------------------------
# The supplied reference shows names flowing down one column and into the next,
# so a group of seven reads 3/2/2. A grid would place them across and leave a
# ragged final row, so the column rule is the requirement, not a preference.
groups = [el for el in doc.elements if "board__group" in el.classes()]
check(len(groups) == 4, "expected 4 board groups, found %d" % len(groups))
for mod in ("exec", "member", "affiliate", "advisory"):
    check(any("board__group--%s" % mod in g.classes() for g in groups),
          "board group modifier --%s is missing" % mod)
    check(re.search(r"\.board__group--%s\s*\{[^}]*color:" % mod, css),
          ".board__group--%s has no colour, so its dot and label inherit" % mod)
check(len(re.findall(r"\.board__people\s*\{[^}]*\}|\.board__people\s*\{", css)) >= 1,
      ".board__people rule is missing")
check(len(re.findall(r"\.board__people\s*\{[^}]*columns:\s*\d", css)) >= 2,
      "the board list must declare `columns` at more than one breakpoint — that "
      "flow is what spaces the names horizontally")
check(re.search(r"\.board__people li\s*\{[^}]*break-inside:\s*avoid", css),
      "board names must not break across a column boundary")

# --- Programs -------------------------------------------------------------
# The section is long-form prose now, not a card grid, and two of the seven
# areas carry figures that were asked for by name and position.
progs = [el for el in doc.elements if el.classes() == ["prog"]]
check(len(progs) == 7, "expected 7 program articles, found %d" % len(progs))

src = doc.source
trans = src.index("Transparency &amp; Traceability")
recovery = src.index("Textile Recovery Infrastructure</h3>")
check(trans < recovery, "Textile Recovery Infrastructure should follow Transparency")

pair = src[trans:recovery]
for photo in ("1711_MEX_VKN_GARMENT_076.webp", "1711_MEX_HONGHO_GARMENT_25.webp"):
    check(photo in pair, "%s belongs at the end of Transparency & Traceability" % photo)
check(pair.index("1711_MEX_VKN_GARMENT_076.webp") < pair.index("1711_MEX_HONGHO_GARMENT_25.webp"),
      "the Transparency figures are in the wrong order — VKN_076 comes first")
check(re.search(r'class="prog__figures"', pair),
      "the two Transparency photographs must sit in a .prog__figures pair, which is "
      "what puts them side by side")
check("textile-recovery-infrastructure.webp" in src[recovery:],
      "the recovery diagram belongs at the end of Textile Recovery Infrastructure")
check(re.search(r"\.prog__diagram\s*\{[^}]*margin:\s*[^;]*auto", css),
      ".prog__diagram must keep its auto inline margins — the diagram is meant to "
      "be centred")

# --- Principles grid --------------------------------------------------------
# The hairline grid draws its rules as 1px gaps over a --border bed, so an empty
# cell is not blank — it is a solid block of border colour. With an odd number of
# cards every even column count leaves one, hence the last-child span.
cards = [el for el in doc.elements if el.classes() == ["principle"]]
check(len(cards) == 5, "expected 5 principle cards, found %d" % len(cards))
if len(cards) % 2:
    check(re.search(r"\.principles \.principle:last-child\s*\{[^}]*grid-column:\s*span 2", css),
          "an odd number of principle cards needs .principles .principle:last-child to "
          "span the rest of its row, or the hairline grid shows a block of --border "
          "where the missing card would be")
check(len(re.findall(r"\.principles \.principle:last-child", css)) >= 2,
      "the last-child span must be declared at every multi-column breakpoint, "
      "not just one")

# --- Hero statement ground --------------------------------------------------
# The statement copy is sage and cream at 0.75 on ink. Those ratios hold against
# flat --ink; over the brightest part of the hero photograph (cream at 0.22) the
# subhead falls to 2.96:1. So the copy must stay out of the photograph's band.
src = doc.source
stage = src.index('<div class="hero__stage">')
statement = src.index('<div class="hero__statement">')
check(stage < statement,
      "the hero statement must come after the photograph's stage, not inside it")
check("hero__media" in src[stage:statement],
      ".hero__media is no longer inside .hero__stage")
check("hero__media" not in src[statement:],
      "the hero statement now has the photograph behind it — its copy is measured "
      "against flat --ink and would fail AA over a bright patch of the image")
check(re.search(r"\.hero__statement\s*\{[^}]*background:\s*var\(--ink\)", css),
      ".hero__statement lost its solid --ink background, which is what makes the "
      "measured contrast pairs the ones that actually render")

# --- Newsletter -------------------------------------------------------------
# Bug: input and button were siblings in one wrapping flex container alongside
# the status message, so submitting reflowed the button to another line.
field = doc.first("div", class_="newsletter__field")
check(field is not None,
      "the newsletter input and submit button must sit in their own "
      ".newsletter__field row, isolated from the status message")
if field:
    check(any("newsletter__input" in c.classes() for c in field.children),
          ".newsletter__field does not contain the input")
    check(any("newsletter__submit" in c.classes() for c in field.children),
          ".newsletter__field does not contain the submit button")

status = doc.first("p", id="newsletter-status")
check(status is not None, "newsletter status node missing")
if status:
    check(status.get("role") == "status", "newsletter status lost role=status")
    # role="status" is already an implicitly polite live region.
    check(status.get("aria-live") is None,
          "aria-live on a role=status node is redundant and can double-announce")
    check("newsletter__status" in status.classes(), "status node lost its class")

check(re.search(r"\.newsletter__status\s*\{[^}]*min-height:", css),
      ".newsletter__status has no min-height — the panel grows on submit and, "
      "because the row is centre-aligned, the heading beside it jumps")

# A percentage max-width inside an `auto` grid track is cyclic, so the track
# resolved to the form's full 26rem and overflowed the viewport on a phone.
check(re.search(r"\.newsletter\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)", css),
      ".newsletter must declare an explicit minmax(0, 1fr) column; an auto track "
      "cannot shrink below the form's fixed width and overflows small screens")
check(re.search(r"\.newsletter__form\s*\{[^}]*max-width:\s*26rem", css),
      ".newsletter__form should cap at 26rem via max-width, not a fixed width")

# --- Logo -------------------------------------------------------------------
logo = read("assets/img/logo.svg")

# Bug: the interlock was an overdrawn arc clipped by a rectangle, whose edge cut
# through the overlap and left a visible notch. One real dash gap has no seam.
check("clip-path" not in logo,
      "logo.svg is back to clipping an overdrawn arc — the clip edge cuts the "
      "overlap and shows as a notch; use a dash gap in the sage ring instead")
check("stroke-dasharray" in logo and "stroke-dashoffset" in logo,
      "logo.svg no longer uses the dash gap that forms the interlock")
check(len(re.findall(r"<circle", logo)) == 2,
      "logo.svg should draw exactly two circles — peach whole, sage with a gap")

for grad in ("cta-peach", "cta-sage"):
    check(grad in logo, "logo.svg is missing the %s gradient" % grad)
check(logo.count('gradientUnits="userSpaceOnUse"') == 2,
      "logo gradients must use userSpaceOnUse so they map identically "
      "regardless of each element's bounding box")

# favicon.svg reuses logo.svg's geometry under a transform; if someone retunes
# one set of numbers the two marks would silently diverge.
favicon = read("assets/img/favicon.svg")
for value in ('r="27.45"', 'stroke-width="11.09"',
              'stroke-dasharray="159.93 12.57"', 'stroke-dashoffset="55.36"'):
    check(value in logo, "logo.svg lost its geometry value %s" % value)
    check(value in favicon,
          "favicon.svg geometry drifted from logo.svg — expected %s" % value)

report("components")
