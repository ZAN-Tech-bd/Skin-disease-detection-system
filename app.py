import json
import numpy as np
import pandas as pd
import streamlit as st
import tensorflow as tf
from PIL import Image

st.set_page_config(page_title="Skin Disease Classifier", layout="centered")

@st.cache_resource
def load_assets():
    model = tf.keras.models.load_model("skin_model.keras")
    with open("class_names.json", "r") as f:
        class_names = json.load(f)
    return model, class_names

model, class_names = load_assets()

st.title("Skin Disease Image Classifier")
st.write("Upload (or drag & drop) a skin image (JPG or PNG) to analyze and view model predictions.")

uploaded_file = st.file_uploader("Choose an image...", type=["jpg", "jpeg", "png"])

if uploaded_file is not None:
    image = Image.open(uploaded_file).convert("RGB")
    st.image(image, caption="Uploaded Image", use_container_width=True)

    # EfficientNetB0 in Keras has built-in rescaling: feed 224x224, [0, 255] float32
    img_array = np.expand_dims(np.array(image.resize((224, 224)), dtype=np.float32), axis=0)

    with st.spinner("Analyzing image..."):
        predictions = model.predict(img_array, verbose=0)[0]

    top_idx = int(np.argmax(predictions))
    predicted_class = class_names[top_idx]
    confidence = float(predictions[top_idx]) * 100

    st.subheader("Prediction Result")
    if confidence >= 70.0:
        st.success(f"**Detected Condition:** {predicted_class} ({confidence:.2f}% confidence)")
    else:
        st.warning(f"**Possible Condition:** {predicted_class} ({confidence:.2f}% confidence — low certainty, consider retaking a clearer photo)")

    st.subheader("Top 5 Predictions")
    top5 = np.argsort(predictions)[::-1][:5]
    st.table(pd.DataFrame({"Condition": [class_names[i] for i in top5],
                           "Probability (%)": [round(float(predictions[i]) * 100, 2) for i in top5]}))

    st.subheader("Class Probability Breakdown")
    st.bar_chart(pd.Series({class_names[i]: float(predictions[i]) for i in range(len(class_names))}))

    st.caption("Disclaimer: For educational and research prototyping only. Not a substitute for professional medical diagnosis.")
