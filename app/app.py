import io
import os
import sys

import numpy as np
import streamlit as st
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ml"))
import common  # noqa: E402
from device import DeviceLink, list_ports  # noqa: E402

st.set_page_config(page_title="Skin Check", page_icon=":material/dermatology:", layout="centered")

# Plain-language names for the 23 DermNet classes: (short name, one-line explanation)
FRIENDLY = {
    "Acne and Rosacea Photos": ("Acne / Rosacea", "Pimples, clogged pores or facial redness."),
    "Actinic Keratosis Basal Cell Carcinoma and other Malignant Lesions": ("Sun damage / skin cancer signs", "Rough sun-damaged patches or possible skin cancer. See a doctor."),
    "Atopic Dermatitis Photos": ("Atopic dermatitis", "Dry, itchy, inflamed skin."),
    "Bullous Disease Photos": ("Blistering disease", "Large fluid-filled blisters."),
    "Cellulitis Impetigo and other Bacterial Infections": ("Bacterial skin infection", "Red, warm, swollen or crusted skin."),
    "Eczema Photos": ("Eczema", "Itchy, dry, red or scaly skin."),
    "Exanthems and Drug Eruptions": ("Rash / drug reaction", "Widespread rash, often from a virus or medicine."),
    "Hair Loss Photos Alopecia and other Hair Diseases": ("Hair loss", "Thinning hair or bald patches."),
    "Herpes HPV and other STDs Photos": ("Herpes / HPV / STD-related", "Sores or growths linked to viral infections."),
    "Light Diseases and Disorders of Pigmentation": ("Pigmentation / light-related", "Skin colour changes or sun sensitivity."),
    "Lupus and other Connective Tissue diseases": ("Lupus / connective tissue", "Autoimmune conditions that can affect skin."),
    "Melanoma Skin Cancer Nevi and Moles": ("Mole / melanoma", "Moles or possible melanoma. Have changing moles checked."),
    "Nail Fungus and other Nail Disease": ("Nail fungus / nail disease", "Thick, discoloured or brittle nails."),
    "Poison Ivy Photos and other Contact Dermatitis": ("Contact dermatitis", "Rash caused by touching an irritant or allergen."),
    "Psoriasis pictures Lichen Planus and related diseases": ("Psoriasis / lichen planus", "Scaly plaques or itchy flat bumps."),
    "Scabies Lyme Disease and other Infestations and Bites": ("Scabies / bites / Lyme", "Itchy burrows, insect bites or tick-related rash."),
    "Seborrheic Keratoses and other Benign Tumors": ("Benign growth", "Harmless warty or waxy skin growths."),
    "Systemic Disease": ("Skin sign of body-wide illness", "Skin changes linked to an internal condition."),
    "Tinea Ringworm Candidiasis and other Fungal Infections": ("Fungal infection", "Ringworm, athlete's foot or yeast infection."),
    "Urticaria Hives": ("Hives (urticaria)", "Raised, itchy welts that come and go."),
    "Vascular Tumors": ("Vascular growth", "Birthmarks or blood-vessel growths."),
    "Vasculitis Photos": ("Vasculitis", "Inflamed blood vessels causing purple spots."),
    "Warts Molluscum and other Viral Infections": ("Warts / molluscum", "Small viral skin bumps."),
}

CSS = """
<style>
#MainMenu, footer, header [data-testid="stToolbar"] {visibility: hidden;}
.block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 780px;}
.title {font-size: 1.9rem; font-weight: 700; margin: 0;}
.sub {opacity: .65; margin: .15rem 0 1.2rem 0;}
.result {border-radius: 18px; padding: 1.4rem 1.3rem; margin: 1rem 0; border: 1px solid rgba(128,128,128,.25);}
.result.high {background: rgba(15,118,110,.12); border-color: rgba(15,118,110,.5);}
.result.mid  {background: rgba(217,119,6,.12);  border-color: rgba(217,119,6,.5);}
.result.low  {background: rgba(220,38,38,.10);  border-color: rgba(220,38,38,.45);}
.label {font-size: .8rem; text-transform: uppercase; letter-spacing: .08em; opacity: .65;}
.name {font-size: 1.7rem; font-weight: 700; line-height: 1.2; margin: .2rem 0;}
.desc {opacity: .8; margin-bottom: .6rem;}
.pill {display: inline-block; font-size: .85rem; font-weight: 600; padding: .2rem .7rem; border-radius: 99px; background: rgba(128,128,128,.18);}
.row {margin: .55rem 0;}
.row .t {display: flex; justify-content: space-between; font-size: .95rem; margin-bottom: .2rem;}
.bar {height: 8px; border-radius: 8px; background: rgba(128,128,128,.2); overflow: hidden;}
.bar > div {height: 100%; border-radius: 8px; background: #0F766E;}
.sensor {border-radius: 14px; padding: .6rem .9rem; border: 1px solid rgba(128,128,128,.25); margin-bottom: .5rem;}
.sensor .k {font-size: .72rem; text-transform: uppercase; letter-spacing: .06em; opacity: .6;}
.sensor .v {font-size: 1.35rem; font-weight: 700;}
.note {font-size: .8rem; opacity: .6; margin-top: 1.5rem; text-align: center;}
[data-testid="stImage"] img {border-radius: 14px; max-height: 360px; object-fit: contain;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_resource(show_spinner="Loading model…")
def load_assets():
    members, class_names = common.load_ensemble()
    return members, class_names


def friendly(name):
    return FRIENDLY.get(name, (name, ""))


@st.cache_resource
def get_link():
    return DeviceLink()


def show_result(image):
    """Run the ensemble on a PIL image and render the result card."""
    st.image(image, use_container_width=True)

    with st.spinner("Analyzing…"):
        probs = common.predict_image(models, image)

    order = np.argsort(probs)[::-1]
    top = int(order[0])
    conf = float(probs[top]) * 100
    name, desc = friendly(class_names[top])

    if conf >= 70:
        level, cls = "High confidence", "high"
    elif conf >= 40:
        level, cls = "Medium confidence", "mid"
    else:
        level, cls = "Low confidence", "low"

    st.markdown(
        f'<div class="result {cls}"><div class="label">Most likely</div>'
        f'<div class="name">{name}</div><div class="desc">{desc}</div>'
        f'<span class="pill">{conf:.0f}% · {level}</span></div>',
        unsafe_allow_html=True,
    )
    if cls == "low":
        st.caption("The model is unsure. Try a sharper, well-lit, closer photo.")

    st.markdown("**Other possibilities**")
    rows = ""
    for i in order[1:3]:
        n, _ = friendly(class_names[int(i)])
        p = float(probs[int(i)]) * 100
        rows += f'<div class="row"><div class="t"><span>{n}</span><span>{p:.0f}%</span></div><div class="bar"><div style="width:{p:.1f}%"></div></div></div>'
    st.markdown(rows, unsafe_allow_html=True)

    with st.expander("See all conditions"):
        st.bar_chart({friendly(class_names[i])[0]: float(probs[i]) for i in range(len(class_names))}, horizontal=True)


# (key, label, unit, decimals)
SENSOR_FIELDS = [
    ("skin_temp_c", "Skin temperature", "°C", 1),
    ("ambient_ir_c", "IR ambient", "°C", 1),
    ("air_temp_c", "Air temperature", "°C", 1),
    ("humidity_pct", "Humidity", "%", 0),
    ("light_lux", "Light", "lx", 0),
    ("uv_index", "UV index", "", 1),
]


def sensor_cards(data):
    """Grid of sensor readings; a missing / null value shows an em dash."""
    cols = st.columns(3)
    for n, (key, label, unit, dec) in enumerate(SENSOR_FIELDS):
        v = data.get(key)
        text = "—" if v is None else f"{v:.{dec}f} {unit}".strip()
        cols[n % 3].markdown(f'<div class="sensor"><div class="k">{label}</div><div class="v">{text}</div></div>',
                             unsafe_allow_html=True)


@st.fragment(run_every=1)
def live_sensors():
    """Refreshes by itself once a second without re-running the model."""
    link = get_link()
    if not link.connected:
        st.info("Scanner not connected.")
        return
    if link.sensors:
        sensor_cards(link.sensors)
    else:
        st.caption("Waiting for the first sensor reading…")


def device_tab():
    link = get_link()
    ports = list_ports()
    names = [p for p, _ in ports]
    desc = dict(ports)

    c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="bottom")
    port = c1.selectbox("USB port", names, format_func=lambda p: f"{p} – {desc[p]}",
                        index=0 if names else None, placeholder="No serial port found – plug in the scanner")
    if link.connected:
        if c2.button("Disconnect", use_container_width=True):
            link.disconnect()
            st.rerun()
    else:
        if c2.button("Connect", type="primary", use_container_width=True, disabled=port is None):
            try:
                link.connect(port)
                st.rerun()
            except Exception as e:
                st.error(f"Could not open {port}: {e}  (close the Arduino Serial Monitor if it is open)")
    c3.button("Rescan", use_container_width=True)

    if link.error and not link.connected:
        st.warning(link.error)
    if link.connected and link.hello and not link.hello.get("camera", True):
        st.warning("The scanner reports that its camera did not start. Check the camera pins in hardware/firmware/skin_scanner/config.h.")

    live_sensors()

    if link.connected:
        st.toggle("Light on", key="dev_led", help="White LED that lights the skin",
                  on_change=lambda: link.set_led(255 if st.session_state["dev_led"] else 0))
        if st.button(":material/photo_camera: Take photo and analyse", type="primary", use_container_width=True):
            try:
                with st.spinner("Taking photo…"):
                    jpeg = link.capture()
                st.session_state["device_shot"] = (jpeg, dict(link.sensors))
            except Exception as e:
                st.session_state.pop("device_shot", None)
                st.error(str(e))

    shot = st.session_state.get("device_shot")
    if shot:
        jpeg, sensors_at_shot = shot
        if sensors_at_shot.get("skin_temp_c") is not None:
            st.caption(f"Skin temperature at the moment of the photo: {sensors_at_shot['skin_temp_c']:.1f} °C")
        show_result(Image.open(io.BytesIO(jpeg)))


try:
    models, class_names = load_assets()
except Exception:
    st.error("Model files not found in `models/`. Train first with `python ml/train_all.py` (see README).")
    st.stop()

st.markdown('<p class="title"><svg xmlns="http://www.w3.org/2000/svg" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#0F766E" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-4px;margin-right:8px"><path d="M12 3l8 3v6c0 4.5-3.2 8-8 9-4.8-1-8-4.5-8-9V6z"/><path d="M12 8v6M9 11h6"/></svg>Skin Check</p>', unsafe_allow_html=True)
st.markdown('<p class="sub">Add a clear photo of the skin area, or use the USB scanner, to see the most likely condition.</p>', unsafe_allow_html=True)

tab_photo, tab_device = st.tabs([":material/upload: Photo", ":material/sensors: USB scanner"])

with tab_photo:
    file = st.file_uploader("Drag & drop or browse", type=["jpg", "jpeg", "png"], label_visibility="collapsed")
    shot = None
    if st.toggle(":material/photo_camera: Use camera instead"):
        shot = st.camera_input("Take a photo", label_visibility="collapsed")
    source = file or shot
    if source is not None:
        show_result(Image.open(source))

with tab_device:
    device_tab()

st.markdown('<p class="note">For education and research only. Not a medical diagnosis. '
            'See a doctor for any skin concern.</p>', unsafe_allow_html=True)
