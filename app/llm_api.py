"""Модуль взаимодействия с Cloudflare Workers AI."""

import os

import httpx

TIMEOUT = 30


def setting(name: str) -> str:
    """Получает обязательную переменную окружения."""
    value = os.getenv(name, "").strip()

    if not value:
        raise ValueError(f"Не задана переменная {name}")

    return value


def get_chat_response(messages: list[dict[str, str]]) -> str:
    """Отправляет сообщения модели и возвращает текст ответа."""
    base = setting("LLM_BASE_URL").rstrip("/")
    model = setting("LLM_MODEL")
    token = setting("LLM_API_KEY")

    try:
        url = httpx.URL(base)
    except httpx.InvalidURL as error:
        raise ValueError("Некорректный LLM_BASE_URL") from error

    if (
        url.scheme != "https"
        or not url.host
        or url.query
        or url.fragment
        or url.userinfo
        or "ACCOUNT_ID" in base
        or any(c.isspace() for c in base)
    ):
        raise ValueError("Проверьте LLM_BASE_URL и идентификатор аккаунта")

    if not token.isascii() or not token.isprintable() or " " in token:
        raise ValueError("Проверьте LLM_API_KEY")

    try:
        response = httpx.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "model": model,
                "messages": messages,
            },
            timeout=TIMEOUT,
        )

        response.raise_for_status()
        result = response.json()

    except httpx.TimeoutException as error:
        raise RuntimeError(
            "Превышено время ожидания ответа API"
        ) from error

    except httpx.HTTPStatusError as error:
        raise RuntimeError(
            f"Ошибка API: HTTP {error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise RuntimeError("Ошибка подключения к API") from error

    except ValueError as error:
        raise RuntimeError("API вернул некорректный JSON") from error

    try:
        answer = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise RuntimeError(
            "В ответе API отсутствует текст сообщения"
        ) from error

    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("Модель вернула пустой ответ")

    return answer.strip()