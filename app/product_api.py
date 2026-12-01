import httpx

API_URL = "https://world.openfoodfacts.org/api/v3/product"

FIELDS = "code,product_name,brands,categories,quantity,ingredients_text,nutriments"

HEADERS = {"User-Agent": "SmartHomeInventoryAgent/1.0"}


class ProductNotFoundError(Exception):
    pass


class ProductAPIError(Exception):
    pass


def get_product(barcode, transport=None):
    if not barcode.isdigit():
        raise ValueError("Штрихкод должен содержать только цифры")

    url = f"{API_URL}/{barcode}"

    try:
        with httpx.Client(transport=transport, timeout=10.0) as client:
            response = client.get(url, params={"fields": FIELDS}, headers=HEADERS)

        if response.status_code == 404:
            raise ProductNotFoundError("Товар не найден")

        response.raise_for_status()

    except httpx.TimeoutException as error:
        raise ProductAPIError("Время ожидания ответа истекло") from error

    except httpx.HTTPStatusError as error:
        raise ProductAPIError(
            f"Ошибка сервера: HTTP {error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise ProductAPIError("Ошибка подключения к серверу") from error

    try:
        data = response.json()
    except ValueError as error:
        raise ProductAPIError("Сервер вернул некорректный JSON") from error

    if not isinstance(data, dict):
        raise ProductAPIError("Некорректные данные о товаре")

    if data.get("status") != "success":
        raise ProductNotFoundError("Товар не найден")

    if not isinstance(data.get("product"), dict):
        raise ProductAPIError("Некорректные данные о товаре")

    return data["product"]
