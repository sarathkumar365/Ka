import httpx

from server.agent.local_detect import LocalServer, detect_local

OLLAMA = "http://localhost:11434/v1"


def fake_get(answers):  # url -> json body; anything else is a refused connection
    def get(url):
        if url not in answers:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json=answers[url], request=httpx.Request("GET", url))

    return get


def test_finds_ollama_models():
    get = fake_get({f"{OLLAMA}/models": {"data": [{"id": "qwen3:8b"}]}})
    assert detect_local(get=get) == [LocalServer("ollama", OLLAMA, ("qwen3:8b",))]


def test_bad_reply_is_skipped():
    for body in ("<html>", '{"data": "nope"}', "[1]", '{"data": [{}]}'):

        def get(url, body=body):
            return httpx.Response(200, text=body, request=httpx.Request("GET", url))

        assert detect_local(get=get) == []


def test_skips_own_port():
    calls = []

    def get(url):
        calls.append(url)
        raise httpx.ConnectError("down")

    detect_local(skip_port=8080, get=get)
    assert calls and not any(":8080" in u for u in calls)
