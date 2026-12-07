import json
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models, callbacks
from sklearn.utils.class_weight import compute_class_weight

TRAIN_DIR = "dataset/train"
TEST_DIR = "dataset/test"
IMG_SIZE = (224, 224)
BATCH_SIZE = 32

# 1. Load Training, Validation, and Test Datasets
train_ds = tf.keras.utils.image_dataset_from_directory(
    TRAIN_DIR, validation_split=0.2, subset="training", seed=42,
    image_size=IMG_SIZE, batch_size=BATCH_SIZE)
val_ds = tf.keras.utils.image_dataset_from_directory(
    TRAIN_DIR, validation_split=0.2, subset="validation", seed=42,
    image_size=IMG_SIZE, batch_size=BATCH_SIZE)

class_names = train_ds.class_names
num_classes = len(class_names)
print("Classes:", class_names)

# Save class names so Streamlit uses the exact same label order
with open("class_names.json", "w") as f:
    json.dump(class_names, f)

# 2. Class weights to handle imbalanced folders (computed from file counts, no extra decoding pass)
import os
counts = np.array([len(os.listdir(os.path.join(TRAIN_DIR, c))) for c in class_names])
train_labels = np.repeat(np.arange(num_classes), counts)
weights = compute_class_weight(class_weight="balanced",
                               classes=np.arange(num_classes), y=train_labels)
class_weights = dict(enumerate(weights))

AUTOTUNE = tf.data.AUTOTUNE
train_ds = train_ds.shuffle(1000).prefetch(AUTOTUNE)
val_ds = val_ds.prefetch(AUTOTUNE)

# 3. Build Transfer Learning Model (EfficientNetB0)
data_augmentation = models.Sequential([
    layers.RandomFlip("horizontal_and_vertical"),
    layers.RandomRotation(0.2),
    layers.RandomZoom(0.15),
    layers.RandomContrast(0.15),
])

base_model = tf.keras.applications.EfficientNetB0(
    include_top=False, weights="imagenet", input_shape=(224, 224, 3))
base_model.trainable = False

inputs = layers.Input(shape=(224, 224, 3))
x = data_augmentation(inputs)
x = base_model(x, training=False)
x = layers.GlobalAveragePooling2D()(x)
x = layers.BatchNormalization()(x)
x = layers.Dropout(0.3)(x)
outputs = layers.Dense(num_classes, activation="softmax")(x)
model = models.Model(inputs, outputs)

def make_callbacks(patience=5, best=None):
    # `best` lets stage 2 only overwrite the saved model if it beats stage 1
    return [
        callbacks.ModelCheckpoint("skin_model.keras", save_best_only=True, monitor="val_loss",
                                  initial_value_threshold=best),
        callbacks.EarlyStopping(patience=patience, restore_best_weights=True, monitor="val_loss"),
    ]

history = {}
def record(h, stage):
    for k, v in h.history.items():
        history.setdefault(k, []).extend([float(i) for i in v])
    history.setdefault("stage", []).extend([stage] * len(h.history["loss"]))
    with open("reports_history.json", "w") as f:
        json.dump(history, f)

# 4. Stage 1: Train Classification Head
print("\n--- Training Classification Head ---")
model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
              loss="sparse_categorical_crossentropy", metrics=["accuracy"])
record(model.fit(train_ds, validation_data=val_ds, epochs=5,
                 class_weight=class_weights, callbacks=make_callbacks()), 1)
best_val = min(history["val_loss"])

# 5. Stage 2: Fine-Tune Top Layers
print("\n--- Fine-Tuning Top Layers ---")
base_model.trainable = True
for layer in base_model.layers[:int(len(base_model.layers) * 0.5)]:
    layer.trainable = False
# keep BatchNorm layers frozen (standard practice; avoids the accuracy collapse seen with them unfrozen)
for layer in base_model.layers:
    if isinstance(layer, layers.BatchNormalization):
        layer.trainable = False
model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=1e-4),
              loss="sparse_categorical_crossentropy", metrics=["accuracy"])
record(model.fit(train_ds, validation_data=val_ds, epochs=15,
                 class_weight=class_weights, callbacks=make_callbacks(4, best_val)), 2)

print("Saved skin_model.keras and class_names.json. Now run: python evaluate.py")
