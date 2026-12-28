"""Linear regression model from scratch."""

training_data = [
    (1, 70),
    (2, 90),
    (3, 110),
    (4, 130),
]

weight = 0.0
bias = 0.0

learning_rate = 0.05
epochs = 1500

for epoch in range(epochs):

    dw = 0.0
    db = 0.0
    loss = 0.0

    for x, target in training_data:

        prediction = weight * x + bias
        error = prediction - target

        loss += error ** 2
        dw += 2 * error * x
        db += 2 * error

    size = len(training_data)

    weight -= learning_rate * dw / size
    bias -= learning_rate * db / size

    if epoch % 300 == 0:
        print(f"Epoch: {epoch}, Loss: {loss / size:.6f}")

print("\nTraining completed")
print(f"Weight: {weight:.4f}")
print(f"Bias: {bias:.4f}")

prediction = weight * 5 + bias

print(f"Prediction: {prediction:.2f} ms")

assert abs(prediction - 150) < 0.1

print("Model validation: PASSED")
