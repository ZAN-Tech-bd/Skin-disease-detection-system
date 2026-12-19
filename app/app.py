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
:root{--brand:#0f766e;--brand2:#14b8a6;--card:rgba(128,128,128,.07);--line:rgba(128,128,128,.22);--mute:rgba(128,128,128,.95)}
#MainMenu, footer, header [data-testid="stToolbar"] {visibility: hidden;}
.block-container {padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1040px;}
.hero{display:flex;align-items:center;gap:14px;padding:1.1rem 1.3rem;border-radius:20px;color:#fff;margin-bottom:1rem;
  background:linear-gradient(120deg,#0f766e 0%,#0e9488 55%,#2dd4bf 100%);box-shadow:0 8px 24px rgba(15,118,110,.25)}
.hero svg{width:38px;height:38px;flex:none}
.hero .t{font-size:1.65rem;font-weight:750;line-height:1.1}.hero .s{opacity:.9;font-size:.95rem;margin-top:.15rem}
.chips{display:flex;flex-wrap:wrap;gap:.5rem;margin:.2rem 0 1rem}
.chip{display:inline-flex;align-items:center;gap:.4rem;font-size:.82rem;font-weight:600;padding:.3rem .75rem;border-radius:99px;border:1px solid var(--line);background:var(--card)}
.chip i{width:8px;height:8px;border-radius:50%;background:#9aa9ae;display:inline-block}
.chip.ok i{background:#16a34a}.chip.warn i{background:#d97706}.chip.bad i{background:#dc2626}
.sensor{border-radius:18px;padding:.9rem 1.1rem;border:1px solid var(--line);background:var(--card);margin-bottom:.7rem}
.sensor .k{display:flex;align-items:center;gap:.5rem;font-size:.74rem;text-transform:uppercase;letter-spacing:.07em;color:var(--mute)}
.sensor .k svg{width:18px;height:18px}
.sensor .v{font-size:2.3rem;font-weight:750;line-height:1.15;margin-top:.15rem}.sensor .v small{font-size:1rem;font-weight:500;color:var(--mute)}
.sensor .h{font-size:.8rem;color:var(--mute);min-height:1rem}
.step{display:flex;align-items:center;gap:.7rem;border-radius:16px;padding:.8rem 1rem;border:1px dashed var(--line);margin:.4rem 0}
.step svg{width:22px;height:22px;flex:none;color:var(--brand)}
.step.go{border-style:solid;border-color:var(--brand);background:rgba(15,118,110,.1)}
.result {border-radius: 20px; padding: 1.4rem 1.4rem; margin: 1rem 0; border: 1px solid var(--line);}
.result.high {background: rgba(15,118,110,.12); border-color: rgba(15,118,110,.5);}
.result.mid  {background: rgba(217,119,6,.12);  border-color: rgba(217,119,6,.5);}
.result.low  {background: rgba(220,38,38,.10);  border-color: rgba(220,38,38,.45);}
.label {font-size: .78rem; text-transform: uppercase; letter-spacing: .08em; opacity: .65;}
.name {font-size: 1.8rem; font-weight: 750; line-height: 1.2; margin: .2rem 0;}
.desc {opacity: .8; margin-bottom: .7rem;}
.pill {display: inline-block; font-size: .85rem; font-weight: 600; padding: .25rem .8rem; border-radius: 99px; background: rgba(128,128,128,.18);}
.row {margin: .55rem 0;}
.row .t {display: flex; justify-content: space-between; font-size: .95rem; margin-bottom: .2rem;}
.bar {height: 8px; border-radius: 8px; background: rgba(128,128,128,.2); overflow: hidden;}
.bar > div {height: 100%; border-radius: 8px; background: linear-gradient(90deg,#0f766e,#2dd4bf);}
.note {font-size: .8rem; opacity: .6; margin-top: 1.5rem; text-align: center;}
[data-testid="stImage"] img {border-radius: 16px; max-height: 420px; object-fit: contain;}
.stTabs [data-baseweb="tab-list"]{gap:.4rem}
.stTabs [data-baseweb="tab"]{border-radius:12px;padding:.5rem 1rem}
.stButton>button{border-radius:12px;font-weight:600}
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


def _icon(path, color="currentColor"):
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round">{path}</svg>')


ICON_HEART = _icon('<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8z"/>', "#e11d48")
ICON_DROP = _icon('<path d="M12 2.7s7 6.6 7 11.3a7 7 0 0 1-14 0c0-4.7 7-11.3 7-11.3z"/>', "#2563eb")
ICON_THERMO = _icon('<path d="M14 14.8V4a2 2 0 0 0-4 0v10.8a4 4 0 1 0 4 0z"/>', "#f97316")
ICON_HAND = _icon('<path d="M12 22a6 6 0 0 0 6-6V9a2 2 0 0 0-4 0v-3a2 2 0 0 0-4 0v1a2 2 0 0 0-4 0v9a6 6 0 0 0 6 6z"/>')
ICON_CLOCK = _icon('<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>')
ICON_CHECK = _icon('<path d="M22 11.1V12a10 10 0 1 1-5.9-9.1"/><path d="M22 4L12 14l-3-3"/>')


def metric(label, value, unit="", hint="", icon=""):
    unit_html = f" <small>{unit}</small>" if unit and value != "—" else ""
    return (f'<div class="sensor"><div class="k">{icon}{label}</div><div class="v">{value}{unit_html}</div>'
            f'<div class="h">{hint}</div></div>')


def chip(text, state="ok"):
    return f'<span class="chip {state}"><i></i>{text}</span>'


@st.fragment(run_every=0.4)
def live_panel():
    """Live camera feed + heart rate / SpO2 / ECG. Refreshes by itself without re-running the model.
    Hold the push button 3 s (focus beep), release -> photo is taken and analysed."""
    link = get_link()
    if not link.connected:
        st.info("Scanner not connected. Plug in the USB cable, pick the port above and press Connect.", icon=":material/usb:")
        return

    # button released after a 3 s hold -> take the full-size photo and send it to the model
    if link.shot_pending:
        link.shot_pending = False
        try:
            jpeg = link.capture()
            st.session_state["device_shot"] = (jpeg, dict(link.sensors))
            st.rerun(scope="app")
        except Exception as e:
            st.error(str(e))

    # double-click on the device button (or New measurement) -> clear the old photo / result for the next person
    if link.reset_pending:
        link.reset_pending = False
        st.session_state.pop("device_shot", None)
        st.rerun(scope="app")

    d = link.sensors
    heart_ok = d.get("max30102_ok", True)
    mstate = d.get("state", "ready")
    res = link.result if mstate == "done" else None
    chips = [chip("Scanner connected"),
             chip("Camera ready" if link.hello.get("camera", True) else "Camera error", "ok" if link.hello.get("camera", True) else "bad"),
             chip("Heart sensor ready" if heart_ok else "Heart sensor not found", "ok" if heart_ok else "warn"),
             chip("ECG electrodes on" if not d.get("ecg_leads_off", True) else "ECG electrodes off",
                  "ok" if not d.get("ecg_leads_off", True) else "warn")]
    st.markdown('<div class="chips">' + "".join(chips) + "</div>", unsafe_allow_html=True)

    cam, side = st.columns([3, 2], gap="medium")
    with cam:
        state = link.button
        cam_on = st.toggle(":material/videocam: Show live camera", key="cam_on")
        if cam_on or state in ("down", "focus"):          # live view only while the camera is in use
            try:
                st.image(link.capture(timeout=3, cmd="FRAME"), use_container_width=True)
            except Exception:
                st.caption("Waiting for camera frame…")
        else:
            st.caption("Camera is off. It turns on when you hold the device button, or switch it on above.")
        if state == "focus":
            st.markdown(f'<div class="step go">{ICON_CHECK}<div><b>Focused.</b> Release the button to take the photo.</div></div>', unsafe_allow_html=True)
        elif state == "down":
            st.markdown(f'<div class="step go">{ICON_CLOCK}<div><b>Keep holding…</b> wait for the beep (3 seconds).</div></div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="step">{ICON_HAND}<div><b>Photo:</b> hold the device button for 3 seconds until it beeps, then release.<br>'
                        f'<b>Next person:</b> double-click the button.</div></div>', unsafe_allow_html=True)
    with side:
        if mstate == "done":
            st.markdown(chip("Measurement complete – values are fixed", "ok"), unsafe_allow_html=True)
            bpm, spo2, hint = d.get("res_bpm"), d.get("res_spo2"), "Final result"
        else:
            bpm = d.get("max_bpm")
            if bpm is None and not heart_ok:
                bpm = d.get("pulse_bpm")                  # fall back to the Pulse Sensor
            spo2 = d.get("spo2")
            ir = d.get("max_ir")
            if not heart_ok:
                hint = ""
            elif mstate == "measuring":
                hint = "Measuring… keep your finger still"
            else:
                hint = "Hold a fingertip over the sensor window" + (f" (signal {ir:,.0f})" if ir else "")
            if mstate == "measuring":
                st.progress(int(d.get("progress", 0)), text="Measuring")
        st.markdown(metric("Heart rate", "—" if bpm is None else f"{bpm:.0f}", "bpm", hint, ICON_HEART), unsafe_allow_html=True)
        st.markdown(metric("Oxygen (SpO₂)", "—" if spo2 is None else f"{spo2:.0f}", "%", "Approximate, not a medical value", ICON_DROP), unsafe_allow_html=True)
        tc = d.get("temp_c")
        if tc is None:
            t_hint = "Temperature sensor not detected"
        else:
            t_hint = "Warm: skin contact" if d.get("temp_hot") else "Touch the sensor with a finger and wait a few seconds"
        st.markdown(metric("Body temperature", "—" if tc is None else f"{tc:.1f}", "°C", t_hint, ICON_THERMO), unsafe_allow_html=True)
        if mstate == "done" and st.button(":material/restart_alt: New measurement", use_container_width=True, key="new_meas"):
            link.reset()

    st.markdown("**ECG**")
    if res and res.get("ecg"):
        st.line_chart(res["ecg"], height=170, color="#0f766e")
        st.caption("Saved 5-second ECG from this measurement.")
    elif d.get("ecg_leads_off", True):
        st.caption("Attach the ECG electrodes to see the waveform.")
    elif link.ecg:
        st.line_chart(list(link.ecg)[-750:], height=170, color="#0f766e")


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

    live_panel()

    if link.connected:
        if st.button(":material/photo_camera: Take photo now", use_container_width=True, help="Same as holding the device button for 3 seconds and releasing"):
            try:
                with st.spinner("Taking photo…"):
                    jpeg = link.capture()
                st.session_state["device_shot"] = (jpeg, dict(link.sensors))
            except Exception as e:
                st.session_state.pop("device_shot", None)
                st.error(str(e))

    shot = st.session_state.get("device_shot")
    if shot:
        jpeg, _ = shot
        st.markdown("### Result")
        show_result(Image.open(io.BytesIO(jpeg)))


try:
    models, class_names = load_assets()
except Exception:
    st.error("Model files not found in `models/`. Train first with `python ml/train_all.py` (see README).")
    st.stop()

st.markdown(f'''<div class="hero">{_icon('<path d="M12 3l8 3v6c0 4.5-3.2 8-8 9-4.8-1-8-4.5-8-9V6z"/><path d="M12 8v6M9 11h6"/>', "#fff")}
<div><div class="t">Skin Check</div><div class="s">Scan a skin area, watch heart rate, oxygen and ECG, and get an AI suggestion.</div></div></div>''', unsafe_allow_html=True)

tab_device, tab_photo = st.tabs([":material/sensors: Live scanner", ":material/upload: Upload a photo"])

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
