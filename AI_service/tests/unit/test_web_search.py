"""search_web core (spec 2026-11-20-web-search §2, §4.1, §4.2): domain filter, query screen, entries, Tavily client."""

import json

import httpx
import pytest
import respx

from app.config import Settings
from app.infrastructure.web_search.tavily import TavilySearch
from app.modules.tax_qa.application.ports import WebHit
from app.modules.tax_qa.workflows.web_tools import (
    NO_WEB_RESULT,
    allowed_host,
    document_numbers,
    format_web,
    screen_query,
    suggestions,
    web_entries,
    web_sources,
    with_corpus,
)
from app.shared.errors import WebSearchError

DOMAINS = ["vbpl.vn", "chinhphu.vn", "gdt.gov.vn", "thuvienphapluat.vn"]
SECONDARY = ["thuvienphapluat.vn"]


@pytest.mark.parametrize("url,domain", [
    ("https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=1", "vbpl.vn"),
    ("http://congbao.chinhphu.vn/van-ban/1", "chinhphu.vn"),
    ("https://VBPL.VN./x", "vbpl.vn"),
    ("https://thuvienphapluat.vn:443/van-ban/x.aspx", "thuvienphapluat.vn"),
])
def test_a_host_equal_to_or_under_an_allowed_domain_passes(url, domain):
    assert allowed_host(url, DOMAINS) == domain


@pytest.mark.parametrize("url", [
    "https://vbpl.vn.evil.com/x",      # the allowed name as a label of another host
    "https://fakevbpl.vn/x",           # the allowed name as a suffix of a label
    "https://vbpl.vn@evil.com/x",      # userinfo: the host is evil.com
    "ftp://vbpl.vn/x",                 # another scheme
    "javascript:alert(1)",
    "vbpl.vn/x",                       # no scheme
    "https://[::1/x",                  # broken URL
    "",
    "https://luatvietnam.vn/x",        # a real site not on this list
])
def test_any_other_host_scheme_or_broken_url_is_dropped(url):
    assert allowed_host(url, DOMAINS) is None


def test_an_empty_domain_list_lets_nothing_through():
    assert allowed_host("https://vbpl.vn/x", []) is None
    assert allowed_host("https://vbpl.vn/x", ["", "  "]) is None


@pytest.mark.parametrize("query", [
    "mã số thuế 0101234567 có phải nộp không",
    "doanh thu 1.500.000.000 đồng chịu thuế gì",
    "gửi ke.toan@congty.vn",
    "thuế GTGT SKU-NUOC-01",
])
def test_a_query_with_company_data_is_refused(query):
    assert screen_query(query, ["SKU-NUOC-01"]) is not None


@pytest.mark.parametrize("query", [
    "Nghị định 181/2025/NĐ-CP hướng dẫn thuế GTGT",
    "thông tư hướng dẫn hóa đơn điện tử 2025",
    "5522/CT-CS",
])
def test_a_query_about_the_law_passes(query):
    assert screen_query(query, ["SKU-NUOC-01", "", "ab"]) is None


HITS = [
    WebHit("Nghị định 320/2025/NĐ-CP quy định chi tiết Luật Thuế TNDN", "https://vbpl.vn/a", "x " * 600),
    WebHit("Bài quảng cáo", "https://vbpl.vn.evil.com/b", "Nghị định 999/2099/NĐ-CP"),
    WebHit("Thông tư 20/2026/TT-BTC", "https://thuvienphapluat.vn/c",
           "sửa đổi Thông tư 80/2021/TT-BTC; ngày 20/11/2026"),
    WebHit("Trùng", "https://vbpl.vn/a", ""),
]


def test_entries_keep_only_allowed_hosts_with_labels_numbers_and_short_snippets():
    entries, dropped = web_entries(HITS, 3, DOMAINS, SECONDARY, 400)
    assert dropped == 1
    assert [e["label"] for e in entries] == ["W3", "W4"]  # the repeated URL is skipped
    assert entries[0]["documents"] == ["320/2025/NĐ-CP"] and entries[0]["kind"] == "official"
    assert len(entries[0]["snippet"]) == 400 and "  " not in entries[0]["snippet"]
    assert entries[1]["documents"] == ["20/2026/TT-BTC", "80/2021/TT-BTC"]  # a date is not a document number
    assert entries[1]["kind"] == "secondary" and entries[1]["domain"] == "thuvienphapluat.vn"


def test_the_tool_result_marks_the_corpus_and_warns_it_is_no_source():
    entries = with_corpus(web_entries(HITS, 1, DOMAINS, SECONDARY, 50)[0], {"80/2021/TT-BTC"})
    text = format_web(entries)
    assert text.startswith("Kết quả web") and "không đưa nhãn [W#] vào evidence" in text
    assert "320/2025/NĐ-CP (chưa có trong kho)" in text and "80/2021/TT-BTC (có trong kho)" in text
    assert format_web([]) == NO_WEB_RESULT
    shown = web_sources(entries)
    assert "snippet" not in shown[0] and shown[1]["documents"][1] == {"number": "80/2021/TT-BTC", "in_corpus": True}


def test_suggestions_list_each_missing_number_once_preferring_the_official_page():
    hits = [WebHit("Thông tư 20/2026/TT-BTC", "https://thuvienphapluat.vn/c", ""),
            WebHit("Thông tư 20/2026/TT-BTC", "https://vbpl.vn/d", "")]
    rows = suggestions(with_corpus(web_entries(hits, 1, DOMAINS, SECONDARY, 50)[0], set()))
    assert rows == [{"document_number": "20/2026/TT-BTC", "title": "Thông tư 20/2026/TT-BTC",
                     "url": "https://vbpl.vn/d", "domain": "vbpl.vn", "kind": "official"}]
    assert suggestions(with_corpus(web_entries(hits, 1, DOMAINS, SECONDARY, 50)[0], {"20/2026/TT-BTC"})) == []


def test_web_search_is_off_by_default():
    settings = Settings(_env_file=None)
    assert settings.web_search_domains == [] and settings.tavily_api_key is None
    assert settings.web_search_max_calls_per_turn == 1 and settings.web_search_snippet_chars == 400


@respx.mock
async def test_tavily_sends_the_domains_and_reads_the_results():
    route = respx.post("https://api.tavily.com/search").mock(return_value=httpx.Response(200, json={"results": [
        {"title": "A", "url": "https://vbpl.vn/a", "content": "c", "score": 0.9}, {"title": "no url"}]}))
    hits = await TavilySearch("key-1").search("thuế GTGT", ["vbpl.vn"], 5, 6.0)
    assert hits == [WebHit("A", "https://vbpl.vn/a", "c")]
    sent = json.loads(route.calls[0].request.content)
    assert sent["include_domains"] == ["vbpl.vn"] and sent["max_results"] == 5 and sent["search_depth"] == "basic"
    assert route.calls[0].request.headers["Authorization"] == "Bearer key-1"


@respx.mock
@pytest.mark.parametrize("reply", [httpx.Response(500), httpx.Response(200, text="not json"),
                                   httpx.Response(200, json={"answer": "x"}), httpx.ConnectTimeout("slow")])
async def test_tavily_failures_raise_web_search_error(reply):
    route = respx.post("https://api.tavily.com/search")
    route.mock(side_effect=reply) if isinstance(reply, Exception) else route.mock(return_value=reply)
    with pytest.raises(WebSearchError):
        await TavilySearch("key-1").search("q", ["vbpl.vn"], 5, 6.0)


def test_a_year_glued_to_the_issuer_code_is_cut_off():
    # live 22/11 (WEB_SEARCH_20261122 gaps_probe): a gdt.gov.vn snippet read "...số 66/2025/QH152025..."
    assert document_numbers("Luật Thuế tiêu thụ đặc biệt số 66/2025/QH152025 có hiệu lực") == ["66/2025/QH15"]


def test_a_form_number_is_not_a_document():
    # live 22/11: "Mẫu số 04/NTNN: Tờ khai quyết toán thuế nhà thầu" became a corpus suggestion
    assert document_numbers("Mẫu số 04/NTNN: Tờ khai quyết toán thuế nhà thầu nước ngoài") == []
    assert document_numbers("kê khai theo mẫu 01/GTGT và mẫu số 05/QTT-TNCN") == []
    assert document_numbers("thông báo theo Mẫu 04/SS") == []


def test_letters_and_decisions_without_a_year_still_count():
    text = "Công văn 3454/CTHN-TTHT, Quyết định 3389/QĐ-BTC, văn bản hợp nhất 114/VBHN-VPQH, Nghị quyết 204/2025/QH15"
    assert document_numbers(text) == ["3454/CTHN-TTHT", "3389/QĐ-BTC", "114/VBHN-VPQH", "204/2025/QH15"]


def test_a_number_cut_from_a_longer_one_is_not_a_document():
    # live 23/11 (PROVINCIAL_WEB_20261123): a page title "Số: ©4 /2026/NQ-HĐND" became the suggestion "2026/NQ-HĐND"
    assert document_numbers("HỘI ĐỒNG NHÂN DÂN TỈNH VĨNH LONG - Số: ©4 /2026/NQ-HĐND") == []
    assert document_numbers("Nghị quyết số 04/2026/NQ-HĐND") == ["04/2026/NQ-HĐND"]


def test_a_local_document_is_a_source_but_never_a_corpus_suggestion():
    # live 23/11: provincial resolutions found for a fee the province sets were suggested for the national corpus
    hits = [WebHit("Nghị quyết 12/2026/NQ-HĐND Hải Phòng lệ phí đăng ký kinh doanh", "https://vbpl.vn/e", ""),
            WebHit("Quyết định 05/2026/QĐ-UBND và Thông tư 85/2019/TT-BTC", "https://vbpl.vn/f", "")]
    entries = with_corpus(web_entries(hits, 1, DOMAINS, SECONDARY, 50)[0], set())
    assert [d["number"] for e in entries for d in e["documents"]] == ["12/2026/NQ-HĐND", "05/2026/QĐ-UBND",
                                                                     "85/2019/TT-BTC"]
    assert [r["document_number"] for r in suggestions(entries)] == ["85/2019/TT-BTC"]
