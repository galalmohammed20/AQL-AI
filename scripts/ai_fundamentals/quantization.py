"""Educational INT8 and INT4 weight quantization."""

import math
from random import Random


def quantize(weights, bits):

    if bits not in (4, 8):
        raise ValueError("Supported bits are 4 and 8")

    if not weights:
        raise ValueError("Weights cannot be empty")

    qmax = (2 ** (bits - 1)) - 1

    max_abs = max(abs(w) for w in weights)

    scale = max_abs / qmax if max_abs else 1.0

    quantized = [
        max(-qmax, min(qmax, round(w / scale)))
        for w in weights
    ]

    return quantized, scale


def dequantize(quantized, scale):

    return [
        value * scale
        for value in quantized
    ]


def pack_weights(values, bits):

    offset = (2 ** (bits - 1)) - 1

    unsigned = [
        value + offset
        for value in values
    ]

    if bits == 8:
        return bytes(unsigned)

    packed = bytearray()

    for i in range(0, len(unsigned), 2):

        first = unsigned[i]

        second = (
            unsigned[i + 1]
            if i + 1 < len(unsigned)
            else offset
        )

        packed.append(first | (second << 4))

    return bytes(packed)


def unpack_weights(packed, bits, count):

    offset = (2 ** (bits - 1)) - 1

    if bits == 8:

        return [
            value - offset
            for value in packed
        ][:count]

    values = []

    for byte in packed:

        values.append(
            (byte & 0x0F) - offset
        )

        values.append(
            (byte >> 4) - offset
        )

    return values[:count]


def mean_absolute_error(original, restored):

    return sum(
        abs(a - b)
        for a, b in zip(original, restored)
    ) / len(original)


def main():

    rng = Random(42)

    weights = [
        rng.uniform(-1, 1)
        for _ in range(10000)
    ]

    original_size = len(weights) * 4

    print("AQL AI - Quantization Experiment")
    print("=" * 45)

    print("Weight count:", len(weights))
    print("FP32 payload size:", original_size, "bytes")

    errors = {}

    for bits in (8, 4):

        quantized, scale = quantize(weights, bits)

        packed = pack_weights(quantized, bits)

        unpacked = unpack_weights(
            packed, bits, len(weights)
        )

        restored = dequantize(unpacked, scale)

        error = mean_absolute_error(
            weights, restored
        )

        errors[bits] = error

        payload_size = len(packed)

        reduction = (
            1 - payload_size / original_size
        ) * 100

        print(f"\nINT{bits}")
        print("-" * 30)

        print(f"Scale: {scale:.8f}")
        print("Payload size:", payload_size, "bytes")
        print(f"Size reduction: {reduction:.2f}%")
        print(f"Reconstruction MAE: {error:.8f}")

        # Validate exact packing round-trip
        assert unpacked == quantized

        # Validate storage size
        assert payload_size == math.ceil(
            len(weights) * bits / 8
        )

        # Validate quantization error bound
        assert all(
            abs(a - b) <= scale / 2 + 1e-12
            for a, b in zip(weights, restored)
        )

        print("Validation: PASSED")

    # Validate an odd number of INT4 weights
    odd_values = [-7, 0, 7]

    assert unpack_weights(
        pack_weights(odd_values, 4), 4, 3
    ) == odd_values

    # Validate zero weights
    zeros, scale = quantize([0.0, 0.0], 4)

    assert dequantize(zeros, scale) == [0.0, 0.0]

    assert errors[8] < errors[4]

    print("\nQuantization validation: PASSED")


if __name__ == "__main__":
    main()
