"""Главный модуль приложения. Цикл ввода команд."""

import shlex
import sys

from app import llm_api, operations, product_api, storage

HELP_TEXT = """
Доступные команды:
  add <название> <кол-во> <дата>  - Добавить продукт (дата в формате ГГГГ-ММ-ДД)
  list                            - Показать все запасы и их статус
  consume <название> <кол-во>     - Списать (использовать) продукт
  product_info <штрихкод>         - Получить информацию о продукте
  chat                            - Начать общение с YandexGPT
  help                            - Показать эту справку
  exit                            - Выйти из программы

В режиме chat:
  /clear                          - Очистить историю сообщений
  /exit                           - Вернуться к основным командам
"""


def op_product_info(args):
    if len(args) != 1:
        return "Использование: product_info <штрихкод>"

    try:
        product = product_api.get_product(args[0])
    except product_api.ProductNotFoundError:
        return "Товар не найден"
    except product_api.ProductAPIError as error:
        return f"Ошибка API: {error}"
    except ValueError as error:
        return f"Ошибка ввода: {error}"

    nutrition = product.get("nutriments", {})
    if not isinstance(nutrition, dict):
        nutrition = {}

    lines = [
        f"Название: {product.get('product_name') or 'Не указано'}",
        f"Бренд: {product.get('brands') or 'Не указан'}",
        f"Категория: {product.get('categories') or 'Не указана'}",
        f"Количество: {product.get('quantity') or 'Не указано'}",
        f"Состав: {product.get('ingredients_text') or 'Не указан'}",
    ]

    for key, name in (
        ("energy-kcal_100g", "Калорийность на 100 г"),
        ("proteins_100g", "Белки на 100 г"),
        ("fat_100g", "Жиры на 100 г"),
        ("carbohydrates_100g", "Углеводы на 100 г"),
    ):
        value = nutrition.get(key)
        if value is not None:
            lines.append(f"{name}: {value}")

    return "\n".join(lines)


COMMANDS = {
    "add": operations.op_add,
    "list": operations.op_list,
    "consume": operations.op_consume,
    "product_info": op_product_info,
}

SYSTEM_PROMPT = (
    "Ты ИИ-помощник по домашним запасам. "
    "Помогай пользователю планировать покупки, "
    "контролировать продукты и сокращать пищевые отходы. "
    "Отвечай понятно и по существу."
)


def run_chat():
    history = []

    print("Чат с ИИ запущен. Команды: /clear — очистить историю, /exit — выйти.")

    while True:
        user_message = input("\nВы: ").strip()

        if not user_message:
            continue

        if user_message == "/exit":
            print("Выход из чата.")
            break

        if user_message == "/clear":
            history.clear()
            print("История очищена.")
            continue

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            *history,
            {"role": "user", "content": user_message},
        ]

        try:
            answer = llm_api.get_chat_response(messages)
            print(f"\nИИ: {answer}")
        except (ValueError, RuntimeError) as error:
            print(f"Ошибка чата: {error}")
            continue

        history.append({"role": "user", "content": user_message})
        history.append({"role": "assistant", "content": answer})

        history = history[-20:]


def main():
    try:
        storage.load_inventory()
    except storage.StorageError as error:
        print(f"Ошибка хранилища: {error}")
        return

    print("Добро пожаловать в ИИ-агент 'Умный помощник по домашним запасам'!")
    print("Введите 'help', чтобы увидеть список команд.")
    while True:
        try:
            raw_input = input("\n> ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nЗавершение работы...")
            sys.exit(0)

        if not raw_input:
            continue

        try:
            parts = shlex.split(raw_input)
        except ValueError as e:
            print(f"Ошибка разбора команды: {e}")
            continue

        command = parts[0].lower()
        args = parts[1:]

        if command in ("exit", "quit"):
            print("До свидания!")
            break
        elif command == "help":
            print(HELP_TEXT)
        elif command == "chat":
            run_chat()
        elif command in COMMANDS:
            try:
                result = COMMANDS[command](args)
                print(result)
            except storage.StorageError as error:
                print(f"Ошибка хранилища: {error}")
        else:
            print(
                f"Неизвестная команда: '{command}'. Введите 'help' для списка команд."
            )


if __name__ == "__main__":
    main()
