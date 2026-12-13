"""Демонстрационный HTTP-клиент для кодека Рида–Соломона.

Клиент отправляет сообщение на кодирование, меняет несколько байтов
в кодовом слове и сравнивает результат декодирования с исходными данными.
"""

import argparse
from random import Random

import httpx

MESSAGE_LENGTH = 223
CODEWORD_LENGTH = 255


def demo_errors(count):
    """Готовит воспроизводимый набор ошибок для демонстрации.

    Parameters
    ----------
    count : int
        Число ошибок от 0 до 255.

    Returns
    -------
    list of tuple of int
        Пары из позиции байта и величины ошибки для XOR.
    """
    examples = [(0, 1), (64, 2), (222, 4), (254, 8)]
    if count <= len(examples):
        return examples[:count]

    random = Random(2026)
    occupied = {position for position, _ in examples}
    available = [position for position in range(CODEWORD_LENGTH) if position not in occupied]
    positions = random.sample(available, count - len(examples))
    return examples + [(position, random.randint(1, 255)) for position in positions]


def _post(client, path, payload, *, allow_conflict=False):
    """Отправляет JSON-запрос и завершает клиент при сетевой или HTTP-ошибке.

    Parameters
    ----------
    client : httpx.Client
        HTTP-клиент с базовым адресом сервиса.
    path : str
        Маршрут запроса.
    payload : dict
        Тело запроса.
    allow_conflict : bool, optional
        Передавать ли HTTP 409 вызывающему коду.

    Returns
    -------
    httpx.Response
        Ответ HTTP 200 или разрешённый ответ HTTP 409.
    """
    endpoint = client.base_url.join(path.lstrip("/"))
    try:
        response = client.post(path, json=payload)
    except httpx.TimeoutException:
        raise SystemExit(f"Превышено время ожидания при запросе к {endpoint}.") from None
    except httpx.ConnectError:
        raise SystemExit(
            f"Не удалось подключиться к {endpoint}. "
            "Проверьте, что сервер запущен и адрес указан верно."
        ) from None
    except httpx.RequestError:
        raise SystemExit(f"Сетевая ошибка при запросе к {endpoint}.") from None

    if response.status_code == 200 or (allow_conflict and response.status_code == 409):
        return response
    raise SystemExit(f"Неожиданный ответ HTTP {response.status_code} от {endpoint}.")


def main():
    """Кодирует сообщение через HTTP, вносит ошибки и проверяет восстановление."""
    parser = argparse.ArgumentParser(description="Demonstrate RS error correction over HTTP")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--errors", type=int, default=4, help="Number of byte errors (0–255)")
    args = parser.parse_args()
    if not 0 <= args.errors <= CODEWORD_LENGTH:
        parser.error(f"--errors must be between 0 and {CODEWORD_LENGTH}")

    message = list(range(MESSAGE_LENGTH))
    print("Исходное сообщение (HEX) =", bytes(message).hex())
    print("Длина исходного сообщения, байт =", len(message))
    with httpx.Client(base_url=args.url) as client:
        response = _post(client, "/encode", {"message": message})
        codeword = response.json()["codeword"]
        print("Кодовое слово (HEX) =", bytes(codeword).hex())
        print("Длина кодового слова, байт =", len(codeword))
        print("Проверочные 32 байта (HEX) =", bytes(codeword[MESSAGE_LENGTH:]).hex())

        received = codeword.copy()
        errors = demo_errors(args.errors)
        print("Количество внесённых ошибок =", len(errors))
        for position, magnitude in errors:
            received[position] ^= magnitude
            print(f"Позиция {position}, величина ошибки 0x{magnitude:02X}")
        print("Повреждённое кодовое слово (HEX) =", bytes(received).hex())

        response = _post(client, "/decode", {"codeword": received}, allow_conflict=True)
        if response.status_code == 409:
            print(f"HTTP 409. Декодер не смог исправить это слово. {response.json()['detail']}")
            print("Восстановление и сравнение данных недоступны.")
            return
        decoded = response.json()

    message_matches = decoded["message"] == message
    codeword_matches = decoded["codeword"] == codeword
    print("Позиции исправленных ошибок =", decoded["corrected_positions"])
    print("Восстановленное сообщение (HEX) =", bytes(decoded["message"]).hex())
    print("Сообщения совпадают" if message_matches else "Сообщения различаются")
    print("Кодовые слова совпадают" if codeword_matches else "Кодовые слова различаются")
    if not (message_matches and codeword_matches):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
