"""Тесты обработки сетевых ошибок и HTTP-ответов клиента."""

from unittest.mock import patch

import httpx
import pytest

import client


@pytest.mark.parametrize(("error", "message"), [
    (httpx.ConnectError("Connection refused"), "Проверьте, что сервер запущен"),
    (httpx.ReadError("Connection lost"), "Сетевая ошибка"),
    (httpx.ReadTimeout("Response timed out"), "Превышено время ожидания"),
])
def test_network_error(error, message):
    with patch("sys.argv", ["client.py"]), patch.object(httpx.Client, "post", side_effect=error):
        with pytest.raises(SystemExit, match=message):
            client.main()


@pytest.mark.parametrize("status", [204, 503])
def test_unexpected_status(status):
    with patch("sys.argv", ["client.py"]), patch.object(
        httpx.Client, "post", return_value=httpx.Response(status)
    ):
        with pytest.raises(SystemExit, match=f"Неожиданный ответ HTTP {status}"):
            client.main()


def test_decode_conflict(capsys):
    responses = [
        httpx.Response(200, json={"codeword": [0] * 255}),
        httpx.Response(409, json={"detail": "Could not locate all symbol errors"}),
    ]
    with patch("sys.argv", ["client.py"]), patch.object(httpx.Client, "post", side_effect=responses):
        client.main()
    assert "HTTP 409. Декодер не смог исправить это слово." in capsys.readouterr().out
