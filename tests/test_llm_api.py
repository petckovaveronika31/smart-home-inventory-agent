"""Автоматические тесты API языковой модели и истории диалога."""

import httpx
import pytest

from app import llm_api
from app.chat import SYSTEM_PROMPT, ChatSession


@pytest.fixture
def api_settings(monkeypatch):
    """Устанавливает тестовые настройки без настоящего API-ключа."""
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.org/ai/v1/")
    monkeypatch.setenv("LLM_MODEL", "@cf/test")


def test_get_chat_response_success(monkeypatch, api_settings):
    """Проверяет параметры запроса и извлечение текста ответа."""

    def mock_post(url, headers, json, timeout):
        assert url == "https://example.org/ai/v1/chat/completions"
        assert headers["Authorization"] == "Bearer test-key"
        assert json["model"] == "@cf/test"
        assert json["messages"] == [{"role": "user", "content": "Привет"}]
        assert timeout == 30

        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": " Привет! "}}]},
        )

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    result = llm_api.get_chat_response([{"role": "user", "content": "Привет"}])

    assert result == "Привет!"


@pytest.mark.parametrize(
    "name",
    ["LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"],
)
def test_missing_settings(monkeypatch, api_settings, name):
    """Проверяет отсутствие обязательных настроек."""
    monkeypatch.delenv(name)

    with pytest.raises(ValueError, match=name):
        llm_api.get_chat_response([])


def test_api_timeout(monkeypatch, api_settings):
    """Проверяет превышение времени ожидания."""

    def mock_post(*args, **kwargs):
        raise httpx.TimeoutException("Timeout")

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="время ожидания"):
        llm_api.get_chat_response([])


def test_http_error(monkeypatch, api_settings):
    """Проверяет обработку ошибочного HTTP-статуса."""

    def mock_post(url, **kwargs):
        return httpx.Response(
            401,
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="HTTP 401"):
        llm_api.get_chat_response([])


def test_connection_error(monkeypatch, api_settings):
    """Проверяет ошибку подключения к серверу."""

    def mock_post(*args, **kwargs):
        raise httpx.ConnectError("Connection failed")

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="подключения"):
        llm_api.get_chat_response([])


def test_invalid_json(monkeypatch, api_settings):
    """Проверяет обработку некорректного JSON."""

    def mock_post(url, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            content=b"invalid json",
        )

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError, match="некорректный JSON"):
        llm_api.get_chat_response([])


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"choices": []},
        {"choices": [{}]},
        {"choices": [{"message": {}}]},
        {"choices": [{"message": {"content": None}}]},
        {"choices": [{"message": {"content": "   "}}]},
        {"choices": [{"message": {"content": 123}}]},
    ],
)
def test_invalid_response(monkeypatch, api_settings, data):
    """Проверяет ответы без пригодного для вывода текста."""

    def mock_post(url, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json=data,
        )

    monkeypatch.setattr(llm_api.httpx, "post", mock_post)

    with pytest.raises(RuntimeError):
        llm_api.get_chat_response([])


@pytest.mark.parametrize(
    "name, value",
    [
        ("LLM_MODEL", " "),
        ("LLM_API_KEY", "ключ"),
        ("LLM_BASE_URL", "http://example.org"),
        ("LLM_BASE_URL", "https://example.org:bad"),
    ],
)
def test_bad_configuration(monkeypatch, api_settings, name, value):
    """Проверяет некорректные настройки подключения."""
    monkeypatch.setenv(name, value)

    with pytest.raises(ValueError, match=name):
        llm_api.get_chat_response([])


def test_chat_history(monkeypatch, api_settings):
    """Проверяет состав первого и второго запроса."""
    requests = []

    def mock_post(url, headers, json, timeout):
        requests.append(json["messages"])

        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": "Омлет"}}]},
        )

    monkeypatch.setattr(httpx, "post", mock_post)

    session = ChatSession()

    session.ask("Что приготовить из яиц?")
    session.ask("Как его приготовить?")

    assert requests[0] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Что приготовить из яиц?"},
    ]

    assert requests[1] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Что приготовить из яиц?"},
        {"role": "assistant", "content": "Омлет"},
        {"role": "user", "content": "Как его приготовить?"},
    ]


def test_clear_history(monkeypatch, api_settings):
    """Проверяет очистку истории с сохранением системного промпта."""
    requests = []

    def mock_post(url, headers, json, timeout):
        requests.append(json["messages"])

        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": "Ответ"}}]},
        )

    monkeypatch.setattr(httpx, "post", mock_post)

    session = ChatSession()

    session.ask("У меня есть молоко")
    session.clear()
    session.ask("Что купить?")

    assert len(requests) == 2

    assert requests[1] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Что купить?"},
    ]


@pytest.mark.parametrize(
    "failure",
    ["timeout", "http", "empty", "malformed"],
)
def test_history_after_error(monkeypatch, api_settings, failure):
    """Проверяет сохранение истории после неудачного запроса."""
    requests = []

    def mock_post(url, headers, json, timeout):
        requests.append(json["messages"])
        request = httpx.Request("POST", url)

        if len(requests) == 2:
            if failure == "timeout":
                raise httpx.ReadTimeout("Timeout")

            if failure == "http":
                return httpx.Response(500, request=request)

            if failure == "malformed":
                return httpx.Response(
                    200,
                    request=request,
                    json={"choices": []},
                )

            return httpx.Response(
                200,
                request=request,
                json={"choices": [{"message": {"content": ""}}]},
            )

        return httpx.Response(
            200,
            request=request,
            json={"choices": [{"message": {"content": "Рис"}}]},
        )

    monkeypatch.setattr(httpx, "post", mock_post)

    session = ChatSession()

    assert session.ask("Что купить?") == "Рис"

    with pytest.raises(RuntimeError):
        session.ask("Сколько купить?")

    session.ask("Как хранить?")

    assert requests[2] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Что купить?"},
        {"role": "assistant", "content": "Рис"},
        {"role": "user", "content": "Как хранить?"},
    ]


def test_empty_message(monkeypatch):
    """Проверяет, что пустая реплика не отправляется модели."""

    def unexpected_request(*args, **kwargs):
        pytest.fail("Пустое сообщение отправлено в API")

    monkeypatch.setattr(httpx, "post", unexpected_request)

    session = ChatSession()

    with pytest.raises(ValueError, match="Введите сообщение"):
        session.ask("   ")
