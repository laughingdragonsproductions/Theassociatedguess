#!/usr/bin/env py -3
"""Build The Associated Guess static site from the satire vault."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from urllib.parse import quote
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")

ROOT = Path(__file__).resolve().parents[1]
DESKTOP_AGENT = Path(r"G:\LocalAIagent\desktop-agent")
if str(DESKTOP_AGENT) not in sys.path:
    sys.path.insert(0, str(DESKTOP_AGENT))

from integrations.satire_vault_monitor import ID_RE, parse_frontmatter  # noqa: E402
from integrations.vault_article_usage import (  # noqa: E402
    is_backlog_eligible,
    owner_skip_story_reason,
    purge_vault_duplicates,
)

from article_images import pick_article_images  # noqa: E402

VAULT = Path(r"G:\openclaw\business\satire-news")
SITE = ROOT
ARTICLES_DIR = VAULT / "articles"
STORIES_USED = ARTICLES_DIR / "Stories-Used"
BACKLOG = ARTICLES_DIR / "Backlog"
MANIFEST_PATH = STORIES_USED / "manifest.json"
DATE_FOLDER_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SKIP_NAME_PARTS = ("example-article", "manifest.json", "satire-article")
PLACEHOLDER_SLUG_RE = re.compile(r"^article-\d+$", re.I)
MIN_INDEXABLE_WORDS = 300
MIN_INDEXABLE_READ_MINUTES = 2
SECTIONS = [
    "News",
    "Politics",
    "Business",
    "Science",
    "Culture",
    "Local",
    "Opinion",
    "Strange America",
]
SECTION_INTROS: dict[str, str] = {
    "News": "National and international coverage from The Associated Guess wire desk — deadlines met, facts optional, tone immaculate.",
    "Politics": "Legislative bodies, executive branches, and committees doing their best under circumstances they invented.",
    "Business": "Markets, mergers, and CEO apologies — reported with the gravity your portfolio deserves and your accountant fears.",
    "Science": "Peer-reviewed chaos from labs that publish first and ask questions during the press conference.",
    "Culture": "Arts, entertainment, and the public's ongoing negotiation with fame, streaming, and artisanal bread.",
    "Local": "City halls, school boards, and neighbors who have strong feelings about leaves, squirrels, and parking.",
    "Opinion": "Essays and columns from writers who believe the country deserves their unsolicited clarity.",
    "Strange America": "Dispatch from the bureau that handles everything the other desks forwarded with the subject line \"you deal with this.\"",
}
BYLINE_BIOS: dict[str, str] = {
    "Brandon Sparks": "Business correspondent covering festivals, launches, and corporate statements that sound like poetry written by a lawyer.",
    "Mara Kestrel": "Technology and culture reporter; previously covered three product cycles that never shipped.",
    "Claire Undertow": "Local affairs editor based in Portland; specializes in municipal pilots that should remain pilots.",
    "Jordan Pike": "National security and defense writer; has never been cleared to see the spreadsheet.",
    "Tomás Reyes": "City hall reporter; fluent in ordinance numbers and the sound of a gavel hitting hope.",
    "Mae Holloway": "Food and small-business beat; documents bakeries, ghosts, and the overlap between the two.",
    "Casey Holt": "Investigations desk; prefers documents that arrive in manila folders labeled \"probably fine.\"",
    "Staff": "The Associated Guess wire desk — rotating bylines on breaking absurdity.",
}
BRAND = "The Associated Guess"
TAGLINE = "SERIOUS NEWS. ABSURD WORLD."
DOMAIN = "theassociatedguess.com"
# Default social preview when no article hero is available (neutral wire-desk photo, not house ads).
DEFAULT_OG_IMAGE = (
    "https://images.unsplash.com/photo-1504711434969-e33886168f5c"
    "?auto=format&fit=crop&w=1200&h=630&q=80"
)
ADSENSE_PUBLISHER = "ca-pub-7048606415692002"
CONTACT_EMAIL = "laughingdragonsproductions@gmail.com"
LEGAL_NAME = "Laughing Dragons Productions"
PARENT_SITE = "https://laughing-dragons.com"
TIPS_EMAIL = f"tips@{DOMAIN}"

ABOUT_HTML = """
<p class="about-lede">The Associated Guess was founded on a conviction we have never apologized for: the country deserves hard-hitting journalism - clear-eyed, unsentimental, and unwilling to trade accuracy for access.</p>
<p>We studied the major outlets closely. We attended the briefings, read the earnings calls, and noted how often “breaking” meant “gently confirmed by a person who would not be quoted.” We concluded that if we wanted reporting that actually landed, we would have to pursue it the old-fashioned way: assign the story, verify the details, and publish before the world had a chance to contradict us by happening differently.</p>
<p>Our newsroom does not run on tips from unnamed officials, leaked slide decks, or the slow accident of events. We run on editors who ask hard questions, correspondents who file from places that sound plausible, and a standards desk that treats every dateline as a promise. When a source speaks on the record, they are on the record. When we describe a policy, a protest, or a squirrel-related municipal ordinance, we describe it with the gravity it deserves.</p>
<p>We are independent. We are obsessive about craft. We believe the reader should finish an article slightly more informed and significantly more concerned than when they started - whether the subject is the economy, the climate, or the behavioral standards now expected of smart refrigerators.</p>
<p>If something on our front page strikes you as unlikely, read it again. Read the quotes. Follow the logic. We trust you to draw your own conclusions. We have already drawn ours.</p>
<p class="about-signature"><em>SERIOUS NEWS. ABSURD WORLD.</em>  -  The Editors</p>
<section class="about-newsroom">
  <h2>Our newsroom</h2>
  <p>The Associated Guess maintains a distributed editorial staff — writers, editors, and a standards desk that treats every dateline as a promise and every quote as an opportunity. We file from invented bureaus in Millfield, Portland, Geneva, and wherever the story requires a municipal official with a clipboard.</p>
  <p>Meet the team on our <a href="newsroom.html">Newsroom</a> page. For syndication and reprint questions, see <a href="reprints.html">Reprints &amp; permissions</a>.</p>
</section>
<section class="about-real">
  <h2>Who publishes this</h2>
  <p><strong>The Associated Guess</strong> is a satirical news property operated by <strong>{legal}</strong>, an independent media and maker studio. This site is part of the Laughing Dragons portfolio alongside games, tools, podcasts, and shop projects hosted at <a href="{parent}" rel="noopener">{parent_host}</a>.</p>
  <p>Every headline here is fictional parody  -  written in deadpan news style, not reported as fact. We publish new stories daily. For tips, corrections, or rights questions, see our <a href="contact.html">Contact</a> page.</p>
  <h2>More from Laughing Dragons</h2>
  <ul>
    <li><a href="{parent}" rel="noopener">Laughing Dragons Productions</a>  -  studio hub (games, kids show, tools, shop)</li>
    <li><a href="https://chittinandchattin.com" rel="noopener">Chittin &amp; Chattin</a>  -  podcast</li>
    <li><a href="{parent}/contact/" rel="noopener">Studio contact form</a>  -  general inquiries across the portfolio</li>
  </ul>
  <p>Publisher email: <a href="mailto:{email}">{email}</a></p>
  <h2>Editorial standards</h2>
  <p>We maintain written standards for how stories are labeled, corrected, and kept clearly separate from factual reporting. Read our <a href="editorial-standards.html">Editorial Standards</a> and <a href="corrections.html">Corrections</a> pages before sharing or citing anything from this site.</p>
</section>
""".format(
    legal=LEGAL_NAME,
    parent=PARENT_SITE,
    parent_host=PARENT_SITE.replace("https://", ""),
    email=CONTACT_EMAIL,
)

CONTACT_HTML = """
<p>Reach the newsroom or the studio behind this site. <strong>The Associated Guess</strong> is published by <strong>{legal}</strong> (<a href="{parent}" rel="noopener">laughing-dragons.com</a>).</p>
<h2>Newsroom tips</h2>
<p>Story ideas, absurd local ordinances, and satire corrections: <a href="mailto:{tips}">{tips}</a> (routes to our studio inbox).</p>
<h2>General inquiries</h2>
<p><strong>{legal}</strong><br />
Email: <a href="mailto:{email}">{email}</a><br />
Studio hub: <a href="{parent}" rel="noopener">{parent_host}</a></p>
<h2>What we can help with</h2>
<ul>
  <li>Corrections or attribution on a satire piece</li>
  <li>Reprint and licensing questions</li>
  <li>Site, privacy, or advertising issues</li>
  <li>Other Laughing Dragons projects  -  games, podcast, shop, kids show</li>
</ul>
<p>For non-news studio mail, you may also use the <a href="{parent}/contact/" rel="noopener">Laughing Dragons contact form</a>.</p>
""".format(
    legal=LEGAL_NAME,
    parent=PARENT_SITE,
    parent_host=PARENT_SITE.replace("https://", ""),
    tips=TIPS_EMAIL,
    email=CONTACT_EMAIL,
)

PRIVACY_HTML = """
<p><strong>Last updated:</strong> September 18, 2026</p>
<p><strong>The Associated Guess</strong> is published by <strong>{legal}</strong> ("we," "us") at {domain}. This policy describes how we handle information when you visit the site. Our umbrella studio site is <a href="{parent}" rel="noopener">laughing-dragons.com</a>.</p>
<h2>Information we collect</h2>
<ul>
  <li><strong>Server and analytics logs</strong>  -  IP address, browser type, pages viewed, and referrers collected by our host (GitHub Pages / Cloudflare).</li>
  <li><strong>Contact email</strong>  -  if you email us, we receive your address and message contents.</li>
  <li><strong>Cookies</strong>  -  set by Google AdSense and our hosting/CDN partners (see Advertising).</li>
</ul>
<h2>Advertising</h2>
<p>We may show Google AdSense display ads in the site header and footer on editorial pages, and one display unit below the hero image on article pages. We do not place ad units inside article body text, sidebars, legal pages (privacy, terms), or empty search results.</p>
<p>Google AdSense may use cookies to serve ads based on your prior visits to this or other websites. Google's use of advertising cookies enables it and its partners to serve ads based on visits to our site and/or other sites on the Internet.</p>
<p>You may opt out of personalized advertising via <a href="https://adssettings.google.com" rel="noopener">Google Ads Settings</a> or <a href="https://www.aboutads.info" rel="noopener">www.aboutads.info</a>.</p>
<h2>Third-party services</h2>
<ul>
  <li><strong>Google AdSense</strong>  -  advertising (shared publisher account across Laughing Dragons portfolio sites)</li>
  <li><strong>Cloudflare / GitHub Pages</strong>  -  hosting and delivery</li>
  <li><strong>Google Fonts</strong>  -  typography (may log IP)</li>
  <li><strong>Unsplash</strong>  -  editorial stock imagery linked from article pages</li>
</ul>
<h2>Contact</h2>
<p>Questions: <a href="mailto:{email}">{email}</a> · Studio: <a href="{parent}/contact/" rel="noopener">{parent_host}/contact/</a></p>
""".format(
    legal=LEGAL_NAME,
    domain=DOMAIN,
    parent=PARENT_SITE,
    parent_host=PARENT_SITE.replace("https://", ""),
    email=CONTACT_EMAIL,
)

EDITORIAL_STANDARDS_HTML = """
<p><strong>Last updated:</strong> September 18, 2026</p>
<p><strong>The Associated Guess</strong> is an original parody news publication. We write fictional stories in a straight news format for entertainment. Our goal is craft and clarity, not confusion: readers should always be able to tell this is a humor publication operated by a real studio with real contact information.</p>
<h2>What we publish</h2>
<ul>
  <li><strong>Original fictional news stories</strong> written in deadpan wire-service style.</li>
  <li><strong>Occasional partner announcements</strong> clearly labeled in copy when a portfolio brand (games, maker files, events) has a real launch worth pointing readers to.</li>
  <li><strong>Archive and section pages</strong> that organize stories by topic for browsing and search.</li>
</ul>
<h2>What we do not publish</h2>
<ul>
  <li>Scraped or copied articles from other outlets.</li>
  <li>AI-generated filler pages with no editorial review.</li>
  <li>Misleading headlines intended to pass as verified breaking news on other platforms.</li>
  <li>Doorway pages, keyword stubs, or empty templates indexed for search.</li>
</ul>
<h2>Labeling and reader trust</h2>
<p>Every story page includes a visible note that the piece is fictional. The site header repeats that this is a parody publication. Partner or portfolio pieces that describe real products, events, or URLs are written as editorial announcements, not as anonymous wire copy.</p>
<p>If you arrived here from search or social media: <strong>nothing on this site should be treated as factual reporting unless it is explicitly labeled as a partner announcement with verifiable outbound links.</strong></p>
<h2>Editorial process</h2>
<p>Stories are edited for headline clarity, dateline structure, and at least one on-the-record quote in the body. We remove internal production notes, agent workflow text, and draft placeholders before publication. Thin placeholder drafts are not indexed for search.</p>
<h2>Corrections</h2>
<p>Errors in attribution, broken links, or unclear labeling should be reported to <a href="mailto:{tips}">{tips}</a>. See our <a href="corrections.html">Corrections</a> page for how we handle updates.</p>
<h2>Contact</h2>
<p>Publisher: <strong>{legal}</strong> · <a href="mailto:{email}">{email}</a> · <a href="contact.html">Contact page</a></p>
""".format(
    legal=LEGAL_NAME,
    tips=TIPS_EMAIL,
    email=CONTACT_EMAIL,
)

CORRECTIONS_HTML = """
<p><strong>Last updated:</strong> September 18, 2026</p>
<p><strong>The Associated Guess</strong> publishes fictional parody. When we get something wrong in labeling, attribution, or site copy, we fix it promptly.</p>
<h2>What to report</h2>
<ul>
  <li>A story that could be mistaken for real news off-site (missing disclaimer, misleading share card).</li>
  <li>Broken links, wrong bylines, or duplicate pages.</li>
  <li>Partner announcements with outdated dates or URLs.</li>
  <li>Privacy, advertising, or rights questions.</li>
</ul>
<h2>How to request a correction</h2>
<p>Email <a href="mailto:{tips}">{tips}</a> with the story URL, what is wrong, and what you believe is correct. We aim to acknowledge within a few business days.</p>
<h2>What we will do</h2>
<ul>
  <li>Fix typos, broken links, and labeling on the live page.</li>
  <li>Clarify disclaimers if a piece is being shared out of context.</li>
  <li>Remove or noindex draft-quality pages that should not have been published.</li>
</ul>
<p>We do not “correct” fictional plot points in satire pieces — the story is invented. We do correct anything that affects reader trust or site integrity.</p>
""".format(tips=TIPS_EMAIL)

NEWSROOM_HTML = """
<p>The Associated Guess is edited by a small, obsessive staff. Names below are editorial personas for our parody publication — contact the studio for real inquiries.</p>
<div class="newsroom-grid">
  <article class="newsroom-card">
    <h2>Eleanor Vance</h2>
    <p class="newsroom-role">Editor in Chief</p>
    <p>Former metro editor who believes every story deserves a dateline, two sources, and at least one municipal official who regrets picking up the phone. Oversees daily publication and the standards desk.</p>
  </article>
  <article class="newsroom-card">
    <h2>Marcus Hale</h2>
    <p class="newsroom-role">Managing Editor</p>
    <p>Runs the wire desk and nightly rebuild. Responsible for archive integrity, headline clarity, and removing production notes before anything reaches the homepage.</p>
  </article>
  <article class="newsroom-card">
    <h2>Claire Undertow</h2>
    <p class="newsroom-role">Local &amp; National Editor</p>
    <p>Assigns city hall, transportation, and \"this can't be real but here we are\" pieces. Based in Portland; travels by crosswalk button.</p>
  </article>
  <article class="newsroom-card">
    <h2>Dr. Nora Whitfield</h2>
    <p class="newsroom-role">Science &amp; Business Editor</p>
    <p>Reviews studies, earnings calls, and press releases that confuse correlation with confidence. Insists on at least one skeptical quote per piece.</p>
  </article>
  <article class="newsroom-card">
    <h2>Standards Desk</h2>
    <p class="newsroom-role">Corrections &amp; labeling</p>
    <p>Maintains <a href="editorial-standards.html">editorial standards</a>, processes <a href="corrections.html">correction requests</a>, and ensures partner announcements are labeled in copy. Reach: <a href="mailto:{tips}">{tips}</a>.</p>
  </article>
</div>
<p class="newsroom-note"><strong>Note:</strong> All newsroom personas and quoted officials in our stories are fictional. This page describes our editorial voice, not a literal org chart.</p>
""".format(tips=TIPS_EMAIL)

REPRINTS_HTML = """
<p><strong>The Associated Guess</strong> welcomes links to our stories. Full-text republication requires permission.</p>
<h2>What you may do without asking</h2>
<ul>
  <li>Link to any story URL on {domain} with accurate headline attribution.</li>
  <li>Quote up to <strong>75 words</strong> with a clear link back and visible note that the source is parody fiction.</li>
  <li>Share on social platforms using our Open Graph previews — do not strip parody disclaimers.</li>
</ul>
<h2>What requires permission</h2>
<ul>
  <li>Republishing full articles on another site, app, or print product.</li>
  <li>Commercial reuse of headlines, dek copy, or hero images.</li>
  <li>Translation or adaptation for broadcast.</li>
</ul>
<h2>How to request</h2>
<p>Email <a href="mailto:{tips}">{tips}</a> with the story URL, intended use, territory, and run dates. We respond within a few business days.</p>
<h2>Partner announcements</h2>
<p>Pieces labeled as partner or portfolio announcements may include outbound links to real products and events. Reprint those sections only with original disclaimers intact.</p>
""".format(domain=DOMAIN, tips=TIPS_EMAIL)

TERMS_HTML = """
<p><strong>Last updated:</strong> September 18, 2026</p>
<p><strong>The Associated Guess</strong> ({domain}) is a satirical news publication operated by <strong>{legal}</strong>. Stories are fictional parody and should not be read as factual reporting.</p>
<h2>Use of the site</h2>
<p>You may read and share links to our articles for personal, non-commercial use. Do not scrape, republish full articles, or misrepresent satire as real news.</p>
<h2>Advertising</h2>
<p>Third-party ads (including Google AdSense) may appear on some pages. We are not responsible for advertiser content. Do not click ads to artificially inflate revenue.</p>
<h2>Disclaimer</h2>
<p>All characters, quotes, and events described are invented unless explicitly labeled otherwise. No professional, legal, medical, or financial advice is offered.</p>
<h2>Related sites</h2>
<p>Other properties under {legal} include <a href="{parent}" rel="noopener">laughing-dragons.com</a> and linked portfolio sites. Each has its own terms where posted.</p>
<h2>Contact</h2>
<p><a href="mailto:{email}">{email}</a></p>
""".format(
    legal=LEGAL_NAME,
    domain=DOMAIN,
    parent=PARENT_SITE,
    email=CONTACT_EMAIL,
)


def site_href(path: str, depth: int = 0) -> str:
    """Relative URL from a page at the given depth (0 = site root)."""
    clean = path.lstrip("/")
    if depth <= 0:
        return clean
    return ("../" * depth) + clean


def escape(text: str) -> str:
    return html.escape(text or "", quote=True)


def article_href(slug: str, depth: int = 0) -> str:
    """Article URLs always include /article/. Section pages sit one level down."""
    if depth <= 0:
        return f"article/{slug}/"
    return ("../" * depth) + f"article/{slug}/"


def home_anchor(fragment: str, depth: int = 0, on_homepage: bool = False) -> str:
    tag = fragment.lstrip("#")
    if on_homepage:
        return f"#{tag}"
    return f"{site_href('index.html', depth)}#{tag}"


def section_slug(section: str) -> str:
    return section.lower().replace(" ", "-")


def section_href(section: str, depth: int = 0, on_homepage: bool = False) -> str:
    slug = section_slug(section)
    if on_homepage:
        return f"#{slug}"
    return site_href(f"section/{slug}.html", depth)


def edition_line() -> str:
    day_num = datetime.now().timetuple().tm_yday
    return f"Vol. I · No. {day_num} · Millfield Bureau"


def byline_bio(name: str) -> str:
    return BYLINE_BIOS.get(name.strip()) or BYLINE_BIOS["Staff"]


def extract_body(text: str) -> str:
    stripped = text.lstrip("\ufeff")
    if stripped.startswith("---"):
        parts = stripped.split("---", 2)
        if len(parts) >= 3:
            return parts[2].strip()
    return stripped.strip()


def extract_title(meta: dict[str, str], body: str, path: Path) -> str:
    title = (meta.get("title") or "").strip()
    if title:
        return title
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("#"):
            return line.lstrip("#").strip()
    stem = path.stem
    if stem.startswith("dr-"):
        parts = stem.split("-", 2)
        if len(parts) >= 3:
            return parts[2].replace("-", " ").title()
    return stem.replace("-", " ").title()


def slug_from_path(path: Path) -> str:
    stem = path.stem
    raw = stem
    if stem.startswith("dr-"):
        match = re.match(r"dr-\d+-(.+)", stem, re.I)
        if match:
            raw = match.group(1)
    return re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-") or "story"


def article_id(meta: dict[str, str], path: Path) -> str:
    raw = (meta.get("id") or path.stem).strip()
    match = ID_RE.search(raw)
    if match:
        return f"dr-{int(match.group(1)):04d}"
    return raw


def numeric_id(article_id_str: str) -> int:
    match = ID_RE.search(article_id_str)
    return int(match.group(1)) if match else 0


def is_excluded_path(path: Path) -> bool:
    parts = {p.lower() for p in path.parts}
    if "quarantine" in parts or "dont-use" in parts:
        return True
    name = path.name.lower()
    if name == "manifest.json":
        return True
    if "{nnnn}" in name or "{slug}" in name:
        return True
    if any(skip in name for skip in SKIP_NAME_PARTS):
        return True
    return False


def collect_vault_paths(*, include_date_folders: bool = False) -> list[Path]:
    """Stories-Used only by default; date-folder drafts stay off the live site until ON004 publishes."""
    paths: list[Path] = []
    if not ARTICLES_DIR.is_dir():
        return paths
    if STORIES_USED.is_dir():
        paths.extend(sorted(STORIES_USED.glob("*.md")))
    if include_date_folders:
        for child in sorted(ARTICLES_DIR.iterdir()):
            if not child.is_dir():
                continue
            if child.name in ("Stories-Used", "quarantine", "Dont-Use"):
                continue
            if DATE_FOLDER_RE.match(child.name):
                paths.extend(sorted(child.glob("*.md")))
    unique: dict[str, Path] = {}
    for path in paths:
        if is_excluded_path(path):
            continue
        key = path.name.lower()
        if key not in unique:
            unique[key] = path
    return sorted(unique.values(), key=lambda p: p.name.lower())


def normalize_dashes(text: str) -> str:
    return text.replace("\u2014", " - ")


def is_publishable_vault_article(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    if not text.lstrip().startswith("---"):
        return False
    meta = parse_frontmatter(text)
    if not str(meta.get("title") or "").strip():
        return False
    if owner_skip_story_reason(meta, slug=str(meta.get("slug") or path.stem)):
        return False
    body = extract_body(text)
    word_count = len(re.findall(r"\w+", body))
    read_minutes = max(1, round(word_count / 200))
    return word_count >= MIN_INDEXABLE_WORDS and read_minutes >= MIN_INDEXABLE_READ_MINUTES


def find_pending_backlog_articles() -> list[Path]:
    if not BACKLOG.is_dir():
        return []
    return [
        p
        for p in sorted(BACKLOG.glob("*.md"))
        if not is_excluded_path(p)
        and p.name.lower() != "readme.md"
        and is_publishable_vault_article(p)
        and is_backlog_eligible(p, VAULT)
    ]


def find_pending_date_folder_articles() -> list[Path]:
    pending: list[tuple[str, str, Path]] = []
    if not ARTICLES_DIR.is_dir():
        return []
    for child in sorted(ARTICLES_DIR.iterdir()):
        if not child.is_dir() or not DATE_FOLDER_RE.match(child.name):
            continue
        for path in sorted(child.glob("*.md")):
            if is_excluded_path(path):
                continue
            if not is_publishable_vault_article(path):
                continue
            pending.append((child.name, path.name.lower(), path))
    pending.sort(key=lambda row: (row[0], row[1]))
    return [path for _, _, path in pending]


def find_today_trending_publish_candidate(live_date: date | None = None) -> Path | None:
    """Today's date folder: first .md with trending: true (alphabetical)."""
    live = live_date or datetime.now(ET).date()
    today_dir = ARTICLES_DIR / live.isoformat()
    if not today_dir.is_dir():
        return None
    for path in sorted(today_dir.glob("*.md")):
        if is_excluded_path(path) or not is_publishable_vault_article(path):
            continue
        try:
            meta = parse_frontmatter(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        if parse_frontmatter_flag(meta.get("trending")):
            return path
    return None


def pick_next_publish_source(live_date: date | None = None) -> tuple[Path | None, str]:
    """Priority: today's trending, Backlog FIFO, then other date folders."""
    trending = find_today_trending_publish_candidate(live_date)
    if trending is not None:
        return trending, "trending-today"
    backlog = find_pending_backlog_articles()
    if backlog:
        return backlog[0], "Backlog"
    daily = find_pending_date_folder_articles()
    if daily:
        return daily[0], daily[0].parent.name
    return None, ""


def find_pending_publish_articles() -> list[Path]:
    """Legacy helper: flat list in publish priority order."""
    src, _ = pick_next_publish_source()
    if src is None:
        return []
    rest: list[Path] = []
    trending = find_today_trending_publish_candidate()
    if trending is not None:
        rest.append(trending)
    rest.extend(find_pending_backlog_articles())
    rest.extend(find_pending_date_folder_articles())
    seen: set[Path] = set()
    ordered: list[Path] = []
    for p in rest:
        if p not in seen:
            seen.add(p)
            ordered.append(p)
    return ordered


def update_frontmatter_published(path: Path, pub_date: str) -> None:
    text = path.read_text(encoding="utf-8")
    if not text.lstrip().startswith("---"):
        return
    parts = text.split("---", 2)
    if len(parts) < 3:
        return
    fm = parts[1]
    if re.search(r"^published:\s*", fm, re.MULTILINE):
        fm = re.sub(r"^published:\s*.*$", f"published: {pub_date}", fm, flags=re.MULTILINE)
    else:
        fm = fm.rstrip() + f"\npublished: {pub_date}\n"
    path.write_text(f"---{fm}---{parts[2]}", encoding="utf-8")


def publish_one_from_path(src: Path, *, live_date: date | None = None, source_queue: str = "explicit") -> dict[str, Any]:
    """Move one specific vault draft to Stories-Used with today's live published date."""
    live = live_date or datetime.now(ET).date()
    pub_str = live.isoformat()
    if not src.is_file():
        return {"published": None, "live_date": pub_str, "reason": f"source missing: {src}"}
    if is_excluded_path(src) and "dont-use" not in {p.lower() for p in src.parts}:
        return {"published": None, "live_date": pub_str, "reason": f"source excluded: {src}"}
    update_frontmatter_published(src, pub_str)
    STORIES_USED.mkdir(parents=True, exist_ok=True)
    dest = STORIES_USED / src.name
    if dest.exists():
        return {"published": src.name, "live_date": pub_str, "source": source_queue, "error": "already in Stories-Used"}
    shutil.move(str(src), str(dest))
    manifest: list[dict[str, str]] = []
    if MANIFEST_PATH.exists():
        try:
            manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            manifest = []
    manifest.append(
        {
            "id": article_id(parse_frontmatter(dest.read_text(encoding="utf-8")), dest),
            "filename": src.name,
            "from": str(src),
            "archived_at": datetime.now(UTC).isoformat(),
            "live_date": pub_str,
            "source_queue": source_queue,
        }
    )
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    dedup = purge_vault_duplicates(dest, vault=VAULT)
    return {
        "published": src.name,
        "live_date": pub_str,
        "source": source_queue,
        "dest": str(dest),
        "dedup_removed": dedup.get("removed") or [],
    }


def publish_one_pending(live_date: date | None = None) -> dict[str, Any]:
    """Move one vault draft to Stories-Used with today's live published date (ON004)."""
    live = live_date or datetime.now(ET).date()
    pub_str = live.isoformat()
    src, source_queue = pick_next_publish_source(live)
    if src is None:
        return {"published": None, "live_date": pub_str, "reason": "no pending drafts in Backlog or date folders"}
    return publish_one_from_path(src, live_date=live, source_queue=source_queue)


def normalize_section(raw: str) -> str:
    section = (raw or "News").strip()
    if section.lower() == "satire":
        return "News"
    for name in SECTIONS:
        if section.lower() == name.lower():
            return name
    return "News"


def parse_frontmatter_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    token = str(value or "").strip().lower()
    return token in {"true", "yes", "1", "front", "breaking", "featured", "on"}


def strip_workflow_lines(body: str) -> str:
    """Drop internal satire-vault production notes from publishable body copy."""
    kept: list[str] = []
    for line in body.splitlines():
        stripped = line.strip()
        if WORKFLOW_LINE_RE.match(stripped):
            continue
        if re.match(r"^(Setup|Punchline|Scene|Beat):", stripped, re.I):
            continue
        kept.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def first_sentence(text: str) -> str:
    para = re.sub(r"\s+", " ", text.split("\n\n")[0]).strip()
    match = re.search(r"^(.+?[.!?])(?:\s|$)", para)
    return match.group(1).strip() if match else para


def headline_from_body(body: str, max_len: int = 100) -> str:
    headline = first_sentence(body).rstrip(".!?").strip()
    if len(headline) <= max_len:
        return headline
    trimmed = headline[:max_len].rsplit(" ", 1)[0]
    return trimmed.rstrip(",;:")


def is_legacy_placeholder(path: Path, title: str, meta: dict[str, str]) -> bool:
    if (meta.get("title") or "").strip():
        return False
    if PLACEHOLDER_TITLE_RE.match(title.strip()):
        return True
    return bool(LEGACY_PLACEHOLDER_SLUG_RE.match(path.stem))


def is_junk_article(title: str, body: str, slug: str) -> bool:
    if re.search(r"\bsatire\b", title, re.I):
        return True
    if "satire-article" in slug.lower():
        return True
    sentences = len(re.findall(r"[.!?]", body))
    if sentences < 2:
        return True
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    if len(lines) >= 4 and sentences < len(lines) // 2:
        return True
    return False


def ingest_article(path: Path) -> dict[str, Any] | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    meta = parse_frontmatter(text)
    body = strip_workflow_lines(normalize_dashes(extract_body(text)))
    title = normalize_dashes(extract_title(meta, body, path))
    slug = slug_from_path(path)
    if not title or len(body) < 80:
        return None
    if PLACEHOLDER_SLUG_RE.match(slug):
        return None
    if is_junk_article(title, body, slug):
        return None
    placeholder = is_legacy_placeholder(path, title, meta)
    if placeholder:
        title = headline_from_body(body)
    aid = article_id(meta, path)
    word_count = len(re.findall(r"\w+", body))
    read_minutes = max(1, round(word_count / 200))
    section = normalize_section(meta.get("section") or meta.get("category") or "News")
    dek_raw = normalize_dashes((meta.get("dek") or "").strip())
    if not dek_raw or placeholder or PLACEHOLDER_TITLE_RE.match(dek_raw) or dek_raw == title:
        dek = first_sentence(body)[:160]
    else:
        dek = dek_raw
    if re.search(r"\bsatire\b", dek, re.I):
        dek = first_sentence(body)[:160]
    image_prompt = (meta.get("image_prompt") or "").strip()
    hero_image, thumb_image = pick_article_images(
        article_id=aid,
        slug=slug,
        title=title,
        dek=dek,
        section=section,
        body=body,
        image_prompt=image_prompt,
    )
    return {
        "id": aid,
        "slug": slug,
        "title": title,
        "dek": dek,
        "section": section,
        "byline": normalize_dashes((meta.get("byline") or "Staff").strip()),
        "dateline": normalize_dashes((meta.get("dateline") or "").strip()),
        "kind": (meta.get("kind") or "news").strip(),
        "promo": (meta.get("promo") or "none").strip(),
        "promo_url": (meta.get("promo_url") or "").strip(),
        "body": body,
        "body_html": body_to_html(body),
        "read_minutes": read_minutes,
        "word_count": word_count,
        "indexable": word_count >= MIN_INDEXABLE_WORDS
        and read_minutes >= MIN_INDEXABLE_READ_MINUTES,
        "source_path": str(path),
        "hero_image": hero_image,
        "thumb_image": thumb_image,
        "image_prompt": image_prompt,
        "published": (meta.get("published") or "").strip(),
        "featured": parse_frontmatter_flag(meta.get("featured")),
        "trending": parse_frontmatter_flag(meta.get("trending")),
        "quick_links": parse_quick_links(meta.get("quick_links") or ""),
        "_num_id": numeric_id(aid),
    }


LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
WORKFLOW_LINE_RE = re.compile(r"^\s*\*\*(Setup|Punchline|Scene|Beat):?\*\*", re.I)
LEGACY_PLACEHOLDER_SLUG_RE = re.compile(r"^article-\d+$", re.I)
PLACEHOLDER_TITLE_RE = re.compile(r"^article\s*\d+$", re.I)

# ~70% Lit Printz on owned promo slots; remainder split across portfolio hub + THEM 1947.
HOUSE_AD_LITPRINTZ_WEIGHT = 70
HOUSE_AD_HUB_WEIGHT = 15
HOUSE_AD_THEM1947_WEIGHT = 15

HOUSE_ADS: list[dict[str, str]] = [
    {
        "id": "hub",
        "title": "Laughing Dragons Productions",
        "line": "Indie games, creative tools, and podcasts — new releases from the studio.",
        "url": "https://laughing-dragons.com",
        "cta": "Explore now",
        "image": "https://laughing-dragons.com/assets/brand/ldp-workroom-banner.png",
        "image_alt": "Laughing Dragons Productions workroom",
    },
    {
        "id": "them1947",
        "title": "THEM 1947",
        "line": "Display-grade alien Grey prints and classified-adjacent files.",
        "url": "https://them1947.com",
        "cta": "Browse archive",
        "image": "https://them1947.com/assets/video/landing-poster.jpg",
        "image_alt": "THEM 1947 classified landing art",
    },
    {
        "id": "litprintz",
        "title": "Lit Printz",
        "line": "Drinkware, wellness theater, and things printed different.",
        "url": "https://litprintz.com",
        "cta": "Shop prints",
        "image": "https://litprintz.com/cdn/shop/files/ChatGPT_Image_Jul_2_2026_11_32_32_PM.png?v=1783049617",
        "image_alt": "Lit Printz drinkware and print designs",
    },
]


SMALL_ARTICLE_MAX_MINUTES = 2


def home_page_key() -> str:
    return f"home-{datetime.now().strftime('%Y-%m-%d')}"


def is_small_article(article: dict[str, Any]) -> bool:
    return int(article.get("read_minutes") or 99) <= SMALL_ARTICLE_MAX_MINUTES


def article_house_ad_top(article: dict[str, Any]) -> str:
    if is_small_article(article):
        return ""
    return house_ad_markup(0, article["slug"], "article-top")


def article_house_ad_bottom(article: dict[str, Any]) -> str:
    return house_ad_markup(1, article["slug"], "article-bottom")


ARTICLE_REDIRECTS: dict[str, str] = {
    "dolly-lives-on-in-our-hearts": "dolly-dies-at-80",
    "dolly-parton-dies-at-80-nation-briefly-forgets-she-was-already-immortal": "dolly-dies-at-80",
    "internet-kills-dolly-parton-again-she-was-just-updating-avatar": "dolly-dies-at-80",
}


def write_article_redirects() -> None:
    for old_slug, new_slug in ARTICLE_REDIRECTS.items():
        dest = f"https://{DOMAIN}/article/{new_slug}/"
        path = SITE / "article" / old_slug / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"UTF-8\" />"
            '<meta name="robots" content="noindex, nofollow" />'
            f"<meta http-equiv=\"refresh\" content=\"0;url={dest}\" />"
            f"<link rel=\"canonical\" href=\"{dest}\" />"
            f"<title>Redirect</title></head><body>"
            f"<p>Moved: <a href=\"{dest}\">Continue</a></p></body></html>",
            encoding="utf-8",
        )


def pick_house_ad(slot: int, slug: str) -> dict[str, str]:
    by_id = {ad["id"]: ad for ad in HOUSE_ADS}
    seed = sum(ord(c) for c in (slug or "story")) + slot * 31
    roll = seed % 100
    if roll < HOUSE_AD_LITPRINTZ_WEIGHT:
        return by_id["litprintz"]
    if roll < HOUSE_AD_LITPRINTZ_WEIGHT + HOUSE_AD_HUB_WEIGHT:
        return by_id["hub"]
    return by_id["them1947"]


def house_ad_inner(ad: dict[str, str]) -> str:
    img = ad.get("image") or ""
    img_alt = escape(ad.get("image_alt") or ad["title"])
    media = ""
    if img:
        media = (
            f'<div class="house-ad-media">'
            f'<img src="{html.escape(img, quote=True)}" alt="{img_alt}" loading="lazy" width="140" height="90" />'
            f"</div>"
        )
    return (
        f'<span class="house-ad-label">Promoted</span>'
        f'<a class="house-ad-link" href="{html.escape(ad["url"], quote=True)}" rel="noopener sponsored">'
        f"{media}"
        f'<div class="house-ad-copy">'
        f'<span class="house-ad-title">{escape(ad["title"])}</span>'
        f'<span class="house-ad-line">{escape(ad["line"])}</span>'
        f'<span class="house-ad-cta">{escape(ad["cta"])} ›</span>'
        f"</div></a>"
    )


def house_ad_markup(slot: int, slug: str, placement: str = "") -> str:
    ad = pick_house_ad(slot, slug)
    place_cls = f" house-ad-{placement}" if placement else ""
    return (
        f'<aside class="house-ad-block house-ad-rotate{place_cls}" data-ad-slot="{slot}" '
        f'aria-label="Promoted: {escape(ad["title"])}">'
        f"{house_ad_inner(ad)}"
        f"</aside>"
    )


def house_ads_catalog_json() -> str:
    return json.dumps(HOUSE_ADS, ensure_ascii=False)


def apply_inline_formatting(text: str) -> str:
    parts: list[str] = []
    last = 0
    for match in BOLD_RE.finditer(text):
        if match.start() > last:
            parts.append(escape(text[last : match.start()]))
        parts.append(f"<strong>{escape(match.group(1))}</strong>")
        last = match.end()
    if last < len(text):
        parts.append(escape(text[last:]))
    return "".join(parts) if parts else escape(text)


def inline_markdown(text: str) -> str:
    """Convert [label](url) and **bold**; escape other text."""
    parts: list[str] = []
    last = 0
    for match in LINK_RE.finditer(text):
        if match.start() > last:
            parts.append(apply_inline_formatting(text[last : match.start()]))
        label = escape(match.group(1))
        url = html.escape(match.group(2).strip(), quote=True)
        parts.append(f'<a href="{url}" rel="noopener">{label}</a>')
        last = match.end()
    if last < len(text):
        parts.append(apply_inline_formatting(text[last:]))
    return "".join(parts) if parts else apply_inline_formatting(text)


def body_to_html(body: str) -> str:
    blocks = [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]
    parts: list[str] = []
    for block in blocks:
        if block.startswith("## "):
            parts.append(f'<h2 class="article-subhead">{escape(block[3:].strip())}</h2>')
            continue
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if lines and all(ln.startswith("- ") for ln in lines):
            items = "".join(f"<li>{inline_markdown(ln[2:])}</li>" for ln in lines)
            parts.append(f"<ul class=\"article-list\">{items}</ul>")
            continue
        if block.startswith("#"):
            continue
        parts.append(f"<p>{inline_markdown(block)}</p>")
    return "\n".join(parts) if parts else f"<p>{escape(body[:500])}</p>"


def assign_display_dates(articles: list[dict[str, Any]]) -> None:
    dated: list[dict[str, Any]] = []
    undated: list[dict[str, Any]] = []
    for article in articles:
        pub = (article.get("published") or "").strip()
        try:
            if pub and len(pub) >= 10:
                d = date.fromisoformat(pub[:10])
                article["display_date"] = d.isoformat()
                article["display_date_long"] = format_long_date(d)
                dated.append(article)
                continue
        except ValueError:
            pass
        undated.append(article)

    undated.sort(key=lambda a: a["_num_id"] or 99999)
    start = date(2026, 1, 2)
    end = date(2026, 8, 19)
    total_days = (end - start).days
    n = len(undated)
    if n == 1:
        undated[0]["display_date"] = end.isoformat()
        undated[0]["display_date_long"] = format_long_date(end)
    elif n > 1:
        for i, article in enumerate(undated):
            offset = round(i * total_days / (n - 1))
            d = start + timedelta(days=offset)
            article["display_date"] = d.isoformat()
            article["display_date_long"] = format_long_date(d)

    articles.clear()
    articles.extend(dated + undated)
    articles.sort(key=lambda a: a["display_date"], reverse=True)


def format_long_date(d: date) -> str:
    return d.strftime("%A, %B %d, %Y").replace(" 0", " ")


def parse_quick_links(raw: str) -> list[tuple[str, str]]:
    """Parse frontmatter quick_links: 'Label|url;Label|url'."""
    links: list[tuple[str, str]] = []
    for chunk in (raw or "").split(";"):
        chunk = chunk.strip()
        if not chunk or "|" not in chunk:
            continue
        label, url = chunk.split("|", 1)
        label = label.strip()
        url = url.strip()
        if label and url.startswith(("http://", "https://")):
            links.append((label, url))
    return links


def article_quick_links_markup(article: dict[str, Any]) -> str:
    links = article.get("quick_links") or []
    if not links:
        return ""
    items = []
    for index, (label, url) in enumerate(links):
        cls = "article-quick-link"
        if index == 0:
            cls += " article-quick-link-primary"
        items.append(
            f'<a class="{cls}" href="{escape(url)}" rel="noopener">{escape(label)}</a>'
        )
    return (
        '<nav class="article-quick-links" aria-label="Quick links">'
        '<p class="article-quick-links-label">Go to</p>'
        f'<div class="article-quick-links-row">{"".join(items)}</div>'
        "</nav>"
    )


def promo_footer(article: dict[str, Any]) -> str:
    promo = article.get("promo", "none")
    url = article.get("promo_url", "")
    if promo == "none" or not url:
        return ""
    return f'<p class="promo-link"><a href="{escape(url)}" rel="noopener">{escape(promo)}</a></p>'


def ad_slot_markup(key: str, extra_class: str = "") -> str:
    cls = f"ad-slot {extra_class}".strip()
    return f'<div class="{cls}" data-ad-slot="{escape(key)}"></div>'


def header_ad_markup(show_ads: bool = True) -> str:
    return ad_slot_markup("header", "ad-slot-header") if show_ads else ""


def social_meta_tags(
    *,
    title: str,
    description: str,
    url: str,
    image: str = "",
    og_type: str = "website",
) -> str:
    meta_desc = description or TAGLINE
    tags = [
        f'  <meta property="og:type" content="{escape(og_type)}" />',
        f'  <meta property="og:site_name" content="{escape(BRAND)}" />',
        f'  <meta property="og:title" content="{escape(title)}" />',
        f'  <meta property="og:description" content="{escape(meta_desc)}" />',
        f'  <meta property="og:url" content="{escape(url)}" />',
    ]
    if image:
        tags.extend(
            [
                f'  <meta property="og:image" content="{escape(image)}" />',
                f'  <meta name="twitter:card" content="summary_large_image" />',
                f'  <meta name="twitter:title" content="{escape(title)}" />',
                f'  <meta name="twitter:description" content="{escape(meta_desc)}" />',
                f'  <meta name="twitter:image" content="{escape(image)}" />',
            ]
        )
    else:
        tags.extend(
            [
                f'  <meta name="twitter:card" content="summary" />',
                f'  <meta name="twitter:title" content="{escape(title)}" />',
                f'  <meta name="twitter:description" content="{escape(meta_desc)}" />',
            ]
        )
    return "\n".join(tags) + "\n"


def footer_disclaimer(depth: int = 0) -> str:
    return f"""
<div class="footer-disclaimer" role="note">
  <p><strong>Parody publication.</strong> {escape(BRAND)} publishes original fictional news for entertainment — not factual reporting. Partner announcements are labeled in the story. <a href="{site_href("about.html", depth)}">About</a> · <a href="{site_href("editorial-standards.html", depth)}">Editorial standards</a> · <a href="{site_href("corrections.html", depth)}">Corrections</a></p>
</div>"""


def org_json_ld() -> str:
    payload = {
        "@context": "https://schema.org",
        "@type": "NewsMediaOrganization",
        "name": BRAND,
        "url": f"https://{DOMAIN}/",
        "description": "Original parody news publication operated by Laughing Dragons Productions.",
        "email": CONTACT_EMAIL,
        "sameAs": [PARENT_SITE],
        "publishingPrinciples": f"https://{DOMAIN}/editorial-standards.html",
        "masthead": f"https://{DOMAIN}/newsroom.html",
    }
    website = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": BRAND,
        "url": f"https://{DOMAIN}/",
        "potentialAction": {
            "@type": "SearchAction",
            "target": f"https://{DOMAIN}/search.html?q={{search_term_string}}",
            "query-input": "required name=search_term_string",
        },
    }
    return (
        '<script type="application/ld+json">'
        + json.dumps(payload, ensure_ascii=False)
        + "</script>\n"
        + '<script type="application/ld+json">'
        + json.dumps(website, ensure_ascii=False)
        + "</script>"
    )


def article_json_ld(article: dict[str, Any]) -> str:
    pub = article.get("display_date") or article.get("published") or ""
    payload = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": article.get("title") or "",
        "description": article.get("dek") or "",
        "datePublished": pub,
        "dateModified": pub,
        "author": {"@type": "Person", "name": article.get("byline") or "Staff"},
        "publisher": {
            "@type": "NewsMediaOrganization",
            "name": BRAND,
            "url": f"https://{DOMAIN}/",
        },
        "mainEntityOfPage": f"https://{DOMAIN}/article/{article.get('slug')}/",
        "isAccessibleForFree": True,
    }
    if article.get("hero_image"):
        payload["image"] = [article["hero_image"]]
    if (article.get("kind") or "").strip().lower() != "real":
        payload["genre"] = "Satire"
    return (
        '<script type="application/ld+json">'
        + json.dumps(payload, ensure_ascii=False)
        + "</script>"
    )


def render_article_breadcrumb(article: dict[str, Any], depth: int) -> str:
    section = article.get("section") or "News"
    sec_slug = section_slug(section)
    return f"""
<nav class="article-breadcrumb" aria-label="Breadcrumb">
  <ol>
    <li><a href="{site_href("index.html", depth)}">Home</a></li>
    <li><a href="{site_href(f"section/{sec_slug}.html", depth)}">{escape(section)}</a></li>
    <li aria-current="page">{escape(article.get("title") or "")}</li>
  </ol>
</nav>"""


def render_author_box(article: dict[str, Any]) -> str:
    byline = (article.get("byline") or "Staff").strip()
    bio = byline_bio(byline)
    dateline = (article.get("dateline") or "").strip()
    loc = f" · {escape(dateline)}" if dateline else ""
    return f"""
<aside class="author-box" aria-label="About the author">
  <p class="author-box-label">Filed by</p>
  <p class="author-box-name">{escape(byline)}{loc}</p>
  <p class="author-box-bio">{escape(bio)}</p>
</aside>"""


def render_article_share(article: dict[str, Any], depth: int) -> str:
    url = f"https://{DOMAIN}/article/{article.get('slug')}/"
    title = quote(article.get("title") or "")
    mail_subject = quote(article.get("title") or "Story from The Associated Guess")
    mail_body = quote(url)
    return f"""
<div class="article-share" aria-label="Share this story">
  <span class="article-share-label">Share</span>
  <a href="mailto:?subject={mail_subject}&amp;body={mail_body}">Email</a>
  <a href="https://twitter.com/intent/tweet?url={quote(url)}&amp;text={title}" rel="noopener">Post</a>
  <a href="{site_href("reprints.html", depth)}">Reprints</a>
</div>"""


def render_headlines_ticker(articles: list[dict[str, Any]], depth: int = 0) -> str:
    picks = pick_homepage_featured(articles, limit=6)
    if not picks:
        return ""
    items = "".join(
        f'<a href="{article_href(a["slug"], depth)}" class="ticker-item">{escape(a["title"])}</a>'
        for a in picks
    )
    return f"""
<div class="headlines-ticker" aria-label="Latest headlines">
  <span class="ticker-label">Latest</span>
  <div class="ticker-track">{items}</div>
</div>"""


def render_home_stats(articles: list[dict[str, Any]]) -> str:
    total = len(articles)
    indexable = sum(1 for a in articles if a.get("indexable"))
    updated = datetime.now().strftime("%B %d, %Y").replace(" 0", " ")
    return (
        f'<p class="home-publication-stats">'
        f"<strong>{total}</strong> stories in archive · "
        f"<strong>{indexable}</strong> full-length pieces · "
        f"Updated {escape(updated)} · "
        f'<a href="feed.xml">RSS</a></p>'
    )


def chrome_head(
    page_title: str,
    depth: int = 0,
    description: str = "",
    canonical_path: str = "",
    body_class: str = "",
    og_image: str = "",
    og_type: str = "website",
    include_adsense_script: bool = True,
    robots_noindex: bool = False,
    json_ld: str = "",
) -> str:
    title = escape(page_title)
    meta_desc = escape(description or TAGLINE)
    root_attr = site_href("", depth).rstrip("/") or "."
    css = site_href("assets/css/paper.css", depth)
    canonical = ""
    social = ""
    if canonical_path:
        canonical_url = f"https://{DOMAIN}/{canonical_path.lstrip('/')}"
        canonical = f'  <link rel="canonical" href="{canonical_url}" />\n'
        social = social_meta_tags(
            title=page_title,
            description=description,
            url=canonical_url,
            image=og_image,
            og_type=og_type,
        )
    body_attrs = f' class="{escape(body_class)}"' if body_class else ""
    robots_meta = '  <meta name="robots" content="noindex, follow" />\n' if robots_noindex else ""
    consent_defaults = ""
    adsense_script = ""
    if include_adsense_script:
        consent_defaults = """  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('consent', 'default', {
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      analytics_storage: 'denied',
      wait_for_update: 500
    });
  </script>
"""
        adsense_script = (
            f'  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_PUBLISHER}" crossorigin="anonymous"></script>\n'
        )
    json_ld_block = f"{json_ld}\n" if json_ld else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="description" content="{meta_desc}" />
{robots_meta}  <title>{title}  -  {escape(BRAND)}</title>
{canonical}{social}{json_ld_block}  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Libre+Baskerville:ital,wght@0,400;0,700;1,400&family=Source+Sans+3:wght@400;600;700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="{css}" />
{consent_defaults}{adsense_script}</head>
<body{body_attrs} data-site-root="{root_attr}">"""


def chrome_header(active_section: str = "", depth: int = 0, on_homepage: bool = False, show_ads: bool = True) -> str:
    today = datetime.now().strftime("%A, %B %d, %Y").replace(" 0", " ")
    home = site_href("index.html", depth)
    nav_items = "".join(
        f'<a href="{section_href(s, depth, on_homepage)}" class="nav-link{" active" if s == active_section else ""}">{escape(s)}</a>'
        for s in SECTIONS
    )
    return f"""
<header class="site-header">
  <div class="utility-bar">
    <span class="utility-date">{today} · {edition_line()}</span>
    <nav class="utility-links">
      <a href="{site_href("newsroom.html", depth)}">Newsroom</a>
      <a href="{site_href("about.html", depth)}">About</a>
      <a href="{site_href("contact.html", depth)}">Contact</a>
      <a href="{site_href("feed.xml", depth)}">RSS</a>
      <a href="{home_anchor("newsletter", depth, on_homepage)}">Newsletter</a>
      <span class="subscribe-cta" data-feature="subscription" aria-hidden="true"><a href="#">Subscribe</a></span>
    </nav>
  </div>
  <div class="masthead-row">
    <div class="weather-widget">72°F · Partly Absurd · Millfield</div>
    <div class="masthead-center">
      <a href="{home}" class="masthead-logo">{escape(BRAND)}</a>
      <p class="masthead-tagline">{escape(TAGLINE)}</p>
      <p class="masthead-edition">Published by {escape(LEGAL_NAME)}</p>
    </div>
    <form class="search-box" action="{site_href("search.html", depth)}" method="get" role="search">
      <input type="search" name="q" placeholder="Search" aria-label="Search stories" autocomplete="off" />
    </form>
  </div>
  <nav class="main-nav" aria-label="Sections">
    {nav_items}
    <button type="button" class="nav-toggle" aria-label="Menu">☰</button>
  </nav>
</header>"""


def chrome_footer(depth: int = 0, on_homepage: bool = False, show_ads: bool = True) -> str:
    section_links = "".join(
        f'<li><a href="{section_href(s, depth, on_homepage)}">{escape(s)}</a></li>'
        for s in SECTIONS
    )
    js = site_href("assets/js/paper.js", depth)
    config_js = site_href("assets/js/config.js", depth)
    adsense_js = site_href("assets/js/adsense.js", depth)
    footer_ad = ad_slot_markup("footer", "ad-slot-footer") if show_ads else ""
    adsense_script_tag = f'<script src="{adsense_js}"></script>\n' if show_ads else ""
    return f"""
<footer class="site-footer">
  <div class="footer-grid">
    <div>
      <strong>{escape(BRAND)}</strong>
      <p class="footer-tagline">{escape(TAGLINE)}</p>
      <p class="footer-parent">A <a href="{PARENT_SITE}" rel="noopener">{escape(LEGAL_NAME)}</a> property</p>
      <p class="footer-copy">© 2026 {escape(BRAND)} · {escape(DOMAIN)}</p>
      <p class="footer-rss"><a href="{site_href("feed.xml", depth)}">RSS feed</a> · Tips: <a href="mailto:{TIPS_EMAIL}">{TIPS_EMAIL}</a></p>
    </div>
    <div>
      <h4>Sections</h4>
      <ul>{section_links}</ul>
    </div>
    <div>
      <h4>Company</h4>
      <ul>
        <li><a href="{site_href("newsroom.html", depth)}">Newsroom</a></li>
        <li><a href="{site_href("about.html", depth)}">About</a></li>
        <li><a href="{site_href("editorial-standards.html", depth)}">Editorial standards</a></li>
        <li><a href="{site_href("corrections.html", depth)}">Corrections</a></li>
        <li><a href="{site_href("reprints.html", depth)}">Reprints</a></li>
        <li><a href="{site_href("contact.html", depth)}">Contact</a></li>
        <li><a href="{site_href("privacy.html", depth)}">Privacy</a></li>
        <li><a href="{site_href("terms.html", depth)}">Terms</a></li>
        <li><a href="{home_anchor("newsletter", depth, on_homepage)}">Newsletter</a></li>
        <li><a href="{PARENT_SITE}" rel="noopener">{escape(LEGAL_NAME)}</a></li>
      </ul>
    </div>
  </div>
  {footer_disclaimer(depth)}
  {footer_ad}
</footer>
<script type="application/json" id="house-ads-data">{house_ads_catalog_json()}</script>
<script src="{config_js}"></script>
{adsense_script_tag}<script src="{js}"></script>
</body>
</html>"""


def render_card(article: dict[str, Any], size: str = "small", depth: int = 0) -> str:
    url = article_href(article["slug"], depth)
    head_tag = "h2" if size in {"medium", "large"} else "h3"
    return f"""
<article class="story-card story-card-{size}">
  <a href="{url}" class="story-thumb-link">
    <img src="{escape(article['thumb_image'])}" alt="" loading="lazy" class="story-thumb" />
  </a>
  <p class="story-kicker">{escape(article['section'].upper())}</p>
  <{head_tag} class="story-headline"><a href="{url}">{escape(article['title'])}</a></{head_tag}>
  <p class="story-dek">{escape(article['dek'][:140])}</p>
  <p class="story-meta">By {escape(article['byline'])} · {escape(article['display_date_long'])} · {article['read_minutes']} min read</p>
</article>"""


def featured_priority(article: dict[str, Any], today_iso: str) -> tuple[int, int, int]:
    """Higher sorts first: recency, then small boosts for today/trending/featured."""
    try:
        day_ord = date.fromisoformat(article["display_date"]).toordinal()
    except (KeyError, ValueError, TypeError):
        day_ord = 0
    boost = 0
    if article.get("display_date") == today_iso:
        boost += 3
    if article.get("trending"):
        boost += 2
    if article.get("featured"):
        boost += 1
    return (day_ord, boost, article.get("_num_id") or 0)


def public_articles(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Indexable stories only — surfaced on home, sections, archive, and RSS."""
    return [a for a in articles if a.get("indexable") and a.get("title") and a.get("slug")]


def pick_homepage_featured(
    articles: list[dict[str, Any]], *, limit: int = 4, today: date | None = None
) -> list[dict[str, Any]]:
    today = today or date.today()
    today_iso = today.isoformat()
    ranked = sorted(
        public_articles(articles),
        key=lambda a: featured_priority(a, today_iso),
        reverse=True,
    )
    return ranked[:limit]


def absolute_share_url(path: str) -> str:
    """Absolute HTTPS URL for Open Graph / Twitter cards."""
    raw = (path or "").strip()
    if not raw:
        return DEFAULT_OG_IMAGE
    if raw.startswith("http://") or raw.startswith("https://"):
        return raw
    return f"https://{DOMAIN}/{raw.lstrip('/')}"


def default_share_image(articles: list[dict[str, Any]] | None = None) -> str:
    """Share preview image for site pages — never a Lit Printz house-ad URL."""
    if articles:
        lead = pick_homepage_featured(articles, limit=1)
        if lead and lead[0].get("hero_image"):
            return absolute_share_url(str(lead[0]["hero_image"]))
    return DEFAULT_OG_IMAGE


def featured_badge(article: dict[str, Any], today_iso: str) -> str:
    if article.get("featured"):
        return '<span class="featured-badge">Featured</span>'
    if article.get("display_date") == today_iso:
        return '<span class="featured-badge featured-badge-today">Posted today</span>'
    return ""


def render_fold_hero(article: dict[str, Any], depth: int = 0, *, today_iso: str = "") -> str:
    url = article_href(article["slug"], depth)
    badge = featured_badge(article, today_iso)
    badge_html = f"    {badge}\n" if badge else ""
    return f"""
<div class="hero-layout">
  <a href="{url}"><img src="{escape(article['hero_image'])}" alt="" class="story-thumb" /></a>
  <div>
{badge_html}    <p class="story-kicker">{escape(article['section'].upper())}</p>
    <h2 class="story-headline"><a href="{url}">{escape(article['title'])}</a></h2>
    <p class="story-dek">{escape(article['dek'])}</p>
    <p class="story-meta">By {escape(article['byline'])} · {escape(article['display_date_long'])} · {article['read_minutes']} min read</p>
  </div>
</div>"""


def render_featured_section(articles: list[dict[str, Any]], depth: int = 0) -> str:
    featured = pick_homepage_featured(articles)
    if not featured:
        return ""
    today_iso = date.today().isoformat()
    hero_html = render_fold_hero(featured[0], depth, today_iso=today_iso)
    grid_html = "".join(render_card(a, "medium", depth) for a in featured[1:4])
    subtitle = '<p class="featured-lede" id="featured-lede">Latest from the wire · refreshes on load</p>'
    if featured[0].get("display_date") == today_iso:
        subtitle = '<p class="featured-lede" id="featured-lede">Lead story · posted today</p>'
    return f"""
<section class="featured-section" aria-label="Featured">
  <div class="featured-header">
    <h2 class="section-title">Featured</h2>
    {subtitle}
  </div>
  <div id="fold-hero" class="fold-hero shell" data-rotate="true">{hero_html}</div>
  <div id="fold-grid" class="fold-grid shell" data-rotate="true">{grid_html}</div>
</section>"""


def render_trending_list(articles: list[dict[str, Any]], limit: int = 5, depth: int = 0) -> str:
    items = []
    for i, a in enumerate(articles[:limit], 1):
        url = article_href(a["slug"], depth)
        items.append(
            f'<li><span class="trend-rank">{i}</span> '
            f'<a href="{url}">{escape(a["title"])}</a></li>'
        )
    return "\n".join(items)


def render_archive(articles: list[dict[str, Any]], depth: int = 0) -> str:
    by_month: dict[str, list[dict[str, Any]]] = {}
    for a in public_articles(articles):
        d = date.fromisoformat(a["display_date"])
        key = d.strftime("%B %Y")
        by_month.setdefault(key, []).append(a)
    chunks = []
    for month in sorted(by_month.keys(), key=lambda m: datetime.strptime(m, "%B %Y"), reverse=True):
        rows = []
        for a in by_month[month]:
            url = article_href(a["slug"], depth)
            rows.append(
                f'<li><a href="{url}">{escape(a["title"])}</a> '
                f'<span class="archive-meta">{escape(a["display_date_long"])} · {escape(a["section"])}</span></li>'
            )
        chunks.append(f'<section class="archive-month"><h3>{escape(month)}</h3><ul>{"".join(rows)}</ul></section>')
    return "\n".join(chunks)


def render_related_item(article: dict[str, Any], depth: int = 0) -> str:
    url = article_href(article["slug"], depth)
    return f"""
<a class="related-item" href="{url}">
  <img src="{escape(article['thumb_image'])}" alt="" loading="lazy" class="related-thumb" />
  <span class="related-kicker">{escape(article['section'].upper())}</span>
  <span class="related-title">{escape(article['title'])}</span>
</a>"""


def related_rank_key(current: dict[str, Any], candidate: dict[str, Any]) -> tuple[int, int, str]:
    score = 0
    if candidate.get("section") == current.get("section"):
        score += 100
    if candidate.get("byline") == current.get("byline"):
        score += 20
    cur_tokens = set((current.get("slug") or "").split("-"))
    cand_tokens = set((candidate.get("slug") or "").split("-"))
    score += len(cur_tokens & cand_tokens) * 15
    try:
        day_ord = date.fromisoformat(candidate["display_date"]).toordinal()
    except (KeyError, ValueError, TypeError):
        day_ord = 0
    return (score, day_ord, candidate.get("slug") or "")


def pick_related_articles(
    current: dict[str, Any],
    all_articles: list[dict[str, Any]],
    *,
    per_side: int = 4,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    candidates = [
        a
        for a in all_articles
        if a.get("slug") and a["slug"] != current.get("slug") and a.get("indexable")
    ]
    ranked = sorted(candidates, key=lambda a: related_rank_key(current, a), reverse=True)
    left = ranked[:per_side]
    used = {a["slug"] for a in left}
    right = [a for a in ranked if a["slug"] not in used][:per_side]
    return left, right


def render_related_rail(
    articles: list[dict[str, Any]], depth: int, heading: str, extra_class: str = ""
) -> str:
    if not articles:
        return ""
    cls = f"article-rail {extra_class}".strip()
    items = "".join(render_related_item(a, depth) for a in articles)
    return f"""
<aside class="{cls}" aria-label="{escape(heading)}">
  <h2 class="related-heading">{escape(heading)}</h2>
  <div class="related-list">{items}</div>
</aside>"""


def render_related_mobile(articles: list[dict[str, Any]], depth: int = 0) -> str:
    if not articles:
        return ""
    items = "".join(render_related_item(a, depth) for a in articles)
    return f"""
<section class="article-related-mobile" aria-label="Related stories">
  <h2 class="related-heading">Related stories</h2>
  <div class="related-list related-list-mobile">{items}</div>
</section>"""


def generate_index(articles: list[dict[str, Any]]) -> str:
    featured = pick_homepage_featured(articles)
    featured_slugs = {a["slug"] for a in featured}
    secondary = [a for a in public_articles(articles) if a["slug"] not in featured_slugs][:4]
    section_blocks = []
    for section in SECTIONS:
        sec_articles = [a for a in public_articles(articles) if a["section"] == section][:5]
        if not sec_articles:
            continue
        cards = "".join(render_card(a, depth=0) for a in sec_articles)
        sid = section_slug(section)
        intro = SECTION_INTROS.get(section, "")
        view_all = site_href(f"section/{sid}.html", 0)
        section_blocks.append(
            f'<section class="section-rail" id="{sid}">'
            f'<div class="section-rail-header"><h2 class="section-title">{escape(section)}</h2>'
            f'<a class="section-view-all" href="{view_all}">View all {escape(section)} →</a></div>'
            f'<p class="section-rail-intro">{escape(intro)}</p>'
            f'<div class="card-grid">{cards}</div></section>'
        )
    surfaced = public_articles(articles)
    opinion = [a for a in surfaced if a["section"] == "Opinion"][:4]
    investigations = [
        a
        for a in surfaced
        if "invest" in a["title"].lower() or a["section"] == "Strange America"
    ][:4]
    if not opinion:
        opinion = surfaced[8:12]
    if not investigations:
        investigations = surfaced[12:16]

    catalog_json = json.dumps(
        [article_catalog_entry(a) for a in surfaced],
        ensure_ascii=False,
    )

    share_image = default_share_image(articles)
    return (
        chrome_head(
            "Home",
            description=f"Original parody news from {BRAND}, published by {LEGAL_NAME}. Fictional stories in a straight news format — see Editorial Standards.",
            canonical_path="index.html",
            body_class="page-home",
            og_image=share_image,
            json_ld=org_json_ld(),
        )
        + chrome_header(on_homepage=True)
        + render_headlines_ticker(articles)
        + f"""
<main class="page-home">
  <div class="home-top">
    <div class="home-main">
      {render_home_stats(articles)}
      {house_ad_markup(0, home_page_key(), "page-top")}
      {render_featured_section(articles)}
      <section class="secondary-grid">
        <h2 class="visually-hidden">More headlines</h2>
        <div class="card-grid four-up">
          {"".join(render_card(a, depth=0) for a in secondary)}
        </div>
      </section>
      {"".join(section_blocks)}
      <section class="opinion-block" id="opinion">
        <h2 class="section-title">Opinion &amp; Investigations</h2>
        <div class="two-col">
          <div><h3>Opinion</h3>{"".join(render_card(a, "compact", depth=0) for a in opinion[:2])}</div>
          <div><h3>Investigations</h3>{"".join(render_card(a, "compact", depth=0) for a in investigations[:2])}</div>
        </div>
      </section>
      <section class="community-notices">
        <h2 class="section-title">Community Notices</h2>
        <ul>
          <li>East Millfield Neighbor Association  -  leaf blower détente talks continue.</li>
          <li>Library Scream Booth now accepts appointments through December.</li>
          <li>City crosswalk placebo buttons rated "surprisingly satisfying" in customer survey.</li>
        </ul>
      </section>
      <section class="long-archive" id="news">
        <h2 class="section-title">Archive</h2>
        {render_archive(articles, depth=0)}
      </section>
    </div>
    <aside class="home-sidebar">
      <section class="trending-box">
        <div class="tab-bar">
          <button type="button" class="tab active" data-tab="trending">Trending</button>
          <button type="button" class="tab" data-tab="mostread">Most Read</button>
          <button type="button" class="tab" data-tab="latest">Latest</button>
        </div>
        <ol class="trending-list" data-panel="trending"></ol>
        <ol class="trending-list hidden" data-panel="mostread"></ol>
        <ol class="trending-list hidden" data-panel="latest"></ol>
      </section>
      <section class="newsletter-box" id="newsletter">
        <h3>The Guess Brief</h3>
        <p>Daily absurdity. Zero refunds.</p>
        <form action="#" onsubmit="return false;">
          <input type="email" placeholder="Email address" aria-label="Email" />
          <button type="submit">Sign Up</button>
        </form>
        <p class="subscribe-cta newsletter-subscribe-note" data-feature="subscription" aria-hidden="true">Paid subscription coming soon.</p>
      </section>
      {house_ad_markup(2, home_page_key(), "page-mid")}
    </aside>
  </div>
</main>
<script type="application/json" id="articles-data">{catalog_json}</script>
"""
        + chrome_footer(0, on_homepage=True)
    )


def article_tips_cta_markup(depth: int = 2) -> str:
    return f"""
<section class="article-tips-cta" aria-label="Submit a news tip">
  <h2 class="tips-cta-heading">Have a tip?</h2>
  <p>Story ideas, local absurdity, and corrections belong in the newsroom — not in the comments section we also do not have.</p>
  <p>Email <a href="mailto:{TIPS_EMAIL}">{TIPS_EMAIL}</a> or read our <a href="{site_href("editorial-standards.html", depth)}">editorial standards</a>.</p>
</section>
"""


def article_disclaimer_markup(article: dict[str, Any]) -> str:
    if (article.get("kind") or "").strip().lower() == "real":
        return (
            '<p class="article-disclaimer-top"><strong>Partner announcement.</strong> '
            "This piece describes a real launch or collaboration; outbound links go to official partner sites.</p>"
        )
    return (
        '<p class="article-disclaimer-top"><strong>Fictional parody.</strong> '
        "This story is invented for entertainment and is not factual news reporting.</p>"
    )


def article_hero_class(article: dict[str, Any]) -> str:
    prompt = (article.get("image_prompt") or "").strip()
    if prompt.startswith("http://") or prompt.startswith("https://"):
        return "article-hero article-hero-fit-contain"
    return "article-hero article-hero-fit-cover"


def generate_article_page(article: dict[str, Any], all_articles: list[dict[str, Any]]) -> str:
    depth = 2
    in_content_ad = "" if is_small_article(article) else ad_slot_markup("inContent", "ad-slot-in-content")
    left_related, right_related = pick_related_articles(article, all_articles)
    mobile_related = left_related + [
        a for a in right_related if a["slug"] not in {x["slug"] for x in left_related}
    ]
    section_label = article.get("section") or "News"
    dateline_bit = ""
    if (article.get("dateline") or "").strip():
        dateline_bit = f" · {escape(article['dateline'])}"
    return (
        chrome_head(
            article["title"],
            depth,
            description=article["dek"],
            canonical_path=f"article/{article['slug']}/",
            body_class="page-article",
            og_image=absolute_share_url(str(article.get("hero_image") or "")),
            og_type="article",
            robots_noindex=not article.get("indexable", True),
            json_ld=article_json_ld(article),
        )
        + chrome_header(article["section"], depth, on_homepage=False)
        + f"""
<main class="page-article">
  <div class="article-layout">
    {render_related_rail(left_related, depth, f"More in {section_label}", "article-rail-left")}
    <div class="article-main">
      {render_article_breadcrumb(article, depth)}
      {header_ad_markup()}
      {article_house_ad_top(article)}
      <article class="full-article">
        <p class="story-kicker">{escape(article['section'].upper())}</p>
        <h1 class="article-title">{escape(article['title'])}</h1>
        <p class="article-dek">{escape(article['dek'])}</p>
        <p class="article-meta">By {escape(article['byline'])} · {escape(article['display_date_long'])}{dateline_bit} · {article['read_minutes']} min read</p>
        {render_article_share(article, depth)}
        {article_quick_links_markup(article)}
        <figure class="{article_hero_class(article)}">
          <img src="{escape(article['hero_image'])}" alt="" />
        </figure>
        {in_content_ad}
        <div class="article-body">
          {article['body_html']}
          {promo_footer(article)}
        </div>
        {render_author_box(article)}
        {article_tips_cta_markup(depth)}
        <div class="article-footer-notes">
          {article_disclaimer_markup(article)}
          <p class="article-satire-note">See <a href="{site_href("about.html", depth)}">About</a>, <a href="{site_href("corrections.html", depth)}">Corrections</a>, and <a href="{site_href("editorial-standards.html", depth)}">Editorial standards</a>.</p>
        </div>
        <p class="back-link"><a href="{site_href("index.html", depth)}">← Back to front page</a></p>
      </article>
      {article_house_ad_bottom(article)}
      {render_related_mobile(mobile_related, depth)}
    </div>
    {render_related_rail(right_related, depth, "Latest headlines", "article-rail-right")}
  </div>
</main>
"""
        + chrome_footer(depth, on_homepage=False)
    )


def article_catalog_entry(article: dict[str, Any]) -> dict[str, Any]:
    entry = {k: v for k, v in article.items() if k not in ("body", "body_html", "source_path", "kind")}
    entry["search_text"] = " ".join(
        [
            article.get("title") or "",
            article.get("dek") or "",
            article.get("section") or "",
            article.get("byline") or "",
            article.get("dateline") or "",
            article.get("slug", "").replace("-", " "),
            (article.get("body") or "")[:500],
        ]
    )
    return entry


def write_static_pages(catalog: list[dict[str, Any]]) -> None:
    pages = [
        (
            "about.html",
            "About",
            ABOUT_HTML,
            f"About {BRAND}  -  satirical news published by {LEGAL_NAME}. Portfolio hub: laughing-dragons.com.",
            "about.html",
        ),
        (
            "contact.html",
            "Contact",
            CONTACT_HTML,
            f"Contact {BRAND} and {LEGAL_NAME}  -  tips, corrections, and studio inquiries.",
            "contact.html",
        ),
        (
            "privacy.html",
            "Privacy Policy",
            PRIVACY_HTML,
            f"Privacy policy for {BRAND}, operated by {LEGAL_NAME}.",
            "privacy.html",
        ),
        (
            "terms.html",
            "Terms of Service",
            TERMS_HTML,
            f"Terms of service for {BRAND} satirical news.",
            "terms.html",
        ),
        (
            "editorial-standards.html",
            "Editorial Standards",
            EDITORIAL_STANDARDS_HTML,
            f"Editorial standards for {BRAND} — parody labeling, original fiction, and reader trust.",
            "editorial-standards.html",
        ),
        (
            "corrections.html",
            "Corrections",
            CORRECTIONS_HTML,
            f"How to request corrections on {BRAND}.",
            "corrections.html",
        ),
        (
            "newsroom.html",
            "Newsroom",
            NEWSROOM_HTML,
            f"Editorial team and standards at {BRAND}.",
            "newsroom.html",
        ),
        (
            "reprints.html",
            "Reprints & Permissions",
            REPRINTS_HTML,
            f"Syndication and reprint policy for {BRAND}.",
            "reprints.html",
        ),
    ]
    site_share = default_share_image(catalog)
    for name, title, body, description, canonical in pages:
        path = SITE / name
        show_ads = name not in {"privacy.html", "terms.html", "editorial-standards.html", "corrections.html"}
        page_slug = name.replace(".html", "")
        footer_promo = (
            house_ad_markup(0, page_slug, "page-bottom") if show_ads else ""
        )
        path.write_text(
            chrome_head(
                title,
                description=description,
                canonical_path=canonical,
                body_class="page-static",
                og_image=site_share,
                include_adsense_script=show_ads,
            )
            + chrome_header(on_homepage=False, show_ads=show_ads)
            + f"<main class='page-static'>{header_ad_markup(show_ads)}<h1>{escape(title)}</h1>{body}{footer_promo}</main>"
            + chrome_footer(on_homepage=False, show_ads=show_ads),
            encoding="utf-8",
        )
    catalog_json = json.dumps(catalog, ensure_ascii=False)
    search_path = SITE / "search.html"
    search_path.write_text(
        chrome_head(
            "Search",
            description=f"Search the {BRAND} archive of satirical news stories.",
            canonical_path="search.html",
            og_image=site_share,
            include_adsense_script=False,
        )
        + chrome_header(on_homepage=False, show_ads=False)
        + """
<main class="page-search">
  <header class="search-page-header">
    <h1>Search</h1>
    <p class="search-page-lede">Find stories across The Associated Guess archive.</p>
  </header>
  <div id="search-status" class="search-status" role="status" aria-live="polite"></div>
  <ol id="search-results" class="search-results"></ol>
</main>
"""
        + f'<script type="application/json" id="articles-data">{catalog_json}</script>\n'
        + chrome_footer(on_homepage=False, show_ads=False),
        encoding="utf-8",
    )


def write_section_pages(articles: list[dict[str, Any]]) -> None:
    section_dir = SITE / "section"
    section_dir.mkdir(parents=True, exist_ok=True)
    for section in SECTIONS:
        slug = section_slug(section)
        sec_articles = [a for a in public_articles(articles) if a.get("section") == section]
        intro = SECTION_INTROS.get(section, "")
        cards = "".join(render_card(a, "medium", depth=1) for a in sec_articles[:24])
        archive_rows = []
        for a in sec_articles[24:]:
            url = article_href(a["slug"], depth=1)
            archive_rows.append(
                f'<li><a href="{url}">{escape(a["title"])}</a> '
                f'<span class="archive-meta">{escape(a["display_date_long"])}</span></li>'
            )
        archive_html = ""
        if archive_rows:
            archive_html = (
                f'<section class="section-archive-more"><h2>Earlier in {escape(section)}</h2>'
                f'<ul>{"".join(archive_rows)}</ul></section>'
            )
        body = f"""
<p class="section-page-intro">{escape(intro)}</p>
<p class="section-page-count"><strong>{len(sec_articles)}</strong> stories in this section.</p>
<div class="card-grid section-page-grid">{cards or "<p>No stories filed in this section yet.</p>"}</div>
{archive_html}
"""
        path = section_dir / f"{slug}.html"
        section_share = absolute_share_url(
            str(sec_articles[0].get("hero_image") or "") if sec_articles else ""
        ) or default_share_image(articles)
        path.write_text(
            chrome_head(
                section,
                depth=1,
                description=f"{section} coverage from {BRAND} — original parody news.",
                canonical_path=f"section/{slug}.html",
                body_class="page-section",
                og_image=section_share,
            )
            + chrome_header(section, depth=1, on_homepage=False)
            + f"<main class='page-section'>{header_ad_markup()}<h1>{escape(section)}</h1>{body}</main>"
            + chrome_footer(depth=1, on_homepage=False),
            encoding="utf-8",
        )


def write_rss_feed(articles: list[dict[str, Any]]) -> None:
    indexable = [a for a in articles if a.get("indexable")]
    indexable.sort(key=lambda a: a.get("display_date") or "", reverse=True)
    items_xml: list[str] = []
    for article in indexable[:30]:
        slug = article.get("slug") or ""
        link = f"https://{DOMAIN}/article/{slug}/"
        pub = article.get("display_date") or ""
        desc = escape(article.get("dek") or "")
        title = escape(article.get("title") or "")
        items_xml.append(
            f"    <item>\n"
            f"      <title>{title}</title>\n"
            f"      <link>{link}</link>\n"
            f"      <guid isPermaLink=\"true\">{link}</guid>\n"
            f"      <pubDate>{pub}</pubDate>\n"
            f"      <description>{desc}</description>\n"
            f"    </item>"
        )
    updated = datetime.now(UTC).strftime("%a, %d %b %Y %H:%M:%S +0000")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n'
        "  <channel>\n"
        f"    <title>{escape(BRAND)}</title>\n"
        f"    <link>https://{DOMAIN}/</link>\n"
        f"    <description>Original parody news from {escape(BRAND)}.</description>\n"
        f"    <lastBuildDate>{updated}</lastBuildDate>\n"
        f"    <managingEditor>{CONTACT_EMAIL} ({BRAND})</managingEditor>\n"
        + "\n".join(items_xml)
        + "\n  </channel>\n</rss>\n"
    )
    (SITE / "feed.xml").write_text(xml, encoding="utf-8")


def write_robots_txt() -> None:
    (SITE / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: https://{DOMAIN}/sitemap.xml\n",
        encoding="utf-8",
    )


def write_sitemap(articles: list[dict[str, Any]]) -> None:
    urls = [
        f"https://{DOMAIN}/",
        f"https://{DOMAIN}/about.html",
        f"https://{DOMAIN}/contact.html",
        f"https://{DOMAIN}/editorial-standards.html",
        f"https://{DOMAIN}/corrections.html",
        f"https://{DOMAIN}/newsroom.html",
        f"https://{DOMAIN}/reprints.html",
        f"https://{DOMAIN}/privacy.html",
        f"https://{DOMAIN}/terms.html",
        f"https://{DOMAIN}/search.html",
        f"https://{DOMAIN}/feed.xml",
    ]
    for section in SECTIONS:
        urls.append(f"https://{DOMAIN}/section/{section_slug(section)}.html")
    for article in articles:
        if not article.get("indexable", True):
            continue
        urls.append(f"https://{DOMAIN}/article/{article['slug']}/")
    body = '<?xml version="1.0" encoding="UTF-8"?>\n'
    body += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for url in urls:
        body += f"  <url><loc>{escape(url)}</loc></url>\n"
    body += "</urlset>\n"
    (SITE / "sitemap.xml").write_text(body, encoding="utf-8")


def archive_used(ingested: list[dict[str, Any]]) -> int:
    STORIES_USED.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, str]] = []
    if MANIFEST_PATH.exists():
        try:
            manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            manifest = []
    moved = 0
    now = datetime.now(UTC).isoformat()
    for article in ingested:
        src = Path(article["source_path"])
        if STORIES_USED in src.parents or not src.exists():
            continue
        if not DATE_FOLDER_RE.match(src.parent.name):
            continue
        dest = STORIES_USED / src.name
        if dest.exists():
            continue
        shutil.move(str(src), str(dest))
        manifest.append(
            {
                "id": article["id"],
                "filename": src.name,
                "from": str(src),
                "archived_at": now,
            }
        )
        article["source_path"] = str(dest)
        moved += 1
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return moved


def build_site(
    archive: bool = False,
    publish_one: bool = False,
    publish_path: Path | None = None,
) -> dict[str, Any]:
    published_one: dict[str, Any] | None = None
    if publish_one:
        if publish_path is not None:
            published_one = publish_one_from_path(publish_path, source_queue="backlog-pick")
        else:
            published_one = publish_one_pending()
    paths = collect_vault_paths()
    ingested: list[dict[str, Any]] = []
    for path in paths:
        article = ingest_article(path)
        if article:
            ingested.append(article)
    assign_display_dates(ingested)
    for a in ingested:
        a.pop("_num_id", None)

    (SITE / "data").mkdir(parents=True, exist_ok=True)
    (SITE / "article").mkdir(parents=True, exist_ok=True)
    catalog = [article_catalog_entry(a) for a in ingested]
    (SITE / "data" / "articles.json").write_text(
        json.dumps({"brand": BRAND, "articles": catalog}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (SITE / "index.html").write_text(generate_index(ingested), encoding="utf-8")
    (SITE / "CNAME").write_text(f"{DOMAIN}\n", encoding="utf-8")
    write_static_pages(catalog)
    write_section_pages(ingested)
    write_rss_feed(ingested)
    write_robots_txt()
    write_sitemap(ingested)
    for article in ingested:
        adir = SITE / "article" / article["slug"]
        adir.mkdir(parents=True, exist_ok=True)
        (adir / "index.html").write_text(generate_article_page(article, ingested), encoding="utf-8")

    write_article_redirects()
    active_slugs = {a["slug"] for a in ingested}
    preserve_slugs = active_slugs | set(ARTICLE_REDIRECTS.keys())
    article_root = SITE / "article"
    if article_root.is_dir():
        for child in article_root.iterdir():
            if child.is_dir() and child.name not in preserve_slugs:
                shutil.rmtree(child)

    moved = 0
    if archive:
        moved = archive_used(ingested)

    return {
        "articles": len(ingested),
        "archived": moved,
        "paths_scanned": len(paths),
        "published_one": published_one,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build The Associated Guess site from vault")
    parser.add_argument("--archive-used", action="store_true", help="Bulk-move all date-folder files to Stories-Used (legacy)")
    parser.add_argument(
        "--publish-one",
        action="store_true",
        help="Publish one pending vault draft with today's live ET date (ON004 default)",
    )
    parser.add_argument(
        "--publish-path",
        type=Path,
        default=None,
        help="Publish this exact vault .md (used after backlog headline pick)",
    )
    args = parser.parse_args()
    if args.archive_used and args.publish_one:
        parser.error("Use --publish-one OR --archive-used, not both")
    if args.publish_path and not args.publish_one:
        parser.error("--publish-path requires --publish-one")
    result = build_site(
        archive=args.archive_used,
        publish_one=args.publish_one,
        publish_path=args.publish_path,
    )
    if not args.archive_used:
        try:
            from integrations.tag_facebook_after_publish import queue_tag_facebook_after_site_build

            result["tag_facebook_pipeline"] = queue_tag_facebook_after_site_build(
                published_one=result.get("published_one"),
            )
        except Exception as exc:  # noqa: BLE001
            result["tag_facebook_pipeline_error"] = str(exc)[:300]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
