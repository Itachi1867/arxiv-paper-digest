import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from digest import parse_feed, render, select  # noqa: E402

FEED = (Path(__file__).parent / "fixtures" / "sample_feed.xml").read_text()
KW = {"text-to-sql": 5, "lora": 4, "cascade": 3, "fine-tuning": 1}
SINCE = dt.datetime(2026, 12, 13, tzinfo=dt.timezone.utc)


def test_parse_feed_cleans_whitespace_and_ids():
    papers = parse_feed(FEED)
    assert len(papers) == 3
    assert papers[0].title == "Routed LoRA Adapters for Text-to-SQL"
    assert papers[0].arxiv_id == "2612.00001v1"
    assert papers[0].authors == ["A. One", "B. Two"]


def test_title_hits_score_double_and_rank_first():
    top = select(parse_feed(FEED), KW, SINCE, top=10, min_score=0)
    assert top[0].arxiv_id == "2612.00001v1"
    # text-to-sql (5*2) + lora (4*2) + cascade (3) + fine-tuning (1) = 22
    assert top[0].score == 22
    assert top[1].score == 1  # only "fine-tuning" in abstract


def test_old_papers_and_weak_matches_are_dropped():
    top = select(parse_feed(FEED), KW, SINCE, top=10, min_score=2)
    assert [p.arxiv_id for p in top] == ["2612.00001v1"]


def test_render_has_header_and_links():
    top = select(parse_feed(FEED), KW, SINCE, top=10, min_score=2)
    md = render(top, dt.date(2026, 12, 14), scanned=3)
    assert md.startswith("# arXiv digest — 2026-12-14")
    assert "(http://arxiv.org/abs/2612.00001v1)" in md
    assert "1 relevant papers out of 3 scanned." in md
