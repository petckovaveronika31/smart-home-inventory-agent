import httpx
import pytest

from app import llm_api


@pytest.fixture
def api_settings(monkeypatch):
    monkeypatch.setenv("YANDEX_API_KEY", "test-key")
    monkeypatch.setenv("YANDEX_FOLDER_ID", "test-folder")
    monkeypatch.setenv("YANDEX_MODEL", "yandexgpt-5.1")


def test_get_chat_response_success(monkeypatch, api_settings):
    def mock_post(url, headers, json, timeout):
        assert url == llm_api.API_URL
        assert headers["Authorization"] == "Api-Key test-key"
        assert headers["OpenAI-Project"] == "test-folder"
        assert json["model"] == "gpt://test-folder/yandexgpt-5.1"
        assert timeout == llm_api.TIMEOUT

        return httpx.Response(
            200,
            request=httpx.Request("POST", llm_api.API_URL),
            json={"choices": [{"message": {"content": "Привет!"}}]},
        )

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    result = llm_api.get_chat_response([{"role": "user", "content": "Привет"}])

    assert result == "Привет!"


def test_missing_api_key(monkeypatch):
    monkeypatch.delenv("YANDEX_API_KEY", raising=False)
    monkeypatch.setenv("YANDEX_FOLDER_ID", "test-folder")

    with pytest.raises(ValueError):
        llm_api.get_chat_response([])


def test_api_timeout(monkeypatch, api_settings):
    def mock_post(*args, **kwargs):
        raise httpx.TimeoutException("Timeout")

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="время ожидания"):
        llm_api.get_chat_response([])


def test_http_error(monkeypatch, api_settings):
    def mock_post(*args, **kwargs):
        return httpx.Response(
            401,
            request=httpx.Request("POST", llm_api.API_URL),
        )

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="HTTP 401"):
        llm_api.get_chat_response([])


def test_empty_response(monkeypatch, api_settings):
    def mock_post(*args, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", llm_api.API_URL),
            json={"choices": [{"message": {"content": "  "}}]},
        )

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="пустой ответ"):
        llm_api.get_chat_response([])


def test_connection_error(monkeypatch, api_settings):
    def mock_post(*args, **kwargs):
        request = httpx.Request("POST", llm_api.API_URL)
        raise httpx.ConnectError("Connection failed", request=request)

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="подключения"):
        llm_api.get_chat_response([])


def test_invalid_json(monkeypatch, api_settings):
    def mock_post(*args, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", llm_api.API_URL),
            content=b"invalid json",
        )

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="некорректный JSON"):
        llm_api.get_chat_response([])


def test_missing_message_content(monkeypatch, api_settings):
    def mock_post(*args, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", llm_api.API_URL),
            json={"unexpected": "data"},
        )

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="отсутствует текст"):
        llm_api.get_chat_response([])
