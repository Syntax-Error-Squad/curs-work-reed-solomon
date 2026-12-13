"""REST-сервис кодирования и декодирования RS(255, 223) на FastAPI."""

from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .codec import ReedSolomon, UncorrectableError

app = FastAPI(title="Reed–Solomon RS(255, 223)")
codec = ReedSolomon()

Symbol = Annotated[int, Field(strict=True, ge=0, le=255)]


class CodeParameters(BaseModel):
    """Фиксированные параметры кода для запросов к сервису."""
    model_config = ConfigDict(extra="forbid")

    n: int = Field(default=codec.N, strict=True, ge=codec.N, le=codec.N)
    k: int = Field(default=codec.K, strict=True, ge=codec.K, le=codec.K)
    m: int = Field(default=codec.M, strict=True, ge=codec.M, le=codec.M)


class EncodeRequest(CodeParameters):
    """Запрос на кодирование сообщения из 223 байтов."""
    message: list[Symbol] = Field(min_length=codec.K, max_length=codec.K)


class DecodeRequest(CodeParameters):
    """Запрос на декодирование слова из 255 байтов."""
    codeword: list[Symbol] = Field(min_length=codec.N, max_length=codec.N)


@app.get("/health")
def health():
    """Возвращает статус работоспособности сервиса."""
    return {"status": "ok"}


@app.post("/encode")
def encode(request: EncodeRequest):
    """Кодирует сообщение и возвращает кодовое слово."""
    return {"codeword": list(codec.encode(request.message))}


@app.post("/decode", responses={409: {"description": "Uncorrectable codeword"}})
def decode(request: DecodeRequest):
    """Возвращает сообщение, исправленное слово и позиции исправлений.

    Если декодер обнаруживает неисправимое слово, сервис отвечает HTTP 409.
    """
    try:
        message, corrected = codec.decode(request.codeword)
    except UncorrectableError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {
        "message": list(message),
        "codeword": list(corrected),
        "corrected_positions": [
            i for i, (before, after) in enumerate(zip(request.codeword, corrected))
            if before != after
        ],
    }
