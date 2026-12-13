def _trim(coefficients):
    while len(coefficients) > 1 and coefficients[-1] == 0:
        coefficients.pop()
    return coefficients or [0]


class PolynomialArithmetic:
    def __init__(self, field):
        self.field = field

    def add(self, a, b):
        result = [0] * max(len(a), len(b))
        for coefficients in (a, b):
            for i, coefficient in enumerate(coefficients):
                result[i] ^= coefficient
        return _trim(result)

    def mul(self, a, b):
        result = [0] * (len(a) + len(b) - 1)
        for i, left in enumerate(a):
            for j, right in enumerate(b):
                result[i + j] ^= self.field.mul(left, right)
        return _trim(result)

    def divmod(self, dividend, divisor):
        remainder = _trim(list(dividend))
        divisor = _trim(list(divisor))
        if divisor == [0]:
            raise ZeroDivisionError("polynomial division by zero")

        quotient = [0] * max(1, len(remainder) - len(divisor) + 1)
        while remainder != [0] and len(remainder) >= len(divisor):
            shift = len(remainder) - len(divisor)
            factor = self.field.div(remainder[-1], divisor[-1])
            quotient[shift] = factor
            for i, coefficient in enumerate(divisor):
                remainder[i + shift] ^= self.field.mul(factor, coefficient)
            remainder = _trim(remainder)
        return _trim(quotient), remainder

    def evaluate(self, coefficients, x):
        result = 0
        for coefficient in reversed(coefficients):
            result = self.field.mul(result, x) ^ coefficient
        return result

    @staticmethod
    def derivative(coefficients):
        return _trim([
            coefficient if degree % 2 else 0
            for degree, coefficient in enumerate(coefficients) if degree
        ])

    def from_roots(self, roots):
        result = [1]
        for root in roots:
            result = self.mul(result, [root, 1])
        return result