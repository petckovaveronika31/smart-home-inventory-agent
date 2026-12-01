import httpx
import pytest

from app.product_api import (
    ProductAPIError,
    ProductNotFoundError,
    get_product,
)


def test_get_product_success():
    def handler(request):
        assert request.method == "GET"
        assert request.url.path.endswith("/3017620422003")
        assert request.url.params["fields"] == (
            "code,product_name,brands,categories,quantity,ingredients_text,nutriments"
        )

        return httpx.Response(
            200,
            json={
                "status": "success",
                "product": {
                    "product_name": "Nutella",
                    "brands": "Ferrero",
                },
            },
        )

    transport = httpx.MockTransport(handler)

    product = get_product("3017620422003", transport=transport)

    assert product["product_name"] == "Nutella"
    assert product["brands"] == "Ferrero"


def test_invalid_barcode():
    with pytest.raises(ValueError):
        get_product("abc")


def test_product_not_found():
    def handler(request):
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)

    with pytest.raises(ProductNotFoundError):
        get_product("0000000000000", transport=transport)


def test_server_error():
    def handler(request):
        return httpx.Response(500)

    transport = httpx.MockTransport(handler)

    with pytest.raises(ProductAPIError, match="HTTP 500"):
        get_product("3017620422003", transport=transport)


def test_timeout():
    def handler(request):
        raise httpx.ReadTimeout("Request timed out")

    transport = httpx.MockTransport(handler)

    with pytest.raises(ProductAPIError, match="ожидания"):
        get_product("3017620422003", transport=transport)


def test_connection_error():
    def handler(request):
        raise httpx.ConnectError("Connection failed")

    transport = httpx.MockTransport(handler)

    with pytest.raises(ProductAPIError, match="подключения"):
        get_product("3017620422003", transport=transport)


def test_invalid_json():
    def handler(request):
        return httpx.Response(200, text="not json")

    transport = httpx.MockTransport(handler)

    with pytest.raises(ProductAPIError, match="JSON"):
        get_product("3017620422003", transport=transport)


def test_missing_product_data():
    def handler(request):
        return httpx.Response(
            200,
            json={"status": "success"},
        )

    transport = httpx.MockTransport(handler)

    with pytest.raises(ProductAPIError, match="Некорректные данные"):
        get_product("3017620422003", transport=transport)


def test_product_not_found_in_json():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "status": "failure",
                "result": {"id": "product_not_found"},
            },
        )

    transport = httpx.MockTransport(handler)

    with pytest.raises(ProductNotFoundError):
        get_product("0000000000000", transport=transport)
