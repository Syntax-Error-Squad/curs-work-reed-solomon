"""Кодирование и исправление ошибок кодом Рида–Соломона.

При декодировании вычисляются синдромы, затем применяются алгоритм
Берлекэмпа–Месси, поиск Ченя и формула Форни.

Пример
------
>>> codec = ReedSolomon()
>>> message = bytes(range(223))
>>> word = bytearray(codec.encode(message))
>>> word[0] ^= 1
>>> codec.decode(word)[0] == message
True
"""

from .galois import GaloisField
from .polynomial import PolynomialArithmetic


class UncorrectableError(ValueError):
    """Декодер не смог найти кодовое слово в пределах радиуса исправления."""


class ReedSolomon:
    """Систематический код Рида–Соломона RS(255, 223).

    Код добавляет к сообщению 32 проверочных байта и исправляет
    до 16 символов в одном кодовом слове.
    """
    M = 8
    N = 255
    K = 223
    PARITY = N - K
    T = PARITY // 2
    FIRST_ROOT = 0

    def __init__(self):
        """Создаёт поле и строит порождающий многочлен по корням α⁰, …, α³¹."""
        self.field = GaloisField()
        self.poly = PolynomialArithmetic(self.field)
        self.roots = tuple(
            self.field.pow(self.field.GENERATOR, self.FIRST_ROOT + i)
            for i in range(self.PARITY)
        )
        self.generator = tuple(self.poly.from_roots(self.roots))

    @staticmethod
    def _validate(data, length):
        """Проверяет длину и значения символов, затем преобразует их в bytes."""
        if len(data) != length:
            raise ValueError(f"Expected {length} symbols, got {len(data)}")
        if any(type(symbol) is not int or not 0 <= symbol <= 255 for symbol in data):
            raise ValueError("Each symbol must be an integer from 0 to 255")
        return bytes(data)

    def encode(self, message):
        """Дописывает к сообщению остаток от деления на порождающий многочлен.

        Parameters
        ----------
        message : sequence of int
            Сообщение из 223 байтов.

        Returns
        -------
        bytes
            Кодовое слово из 255 байтов с сообщением в начале.

        Raises
        ------
        ValueError
            Если длина сообщения или один из символов некорректны.
        """
        message = self._validate(message, self.K)
        shifted = [0] * self.PARITY + list(reversed(message))
        _, remainder = self.poly.divmod(shifted, self.generator)
        parity = bytes(reversed(remainder)).rjust(self.PARITY, b"\x00")
        return message + parity

    def syndromes(self, word):
        """Вычисляет синдромы по корням порождающего многочлена.

        Parameters
        ----------
        word : sequence of int
            Кодовое слово из 255 байтов.

        Returns
        -------
        list of int
            32 синдрома в порядке возрастания показателя корня.
        """
        coefficients = self._validate(word, self.N)[::-1]
        return [self.poly.evaluate(coefficients, root) for root in self.roots]

    def _berlekamp_massey(self, syndromes):
        """Находит коэффициенты и степень многочлена локаторов по синдромам."""
        locator = [1]
        previous = [1]
        degree = 0
        shift = 1
        previous_discrepancy = 1
        for i, syndrome in enumerate(syndromes):
            discrepancy = syndrome
            for j in range(1, len(locator)):
                discrepancy ^= self.field.mul(locator[j], syndromes[i - j])
            if discrepancy == 0:
                shift += 1
                continue

            old_locator = locator
            factor = self.field.div(discrepancy, previous_discrepancy)
            correction = [0] * shift + [
                self.field.mul(factor, coefficient) for coefficient in previous
            ]
            locator = self.poly.add(locator, correction)
            if 2 * degree <= i:
                degree = i + 1 - degree
                previous = old_locator
                previous_discrepancy = discrepancy
                shift = 1
            else:
                shift += 1
        return locator, degree

    def _chien_search(self, locator):
        """Перебирает корни многочлена локаторов.

        Yields
        ------
        tuple of int
            Позиция ошибки в слове и обратный локатор этой позиции.
        """
        for position in range(self.N):
            # Первый символ кодового слова соответствует коэффициенту при x**254.
            power = self.N - 1 - position
            inverse = self.field.pow(self.field.GENERATOR, -power)
            if self.poly.evaluate(locator, inverse) == 0:
                yield position, inverse

    def _forney(self, syndromes, locator, errors, word):
        """Вычисляет величины ошибок по формуле Форни и исправляет word на месте."""
        evaluator = self.poly.mul(syndromes, locator)[:self.PARITY]
        derivative = self.poly.derivative(locator)
        for position, inverse in errors:
            denominator = self.poly.evaluate(derivative, inverse)
            if denominator == 0:
                raise UncorrectableError("Repeated root in the error locator")
            numerator = self.poly.evaluate(evaluator, inverse)
            # При b = 0 множитель X**(1-b) равен X, то есть 1 / inverse.
            magnitude = self.field.div(numerator, self.field.mul(denominator, inverse))
            word[position] ^= magnitude

    def decode(self, word):
        """Исправляет до 16 ошибочных символов и повторно проверяет синдромы.

        Parameters
        ----------
        word : sequence of int
            Принятое кодовое слово из 255 байтов.
        Returns
        -------
        tuple of bytes
            Восстановленное сообщение и исправленное кодовое слово.
        Raises
        ------
        ValueError
            Если длина слова или один из символов некорректны.
        UncorrectableError
            Если декодер обнаружил неисправимое слово.
        """
        word = self._validate(word, self.N)
        syndromes = self.syndromes(word)
        if not any(syndromes):
            return word[:self.K], word

        locator, degree = self._berlekamp_massey(syndromes)
        if not 1 <= degree <= self.T or len(locator) != degree + 1:
            raise UncorrectableError("No correction within 16 symbol errors")

        errors = list(self._chien_search(locator))
        if len(errors) != degree:
            raise UncorrectableError("Could not locate all symbol errors")

        corrected = bytearray(word)
        self._forney(syndromes, locator, errors, corrected)
        if any(self.syndromes(corrected)):
            raise UncorrectableError("Nonzero syndromes after correction")
        corrected = bytes(corrected)
        return corrected[:self.K], corrected
