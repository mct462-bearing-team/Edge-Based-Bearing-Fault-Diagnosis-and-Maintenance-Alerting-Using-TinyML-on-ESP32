"""Small synthetic TensorFlow/TFMOT/TFLite round trip; no CWRU data."""
import numpy as np
import tensorflow as tf
import tensorflow_model_optimization as tfmot


def main():
    tf.keras.utils.set_random_seed(462)
    x = np.zeros((8, 17), dtype=np.float32)
    y = np.arange(8, dtype=np.int32) % 4
    model = tf.keras.Sequential([
        tf.keras.layers.Input((17,)),
        tf.keras.layers.Dense(8, activation="relu"),
        tf.keras.layers.Dense(4, activation="softmax"),
    ])
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy")
    model.fit(x, y, epochs=1, batch_size=4, verbose=0)
    pruned = tfmot.sparsity.keras.prune_low_magnitude(model)
    pruned.compile(optimizer="adam", loss="sparse_categorical_crossentropy")
    pruned.fit(x, y, epochs=1, batch_size=4, verbose=0,
               callbacks=[tfmot.sparsity.keras.UpdatePruningStep()])
    stripped = tfmot.sparsity.keras.strip_pruning(pruned)
    blob = tf.lite.TFLiteConverter.from_keras_model(stripped).convert()
    interpreter = tf.lite.Interpreter(model_content=blob)
    interpreter.allocate_tensors()
    info = interpreter.get_input_details()[0]
    interpreter.set_tensor(info["index"], x[:1])
    interpreter.invoke()
    result = interpreter.get_tensor(interpreter.get_output_details()[0]["index"])
    assert result.shape == (1, 4) and np.isfinite(result).all()
    print(f"PASS Python/TensorFlow/TFMOT/TFLite: {tf.__version__}, {tfmot.__version__}, {len(blob)} bytes")


if __name__ == "__main__":
    main()
