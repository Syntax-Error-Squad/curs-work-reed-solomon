"""Тесты маршрутов REST API и обработки некорректных запросов."""

import pytest
from fastapi.testclient import TestClient

from reed_solomon.service import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_encode_decode():
    message = list(range(223))
    encoded = client.post("/encode", json={"message": message})
    assert encoded.status_code == 200
    codeword = encoded.json()["codeword"]
    assert len(codeword) == 255
    assert codeword[:223] == message
    received = codeword.copy()
    received[-1] ^= 128

    decoded = client.post("/decode", json={"codeword": received, "n": 255, "k": 223, "m": 8})
    assert decoded.status_code == 200
    assert decoded.json() == {
        "message": message,
        "codeword": codeword,
        "corrected_positions": [254],
    }


def test_decode_sixteen_errors():
    message = list(range(223))
    encoded = client.post("/encode", json={"message": message})
    assert encoded.status_code == 200
    codeword = encoded.json()["codeword"]
    received = codeword.copy()
    positions = [0, 254, *range(16, 225, 16)]
    for magnitude, position in enumerate(positions, start=1):
        received[position] ^= magnitude

    decoded = client.post("/decode", json={"codeword": received})
    assert len(positions) == 16
    assert decoded.status_code == 200
    assert decoded.json() == {
        "message": message,
        "codeword": codeword,
        "corrected_positions": sorted(positions),
    }


@pytest.mark.parametrize(("path", "payload"), [
    ("/encode", {"message": [0] * 222}),
    ("/decode", {"codeword": [0] * 256}),
    ("/encode", {"message": [256] + [0] * 222}),
    ("/decode", {"codeword": [-1] + [0] * 254}),
    ("/encode", {"message": ["1"] + [0] * 222}),
    ("/encode", {"message": [True] + [0] * 222}),
    ("/decode", {"codeword": [1.0] + [0] * 254}),
    ("/encode", {"message": [0] * 223, "n": 254}),
    ("/encode", {"message": [0] * 223, "k": 224}),
    ("/decode", {"codeword": [0] * 255, "m": 7}),
])
def test_invalid_request(path, payload):
    response = client.post(path, json=payload)
    assert response.status_code == 422
    assert response.json()["detail"]


def test_uncorrectable_word():
    response = client.post("/decode", json={"codeword": [1] * 17 + [0] * 238})
    assert response.status_code == 409
    assert response.json()["detail"]


def test_unknown_route():
    response = client.get("/unknown")
    assert response.status_code == 404
    assert response.json()["detail"]
