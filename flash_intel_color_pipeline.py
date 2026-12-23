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


def build_white_balance_matrix(temperature_kelvin: float) -> Matrix3:
    """Build a Bradford-adapted linear-sRGB white-point transform.

    The temperature range is intentionally bounded to 2500–10000 K. 6500 K
    is the neutral reference, so no numerical change is made at that setting.
    This is a true linear-light 3x3 CTM adjustment, not an RGB gamma slider.
    """
    temperature = float(temperature_kelvin)
    if not math.isfinite(temperature) or not 2500.0 <= temperature <= 10000.0:
        raise ValueError("Color temperature must be between 2500 and 10000 K.")
    if abs(temperature - 6500.0) < 1e-9:
        return identity_matrix()

    t = temperature
    if t <= 4000.0:
        x = (-0.2661239e9 / (t ** 3) - 0.2343580e6 / (t ** 2)
             + 0.8776956e3 / t + 0.179910)
    else:
        x = (-3.0258469e9 / (t ** 3) + 2.1070379e6 / (t ** 2)
             + 0.2226347e3 / t + 0.240390)
    if t <= 2222.0:
        y = -1.1063814 * x ** 3 - 1.34811020 * x ** 2 + 2.18555832 * x - 0.20219683
    elif t <= 4000.0:
        y = -0.9549476 * x ** 3 - 1.37418593 * x ** 2 + 2.09137015 * x - 0.16748867
    else:
        y = 3.0817580 * x ** 3 - 5.87338670 * x ** 2 + 3.75112997 * x - 0.37001483
    if y <= 0.0:
        raise ValueError("The requested white point is outside the supported chromaticity locus.")

    source_xyz = (0.95047, 1.0, 1.08883)  # D65
    target_xyz = (x / y, 1.0, (1.0 - x - y) / y)
    bradford: Matrix3 = (
        0.8951, 0.2664, -0.1614,
        -0.7502, 1.7135, 0.0367,
        0.0389, -0.0685, 1.0296,
    )
    bradford_inverse = _inverse3(bradford)

    def mat_vec(matrix: Matrix3, vector: tuple[float, float, float]) -> tuple[float, float, float]:
        return tuple(
            sum(matrix[row * 3 + column] * vector[column] for column in range(3))
            for row in range(3)
        )  # type: ignore[return-value]

    source_lms = mat_vec(bradford, source_xyz)
    target_lms = mat_vec(bradford, target_xyz)
    if any(abs(value) < 1e-12 for value in source_lms):
        raise ValueError("The source white point cannot be adapted safely.")
    diagonal: Matrix3 = (
        target_lms[0] / source_lms[0], 0.0, 0.0,
        0.0, target_lms[1] / source_lms[1], 0.0,
        0.0, 0.0, target_lms[2] / source_lms[2],
    )
    xyz_adaptation = multiply_matrices(
        multiply_matrices(bradford_inverse, diagonal), bradford
    )
    rgb_to_xyz: Matrix3 = (
        0.4124564, 0.3575761, 0.1804375,
        0.2126729, 0.7151522, 0.0721750,
        0.0193339, 0.1191920, 0.9503041,
    )
    xyz_to_rgb: Matrix3 = (
        3.2404542, -1.5371385, -0.4985314,
        -0.9692660, 1.8760108, 0.0415560,
        0.0556434, -0.2040259, 1.0572252,
    )
    result = multiply_matrices(
        multiply_matrices(xyz_to_rgb, xyz_adaptation), rgb_to_xyz
    )
    if any(not math.isfinite(value) or abs(value) > MAX_CTM_COEFFICIENT for value in result):
        raise ValueError("Requested white-point transform exceeds the safe CTM coefficient range.")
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
