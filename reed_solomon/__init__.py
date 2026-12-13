"""Публичный интерфейс пакета кодирования Рида–Соломона."""

from .codec import ReedSolomon, UncorrectableError
from .galois import GaloisField

__all__ = ["GaloisField", "ReedSolomon", "UncorrectableError"]
