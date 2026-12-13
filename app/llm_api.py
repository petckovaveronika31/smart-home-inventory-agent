import os

import httpx
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://ai.api.cloud.yandex.net/v1/chat/completions"
TIMEOUT = 30


def get_chat_response(messages):
    api_key = os.getenv("YANDEX_API_KEY")
    folder_id = os.getenv("YANDEX_FOLDER_ID")
    model_name = os.getenv("YANDEX_MODEL", "yandexgpt-5.1")

    if not api_key or not folder_id:
        raise ValueError("Не настроены YANDEX_API_KEY или YANDEX_FOLDER_ID")

    headers = {
        "Authorization": f"Api-Key {api_key}",
        "OpenAI-Project": folder_id,
        "Content-Type": "application/json",
    }

    data = {
        "model": f"gpt://{folder_id}/{model_name}",
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": 2000,
    }

    try:
        response = httpx.post(
            API_URL,
            headers=headers,
            json=data,
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        result = response.json()

    except httpx.TimeoutException as error:
        raise RuntimeError("Превышено время ожидания ответа API") from error
    except httpx.HTTPStatusError as error:
        raise RuntimeError(f"Ошибка API: HTTP {error.response.status_code}") from error
    except httpx.RequestError as error:
        raise RuntimeError("Ошибка подключения к API") from error
    except ValueError as error:
        raise RuntimeError("API вернул некорректный JSON") from error

    try:
        answer = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise RuntimeError("В ответе API отсутствует текст сообщения") from error

    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("Модель вернула пустой ответ")

    return answer.strip()
