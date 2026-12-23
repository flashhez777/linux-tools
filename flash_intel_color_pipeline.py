#!/usr/bin/env python3
"""Mathematics for X11/DRM CTM colour transforms used by FLASH.

This module contains no device access. It builds finite, bounded 3x3 matrices
and serializes the Linux DRM S31.32 sign-magnitude CTM representation.
"""
from __future__ import annotations

import math
from typing import Iterable

Matrix3 = tuple[float, float, float, float, float, float, float, float, float]
WORD_MASK = 0xFFFFFFFF
SIGN_BIT = 1 << 63
MAGNITUDE_MASK = SIGN_BIT - 1
S31_32_MAX = MAGNITUDE_MASK / float(1 << 32)
MAX_CTM_COEFFICIENT = 4.0

# Rec. 601/YIQ luma and chroma coordinates. The inverse is computed rather
# than copied from rounded constants, so hue=0/saturation=100% is identity.
RGB_TO_YIQ: Matrix3 = (
    0.299, 0.587, 0.114,
    0.596, -0.274, -0.322,
    0.211, -0.523, 0.312,
)


def identity_matrix() -> Matrix3:
    return (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)


def _matrix(values: Iterable[float]) -> Matrix3:
    result = tuple(float(value) for value in values)
    if len(result) != 9 or not all(math.isfinite(value) for value in result):
        raise ValueError("A colour matrix must contain nine finite coefficients.")
    return result  # type: ignore[return-value]


def multiply_matrices(left: Iterable[float], right: Iterable[float]) -> Matrix3:
    """Return left @ right for two row-major 3x3 matrices."""
    a = _matrix(left)
    b = _matrix(right)
    return tuple(
        sum(a[row * 3 + k] * b[k * 3 + column] for k in range(3))
        for row in range(3)
        for column in range(3)
    )  # type: ignore[return-value]


def _inverse3(values: Iterable[float]) -> Matrix3:
    m = _matrix(values)
    a, b, c, d, e, f, g, h, i = m
    determinant = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(determinant) < 1e-12:
        raise ValueError("The colour coordinate matrix is singular.")
    inv = (
        e * i - f * h, c * h - b * i, b * f - c * e,
        f * g - d * i, a * i - c * g, c * d - a * f,
        d * h - e * g, b * g - a * h, a * e - b * d,
    )
    return tuple(value / determinant for value in inv)  # type: ignore[return-value]


YIQ_TO_RGB = _inverse3(RGB_TO_YIQ)


def build_hue_saturation_matrix(hue_degrees: float, saturation_percent: float) -> Matrix3:
    """Build a hue rotation/saturation matrix in linear RGB.

    Hue rotates the I/Q chroma plane in YIQ space. Saturation scales both
    chroma axes while leaving luminance unchanged. The UI range is deliberately
    limited to -180..180 degrees and 0..200 percent.
    """
    hue = float(hue_degrees)
    saturation = float(saturation_percent)
    if not math.isfinite(hue) or not -180.0 <= hue <= 180.0:
        raise ValueError("Hue must be between -180 and 180 degrees.")
    if not math.isfinite(saturation) or not 0.0 <= saturation <= 200.0:
        raise ValueError("Saturation must be between 0 and 200 percent.")

    angle = math.radians(hue)
    cosine = math.cos(angle)
    sine = math.sin(angle)
    gain = saturation / 100.0
    chroma_rotation: Matrix3 = (
        1.0, 0.0, 0.0,
        0.0, gain * cosine, -gain * sine,
        0.0, gain * sine, gain * cosine,
    )
    result = multiply_matrices(
        multiply_matrices(YIQ_TO_RGB, chroma_rotation),
        RGB_TO_YIQ,
    )
    if any(not math.isfinite(value) or abs(value) > MAX_CTM_COEFFICIENT for value in result):
        raise ValueError("Requested colour transform exceeds the safe CTM coefficient range.")
    return result


def compose_color_matrix(base: Iterable[float], adjustment: Iterable[float]) -> Matrix3:
    """Apply the FLASH adjustment after the user's pre-existing display CTM."""
    original = _matrix(base)
    transform = _matrix(adjustment)
    result = multiply_matrices(transform, original)
    if any(abs(value) > MAX_CTM_COEFFICIENT for value in result):
        raise ValueError("Composed display CTM exceeds the safe coefficient range.")
    return result


def encode_s31_32(value: float) -> int:
    """Encode a signed-magnitude S31.32 CTM coefficient."""
    number = float(value)
    if not math.isfinite(number) or abs(number) > S31_32_MAX:
        raise ValueError("CTM coefficient is outside the S31.32 range.")
    magnitude = int(round(abs(number) * (1 << 32)))
    if magnitude > MAGNITUDE_MASK:
        raise ValueError("CTM coefficient cannot be represented in S31.32.")
    return magnitude | (SIGN_BIT if number < 0 else 0)


def decode_s31_32(value: int) -> float:
    """Decode a signed-magnitude S31.32 CTM coefficient."""
    raw = int(value)
    if raw < 0 or raw > 0xFFFFFFFFFFFFFFFF:
        raise ValueError("Encoded CTM coefficient must be an unsigned 64-bit value.")
    magnitude = raw & MAGNITUDE_MASK
    number = magnitude / float(1 << 32)
    return -number if raw & SIGN_BIT else number


def pack_randr_ctm(matrix: Iterable[float]) -> tuple[int, ...]:
    """Split nine S31.32 coefficients into RandR's 18 format-32 words."""
    values = _matrix(matrix)
    words: list[int] = []
    for value in values:
        encoded = encode_s31_32(value)
        words.extend((encoded & WORD_MASK, (encoded >> 32) & WORD_MASK))
    return tuple(words)


def unpack_randr_ctm(words: Iterable[int]) -> Matrix3:
    """Reassemble 18 RandR format-32 words into nine S31.32 coefficients."""
    raw_words = tuple(int(word) for word in words)
    if len(raw_words) != 18:
        raise ValueError("A RandR CTM property must contain exactly 18 32-bit words.")
    if any(word < 0 or word > WORD_MASK for word in raw_words):
        raise ValueError("RandR CTM words must be unsigned 32-bit integers.")
    result = []
    for index in range(0, 18, 2):
        encoded = raw_words[index] | (raw_words[index + 1] << 32)
        result.append(decode_s31_32(encoded))
    return _matrix(result)
