"""Модуль управления контекстом диалога с языковой моделью."""

from collections import deque

from app import llm_api

SYSTEM_PROMPT = (
    "Ты помощник по домашним запасам. "
    "Отвечай на русском языке, кратко и понятно. "
    "Помогай пользователю планировать покупки, "
    "контролировать сроки годности продуктов, "
    "составлять меню и сокращать пищевые отходы. "
    "Если информации о запасах недостаточно, "
    "задавай уточняющие вопросы. "
    "Не утверждай, что изменил запасы пользователя."
)

MAX_PAIRS = 10


class ChatSession:
    """Управляет историей одного сеанса диалога."""

    def __init__(self):
        self._history = deque(maxlen=2 * MAX_PAIRS)

    def clear(self) -> None:
        """Очищает историю диалога."""
        self._history.clear()

    def ask(self, text: str) -> str:
        """Отправляет вопрос модели с учётом истории диалога."""
        if not text.strip():
            raise ValueError("Введите сообщение")

        user = {
            "role": "user",
            "content": text.strip(),
        }

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            *self._history,
            user,
        ]

        answer = llm_api.get_chat_response(messages)

        self._history.extend(
            [
                user,
                {"role": "assistant", "content": answer},
            ]
        )

        return answer
