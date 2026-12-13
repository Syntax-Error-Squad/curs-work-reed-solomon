"""Тесты кодека на эталонных векторах и граничных случаях."""

import json
from pathlib import Path
from random import Random

import pytest

from reed_solomon import ReedSolomon, UncorrectableError

VECTORS = json.loads(
    (Path(__file__).resolve().parent / "data" / "test_vectors.json").read_text(encoding="utf-8")
)["vectors"]


def test_generator_coefficients_from_pdf():
    codec = ReedSolomon()
    expected = bytes.fromhex(
        "01 74 40 34 AE 36 7E 10 C2 A2 21 21 9D B0 C5 E1 "
        "0C 3B 37 FD E4 94 2F B3 B9 18 8A FD 14 8E 37 AC 58"
    )
    assert bytes(reversed(codec.generator)) == expected


def test_parity_bytes_from_pdf():
    codec = ReedSolomon()
    message = bytes(range(codec.K))
    expected = bytes.fromhex(
        "41841183b11fdb537421939696cda70e1db5c86684af222564b89cc6069f172e"
    )
    assert codec.encode(message) == message + expected


@pytest.mark.parametrize("vector", VECTORS, ids=[vector["name"] for vector in VECTORS])
def test_reference_vector(vector):
    codec = ReedSolomon()
    received = bytes.fromhex(vector["received_hex"])
    assert codec.encode(bytes.fromhex(vector["message_hex"])).hex() == vector["codeword_hex"]
    assert codec.syndromes(received) == [int(x, 16) for x in vector["syndromes_hex"]]
    message, codeword = codec.decode(received)
    assert message.hex() == vector["expected_message_hex"]
    assert codeword.hex() == vector["expected_codeword_hex"]


def test_zero_word_and_boundary_positions():
    codec = ReedSolomon()
    assert codec.encode(bytes(codec.K)) == bytes(codec.N)
    word = bytearray(codec.N)
    word[0] = word[-1] = 255
    assert codec.decode(word) == (bytes(codec.K), bytes(codec.N))


def test_each_correctable_error_count():
    codec = ReedSolomon()
    random = Random(2026)
    for count in range(codec.T + 1):
        message = random.randbytes(codec.K)
        codeword = codec.encode(message)
        received = bytearray(codeword)
        for position in random.sample(range(codec.N), count):
            received[position] ^= random.randint(1, 255)
        assert codec.decode(received) == (message, codeword)


@pytest.mark.parametrize(("offset", "count", "magnitude"), [
    (0, 17, 1),
    (100, 19, 83),
    (223, 32, 255),
])
def test_uncorrectable_word(offset, count, magnitude):
    codec = ReedSolomon()
    received = bytearray(codec.N)
    received[offset:offset + count] = bytes([magnitude]) * count
    with pytest.raises(UncorrectableError):
        codec.decode(received)


def test_word_beyond_radius_can_be_close_to_another_codeword():
    codec = ReedSolomon()
    # Многочлен g(x) задаёт кодовое слово на расстоянии 33 от нулевого слова.
    codeword = bytes(codec.N - len(codec.generator)) + bytes(reversed(codec.generator))
    received = codeword[:-16] + bytes(16)
    assert sum(bool(symbol) for symbol in received) == 17
    assert sum(a != b for a, b in zip(received, codeword)) == 16
    assert codec.decode(received) == (codeword[:codec.K], codeword)


@pytest.mark.parametrize(("method", "length"), [("encode", 223), ("decode", 255)])
@pytest.mark.parametrize("delta", [-1, 1])
def test_wrong_length(method, length, delta):
    operation = getattr(ReedSolomon(), method)
    with pytest.raises(ValueError, match=f"Expected {length} symbols"):
        operation(bytes(length + delta))


@pytest.mark.parametrize(("method", "length"), [("encode", 223), ("decode", 255)])
@pytest.mark.parametrize("invalid", [-1, 256, 1.5, True, "1"])
def test_invalid_symbols(method, length, invalid):
    operation = getattr(ReedSolomon(), method)
    with pytest.raises(ValueError, match="integer from 0 to 255"):
        operation([invalid] + [0] * (length - 1))
