"""arXiv Paper Digest.

Every day: fetch the newest arXiv papers from chosen categories, score them
against weighted keywords, and write a ranked Markdown digest to digests/.
Optionally push the top hits to ntfy.sh. Runs on a GitHub Actions cron, so it
needs no server.

Usage:
  python digest.py                      # uses config.toml
  python digest.py --hours 48 --top 15  # override window / size
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import requests

ATOM = "{http://www.w3.org/2005/Atom}"
API_URL = "https://export.arxiv.org/api/query"
ROOT = Path(__file__).resolve().parent


@dataclass
class Paper:
    arxiv_id: str
    title: str
    summary: str
    authors: list[str]
    published: dt.datetime
    link: str
    categories: list[str]
    score: float = 0.0
    hits: tuple[str, ...] = ()


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def parse_feed(xml_text: str) -> list[Paper]:
    root = ET.fromstring(xml_text)
    papers = []
    for e in root.findall(f"{ATOM}entry"):
        raw_id = e.findtext(f"{ATOM}id", "")
        papers.append(
            Paper(
                arxiv_id=raw_id.rsplit("/abs/", 1)[-1],
                title=clean(e.findtext(f"{ATOM}title", "")),
                summary=clean(e.findtext(f"{ATOM}summary", "")),
                authors=[clean(a.findtext(f"{ATOM}name", "")) for a in e.findall(f"{ATOM}author")],
                published=dt.datetime.fromisoformat(
                    e.findtext(f"{ATOM}published", "").replace("Z", "+00:00")
                ),
                link=raw_id,
                categories=[c.get("term", "") for c in e.findall(f"{ATOM}category")],
            )
        )
    return papers


def score(paper: Paper, keywords: dict[str, float]) -> Paper:
    """Title matches count double, abstract matches count once."""
    title, abstract = paper.title.lower(), paper.summary.lower()
    total, hits = 0.0, []
    for kw, weight in keywords.items():
        k = kw.lower()
        in_title, in_abs = k in title, k in abstract
        if in_title or in_abs:
            total += weight * (2 if in_title else 1)
            hits.append(kw)
    paper.score, paper.hits = total, tuple(hits)
    return paper


def select(papers: list[Paper], keywords: dict[str, float], since: dt.datetime,
           top: int, min_score: float) -> list[Paper]:
    seen, ranked = set(), []
    for p in papers:
        if p.published < since or p.arxiv_id in seen:
            continue
        seen.add(p.arxiv_id)
        score(p, keywords)
        if p.score >= min_score:
            ranked.append(p)
    ranked.sort(key=lambda p: (-p.score, -p.published.timestamp()))
    return ranked[:top]


def render(papers: list[Paper], day: dt.date, scanned: int) -> str:
    lines = [f"# arXiv digest — {day.isoformat()}", "",
             f"{len(papers)} relevant papers out of {scanned} scanned.", ""]
    for i, p in enumerate(papers, 1):
        authors = ", ".join(p.authors[:3]) + (" et al." if len(p.authors) > 3 else "")
        lines += [
            f"## {i}. [{p.title}]({p.link})",
            f"*{authors}* · score {p.score:g} · matched: {', '.join(p.hits)}",
            "",
            (p.summary[:400] + "…") if len(p.summary) > 400 else p.summary,
            "",
        ]
    return "\n".join(lines)


def fetch(categories: list[str], max_results: int) -> str:
    query = " OR ".join(f"cat:{c}" for c in categories)
    resp = requests.get(
        API_URL,
        params={"search_query": query, "sortBy": "submittedDate",
                "sortOrder": "descending", "max_results": max_results},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.text


def push_ntfy(topic: str, papers: list[Paper], day: dt.date) -> None:
    body = "\n".join(f"• {p.title}" for p in papers[:5]) or "No matching papers today."
    requests.post(f"https://ntfy.sh/{topic}", data=body.encode(),
                  headers={"Title": f"arXiv digest {day}", "Tags": "books"}, timeout=15)


def main() -> None:
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=int, default=cfg.get("hours", 36))
    ap.add_argument("--top", type=int, default=cfg.get("top", 10))
    args = ap.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    papers = parse_feed(fetch(cfg["categories"], cfg.get("max_results", 300)))
    chosen = select(papers, cfg["keywords"], now - dt.timedelta(hours=args.hours),
                    args.top, cfg.get("min_score", 1.0))

    out = ROOT / "digests" / f"{now.date().isoformat()}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(render(chosen, now.date(), len(papers)), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} with {len(chosen)} papers")

    topic = os.environ.get("NTFY_TOPIC")
    if topic:
        push_ntfy(topic, chosen, now.date())


if __name__ == "__main__":
    main()
