"""个股新闻解析单测（离线）+ 联网冒烟。"""
import pytest

from usdata import news as nw


def _search():
    return {"news": [
        {"title": "Apple announces record quarter", "publisher": "Reuters",
         "providerPublishTime": 1723680000,
         "link": "https://example.com/a", "type": "STORY"},
        {"title": "Analyst raises AAPL target", "publisher": "Barron's",
         "providerPublishTime": 1723593600,
         "link": "https://example.com/b", "type": "STORY"},
    ], "quotes": [{"symbol": "AAPL"}]}


def test_parse_search_news_maps_fields():
    rows = nw.parse_search_news(_search(), 10)
    assert len(rows) == 2
    assert rows[0]["title"] == "Apple announces record quarter"
    assert rows[0]["publisher"] == "Reuters"
    assert rows[0]["link"] == "https://example.com/a"
    # 时间戳按 UTC 转可读串，与数据层其余部分口径一致
    assert rows[0]["time"].startswith("2024-") or rows[0]["time"].startswith("2025-")


def test_parse_search_news_respects_limit():
    assert len(nw.parse_search_news(_search(), 1)) == 1


def test_parse_search_news_skips_entries_without_title():
    raw = _search()
    raw["news"].append({"publisher": "X", "link": "https://example.com/c"})
    assert len(nw.parse_search_news(raw, 10)) == 2


def test_parse_search_news_empty():
    assert nw.parse_search_news({}, 10) == []
    assert nw.parse_search_news({"news": []}, 10) == []


def test_parse_search_news_tolerates_missing_timestamp():
    raw = {"news": [{"title": "T", "publisher": "P", "link": "L"}]}
    rows = nw.parse_search_news(raw, 10)
    assert rows[0]["time"] is None


@pytest.mark.live
def test_news_live():
    rows = nw.news("AAPL", 5)
    assert len(rows) >= 1
    assert all(r["title"] for r in rows)
