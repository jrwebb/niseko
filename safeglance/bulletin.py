"""Fetch and parse bulletins from niseko.nadare.info.

The home page lists the latest posts in full, newest first. Each post holds a
Japanese section followed by an English one, so we keep both: the English text
feeds the keyword rules and the full text feeds the LLM.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup

BULLETIN_URL = "https://niseko.nadare.info/"
USER_AGENT = "Mozilla/5.0 (compatible; NisekoSafeGlance/1.0; personal safety app)"

_JAPANESE = re.compile(r"[\u3000-\u303F\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF\uFF00-\uFFEF]+")
_BOILERPLATE = re.compile(
    r"(not to guarantee the safety|Source\s*[:：]?\s*JMA|jma\.go\.jp|^Niseko Avalanche Institute$"
    r"|^Niseko Avalanche Info(rmation)?\s*No\.?\s*\d+$|^\w+day \d{1,2}/\d{1,2}/\d{4}$)",
    re.I,
)


@dataclass
class Bulletin:
    number: int | None
    date: str  # YYYY-MM-DD in JST, from the post's own timestamp
    published_at: str  # ISO timestamp with +09:00
    url: str
    title: str
    english_text: str
    full_text: str


def fetch_home_html(url: str = BULLETIN_URL) -> str:
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
    resp.raise_for_status()
    resp.encoding = "utf-8"
    return resp.text


def _ascii_ratio(text: str) -> float:
    return sum(c.isascii() for c in text) / max(1, len(text))


def _english_from_paragraphs(paragraphs: list[str]) -> str:
    keep = []
    for para in paragraphs:
        if _ascii_ratio(para) < 0.6:
            continue  # Japanese paragraph
        cleaned = re.sub(r"\s+", " ", _JAPANESE.sub(" ", para)).strip(" ()")
        if not cleaned or _BOILERPLATE.search(cleaned):
            continue
        keep.append(cleaned)
    return "\n".join(keep)


def parse_posts(html: str) -> list[Bulletin]:
    """Return every bulletin on the page, newest first."""
    soup = BeautifulSoup(html, "html.parser")
    posts = soup.select(".wp-block-post") or soup.find_all("article")
    bulletins = []
    for post in posts:
        title_el = post.select_one(".wp-block-post-title a, .entry-title a, h2 a")
        time_el = post.select_one("time[datetime]")
        content = post.select_one(".entry-content") or post
        if not title_el or not time_el:
            continue
        title = title_el.get_text(" ", strip=True)
        published_at = time_el["datetime"]
        num = re.search(r"No\.?\s*(\d+)", title)
        paragraphs = [
            line.strip()
            for p in content.find_all("p")
            for line in p.get_text("\n", strip=True).split("\n")
            if line.strip()
        ]
        bulletins.append(
            Bulletin(
                number=int(num.group(1)) if num else None,
                date=published_at[:10],
                published_at=published_at,
                url=title_el.get("href", BULLETIN_URL),
                title=title,
                english_text=_english_from_paragraphs(paragraphs),
                full_text="\n".join(p for p in paragraphs if p)[:12000],
            )
        )
    return bulletins


def fetch_latest() -> Bulletin | None:
    posts = parse_posts(fetch_home_html())
    return posts[0] if posts else None
