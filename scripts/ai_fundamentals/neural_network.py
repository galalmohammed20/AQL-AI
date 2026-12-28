"""Neural network from scratch for XOR classification."""

import math
from random import Random


rng = Random(42)

training_data = [
    ((0, 0), 0),
    ((0, 1), 1),
    ((1, 0), 1),
    ((1, 1), 0),
]

w1 = [
    [rng.uniform(-1, 1) for _ in range(2)]
    for _ in range(4)
]

b1 = [0.0] * 4

w2 = [rng.uniform(-1, 1) for _ in range(4)]

b2 = 0.0

learning_rate = 0.5
epochs = 10000


def sigmoid(z):
    return 1 / (1 + math.exp(-z))


def forward(x):

    hidden = [
        sigmoid(sum(w * v for w, v in zip(row, x)) + b)
        for row, b in zip(w1, b1)
    ]

    output = sigmoid(
        sum(w * h for w, h in zip(w2, hidden)) + b2
    )

    return hidden, output


for epoch in range(epochs):

    loss = 0.0

    for x, target in training_data:

        hidden, prediction = forward(x)

        loss -= (
            target * math.log(max(prediction, 1e-12))
            + (1 - target)
            * math.log(max(1 - prediction, 1e-12))
        )

        output_delta = prediction - target

        hidden_deltas = [
            output_delta * w * h * (1 - h)
            for w, h in zip(w2, hidden)
        ]

        for j in range(4):

            w2[j] -= learning_rate * output_delta * hidden[j]

            for i in range(2):
                w1[j][i] -= learning_rate * hidden_deltas[j] * x[i]

            b1[j] -= learning_rate * hidden_deltas[j]

        b2 -= learning_rate * output_delta

    if epoch % 2000 == 0:
        print(f"Epoch: {epoch}, Loss: {loss / 4:.6f}")


print("\nTraining completed\n")

for x, target in training_data:

    _, prediction = forward(x)

    result = int(prediction >= 0.5)

    print(
        f"Input: {x}, "
        f"Prediction: {prediction:.4f}, "
        f"Result: {result}, "
        f"Expected: {target}"
    )

    assert result == target

print("\nNeural network validation: PASSED")
