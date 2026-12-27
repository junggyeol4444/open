"""155: '방송 끝나면 불 꺼줘'가 방송 끄기로 가지 않음, '방송 중에 조용히 해', 위키백과 검색이 빈 답이면 한 번만 다시."""
from jarvis.mind.understand import rule_understand as r


def test_stream_conditions_not_now():
    for t in ("방송 끝나고 클립 정리해", "방송 끝나면 불 꺼줘", "방송 끝나고 컴퓨터 꺼줘", "방송 시작하면 디스코드에 알려줘", "방송 켜면 불 켜줘",
              "방송 중에 조용히 해", "방송할 때는 말 걸지 마"):
        assert r(t)["intent"] == "notyet", t
    assert r("방송 끝내")["args"]["op"] == "stop_stream"
    assert r("방송 끝났어?")["args"]["op"] == "status"
    assert r("방송 켜줘")["args"]["op"] == "start_stream"


def test_wiki_retry_once(cfg, monkeypatch):
    import jarvis.parts.web as web

    calls = []

    def fake(url, params=None, timeout=10.0):
        calls.append(1)
        if len(calls) == 1:
            return {"batchcomplete": ""}
        return {"query": {"search": [{"title": "아이언맨", "snippet": "<b>아이언</b>맨"}]}}

    monkeypatch.setattr(web, "get_json", fake)
    res = web.WikipediaSearch(cfg).call(query="아이언맨", k=3)
    assert len(calls) == 2 and res[0]["title"] == "아이언맨" and res[0]["snippet"] == "아이언맨"
    calls.clear()
    monkeypatch.setattr(web, "get_json", lambda url, params=None, timeout=10.0: calls.append(1) or {"error": {"info": "x"}})
    try:
        web.WikipediaSearch(cfg).call(query="a", k=3)
        assert False
    except Exception as e:
        assert "위키백과" in str(e) and len(calls) == 2
