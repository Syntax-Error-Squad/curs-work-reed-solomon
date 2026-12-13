class GaloisField:
    M = 8
    SIZE = 2 ** M
    ORDER = SIZE - 1
    PRIMITIVE_POLYNOMIAL = 0x11D
    GENERATOR = 2

    def __init__(self):
        self.exp = [0] * self.ORDER
        self.log = [-1] * self.SIZE

        self._build_tables()

    def _build_tables(self):
        value = 1
        for exponent in range(self.ORDER):
            self.exp[exponent] = value
            self.log[value] = exponent
            value <<= 1
            if value & self.SIZE:
                value ^= self.PRIMITIVE_POLYNOMIAL

    @staticmethod
    def _validate_element(value):
        if type(value) is not int or not 0 <= value < GaloisField.SIZE:
            raise ValueError(f"Expected an integer field element from 0 to 255, got {value!r}")

    @staticmethod
    def add(a, b):
        GaloisField._validate_element(a)
        GaloisField._validate_element(b)
        return a ^ b

    sub = add

    def mul(self, a, b):
        self._validate_element(a)
        self._validate_element(b)
        if a == 0 or b == 0:
            return 0
        return self.exp[(self.log[a] + self.log[b]) % self.ORDER]

    def div(self, a, b):
        self._validate_element(a)
        self._validate_element(b)
        if b == 0:
            raise ZeroDivisionError("division by zero in GF(256)")
        if a == 0:
            return 0
        return self.exp[(self.log[a] - self.log[b]) % self.ORDER]

    def inv(self, a):
        return self.div(1, a)

    def pow(self, a, exponent):
        self._validate_element(a)
        if type(exponent) is not int:
            raise ValueError(f"Exponent must be an integer, got {exponent!r}")
        if exponent == 0:
            return 1
        if a == 0 and exponent > 0:
            return 0
        if a == 0:
            raise ZeroDivisionError("negative power of zero in GF(256)")
        return self.exp[(self.log[a] * exponent) % self.ORDER]
