from random import Random

import pytest

from reed_solomon import GaloisField
from reed_solomon.polynomial import PolynomialArithmetic


def test_field_tables_and_operations():
    field = GaloisField()
    assert set(field.exp) == set(range(1, 256))
    assert field.mul(0x80, 2) == 0x1D
    assert field.mul(42, 0) == 0
    assert field.add(0xAB, 0xCD) == field.sub(0xAB, 0xCD) == 0x66
    assert field.pow(2, 255) == 1
    assert field.pow(2, -1) == field.inv(2)
    assert field.pow(0, 0) == 1
    assert field.pow(0, 2) == field.div(0, 2) == 0
    for symbol in range(1, 256):
        assert field.exp[field.log[symbol]] == symbol
        assert field.mul(symbol, field.inv(symbol)) == 1
        assert field.div(field.mul(173, symbol), symbol) == 173


def test_zero_has_no_inverse():
    field = GaloisField()
    with pytest.raises(ZeroDivisionError):
        field.inv(0)
    with pytest.raises(ZeroDivisionError):
        field.pow(0, -1)


@pytest.mark.parametrize("invalid", [-1, 256, 1.5, True, "1", None])
def test_invalid_field_elements(invalid):
    field = GaloisField()
    for operation in (field.add, field.sub, field.mul, field.div):
        with pytest.raises(ValueError, match="field element from 0 to 255"):
            operation(invalid, 0)
        with pytest.raises(ValueError, match="field element from 0 to 255"):
            operation(0, invalid)
    with pytest.raises(ValueError, match="field element from 0 to 255"):
        field.inv(invalid)
    with pytest.raises(ValueError, match="field element from 0 to 255"):
        field.pow(invalid, 0)


@pytest.mark.parametrize("exponent", [1.5, 0.0, False, "2", None])
def test_invalid_exponent(exponent):
    with pytest.raises(ValueError, match="Exponent must be an integer"):
        GaloisField().pow(0, exponent)


def test_division_by_zero():
    field = GaloisField()
    for numerator in (0, 1, 255):
        with pytest.raises(ZeroDivisionError):
            field.div(numerator, 0)


def test_zero_and_negative_exponents():
    field = GaloisField()
    for element in range(1, 256):
        assert field.pow(element, 0) == 1
        assert field.pow(element, -2) == field.inv(field.pow(element, 2))
        assert field.pow(element, -255) == 1


def test_field_laws():
    field = GaloisField()
    random = Random(2026)
    for _ in range(1024):
        a, b, c = random.choices(range(256), k=3)
        assert field.add(a, b) == field.add(b, a)
        assert field.mul(a, b) == field.mul(b, a)
        assert field.add(field.add(a, b), c) == field.add(a, field.add(b, c))
        assert field.mul(field.mul(a, b), c) == field.mul(a, field.mul(b, c))
        assert field.mul(a, field.add(b, c)) == field.add(field.mul(a, b), field.mul(a, c))


@pytest.fixture
def poly():
    return PolynomialArithmetic(GaloisField())


def test_polynomial_addition(poly):
    assert poly.add([1, 2], [3, 2]) == [2]
    assert poly.add([1, 2], [0]) == [1, 2]
    assert poly.add([1, 2], [1, 2]) == [0]


def test_polynomial_multiplication(poly):
    assert poly.mul([1, 1], [2, 1]) == [2, 3, 1]
    assert poly.mul([0], [1, 2]) == [0]
    assert poly.mul([1, 2], [0]) == [0]


def test_polynomial_division(poly):
    assert poly.divmod([5, 3, 1], [2, 1]) == ([1, 1], [7])
    assert poly.divmod([7], [2, 1]) == ([0], [7])
    assert poly.divmod([0], [2, 1]) == ([0], [0])
    assert poly.divmod([2, 4], [2]) == ([1, 2], [0])


@pytest.mark.parametrize("divisor", [[0], [0, 0]])
def test_polynomial_division_by_zero(poly, divisor):
    with pytest.raises(ZeroDivisionError):
        poly.divmod([1], divisor)


def test_polynomial_evaluation(poly):
    assert poly.evaluate([2, 3, 1], 2) == 0
    assert poly.evaluate([2, 3, 1], 0) == 2
    assert poly.evaluate([0], 255) == 0


def test_polynomial_derivative(poly):
    assert poly.derivative([7, 3, 1, 4]) == [3, 0, 4]
    assert poly.derivative([7]) == [0]
    assert poly.derivative([0]) == [0]


def test_polynomial_from_roots(poly):
    assert poly.from_roots([1, 2]) == [2, 3, 1]
    assert poly.from_roots([0, 2]) == [0, 2, 1]
    assert poly.from_roots([]) == [1]
