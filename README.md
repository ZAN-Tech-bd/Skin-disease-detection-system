# Skin Disease Image Classifier

A deep-learning project that classifies a skin photo into one of **23 skin-condition categories** (DermNet), with a **Streamlit web app** where you drag & drop an image and see the predicted condition, confidence and the full probability breakdown.

> **Disclaimer:** educational / research prototype only. It is **not** a medical device and must not be used for diagnosis. Test accuracy is ~77 % (see [Results](#7-results)).

---

## Quick start – all steps in order

**Requirements:** [Git](https://git-scm.com/downloads) and **Python 3.10, 3.11 or 3.12** (64-bit). Run every command in a terminal (PowerShell / CMD on Windows, Terminal on Linux / macOS).

### Step 1 – Clone (download) the repository

```bash
git clone https://github.com/ZAN-Tech-bd/Skin-disease-detection-system.git
cd Skin-disease-detection-system
```

All following commands are run **inside this project folder**.

### Step 2 – Create the environment and install the packages

Creates a local `.venv` folder (your system Python stays untouched) and installs everything from `requirements.txt`.


| Windows     | Linux / macOS   |
| ------------- | ----------------- |
| `setup.bat` | `bash setup.sh` |

### Step 3 – Download and arrange the dataset

Downloads DermNet (~1.5 GB, ~10 min) and arranges it into `dataset/train/` and `dataset/test/`.


| Windows                                               | Linux / macOS                                 |
| ------------------------------------------------------- | ----------------------------------------------- |
| `.venv\Scripts\python.exe ml\prepare_dataset.py` | `.venv/bin/python ml/prepare_dataset.py` |

### Step 4 – Train the models

Trains the four models of the hybrid ensemble one after another (about **4 hours** on an NVIDIA RTX 3060 Ti; see section 5 for CPU-only PCs). Creates `models/*.pt` and `class_names.json`.


| Windows                                 | Linux / macOS                   |
| ----------------------------------------- | --------------------------------- |
| `.venv\Scripts\python.exe ml\train_all.py` | `.venv/bin/python ml/train_all.py` |

### Step 5 – Test the model and generate reports

Writes accuracy / precision / recall numbers and graphs into `reports/`.


| Windows                                | Linux / macOS                  |
| ---------------------------------------- | -------------------------------- |
| `.venv\Scripts\python.exe ml\evaluate.py` | `.venv/bin/python ml/evaluate.py` |

### Step 6 – Run the web app

Opens http://localhost:8501 (drag & drop an image to get a prediction).


| Windows       | Linux / macOS     |
| --------------- | ------------------- |
| `run_app.bat` | `bash run_app.sh` |

### Copy-paste (Windows)

```powershell
git clone https://github.com/ZAN-Tech-bd/Skin-disease-detection-system.git
cd Skin-disease-detection-system
setup.bat
.venv\Scripts\python.exe ml\prepare_dataset.py
.venv\Scripts\python.exe ml\train_all.py
.venv\Scripts\python.exe ml\evaluate.py
run_app.bat
```

### Copy-paste (Linux / macOS)

```bash
git clone https://github.com/ZAN-Tech-bd/Skin-disease-detection-system.git
cd Skin-disease-detection-system
bash setup.sh
.venv/bin/python ml/prepare_dataset.py
.venv/bin/python ml/train_all.py
.venv/bin/python ml/evaluate.py
bash run_app.sh
```

Already have the trained `models/` folder and `class_names.json` (copied from another PC)? Put them in the project folder, do Steps 1, 2 and 6, and skip Steps 3–4.

---

## Table of contents

1. [Project structure](#1-project-structure)
2. [Dataset](#2-dataset)
3. [Model and algorithms](#3-model-and-algorithms)
4. [Setup on any PC (.venv)](#4-setup-on-any-pc-venv)
5. [Train the model (on another PC)](#5-train-the-model-on-another-pc)
6. [Evaluate the model and generate reports](#6-evaluate-the-model-and-generate-reports)
7. [Results](#7-results)
8. [Run the web app and how to use it](#8-run-the-web-app-and-how-to-use-it)
9. [Troubleshooting](#9-troubleshooting)
10. [Improving accuracy](#10-improving-accuracy)

---

## 1. Project structure

```
Skin-disease-detection-system/
├── app/                         # web app (Streamlit)
│   ├── app.py                   #   photo upload / camera + "USB scanner" tab (live sensors, capture, prediction)
│   └── device.py                #   USB serial link to the ESP32-S3 scanner
├── ml/                          # model code (PyTorch)
│   ├── common.py                #   shared model / preprocessing / prediction code
│   ├── prepare_dataset.py       #   downloads dataset and builds dataset/train + dataset/test
│   ├── train.py                 #   trains ONE model -> models/<name>.pt
│   ├── train_all.py             #   trains all 4 ensemble models in sequence
│   └── evaluate.py              #   tests the ensemble on dataset/test -> reports/
├── hardware/                    # the handheld skin scanner device (see hardware/README.md)
│   ├── 3d_design/skin_scanner_case.stl   # 3D-printable case
│   └── firmware/skin_scanner/   #   ESP32-S3 CAM Arduino firmware (camera + sensors over USB)
├── dataset/                     # created by prepare_dataset.py (not in git)
│   ├── train/<class name>/*.jpg   13,223 images, 23 class folders
│   └── test/<class name>/*.jpg     2,334 images, 23 class folders
├── models/                      # trained models *.pt + ensemble.json weights (not in git)
├── reports/                     # graphs + metrics (created by evaluate.py)
├── class_names.json             # class order used by the model (created by train.py)
├── requirements.txt             # pinned Python packages
├── setup.bat / setup.sh         # one-command .venv creation + install (Windows / Linux-macOS)
└── run_app.bat / run_app.sh     # one-command app launcher
```

## 2. Dataset


| Item                                | Value                                                                                                                          |
| ------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Original dataset                    | **DermNet** – https://www.kaggle.com/datasets/shubhamgoel27/dermnet (Kaggle, free account needed)                             |
| Mirror used by `prepare_dataset.py` | https://huggingface.co/datasets/Muzmmillcoste/dermnet (MIT licence, **no login needed**, same 23 classes and train/test split) |
| Classes                             | 23 skin-condition categories                                                                                                   |
| Train images                        | 13,223 (80 % of them used to fit, 20 % held out as validation, `seed=42`)                                                      |
| Test images                         | 2,334 (never seen during training)                                                                                             |

The 23 classes: Acne and Rosacea · Actinic Keratosis / Basal Cell Carcinoma / other Malignant Lesions · Atopic Dermatitis · Bullous Disease · Cellulitis / Impetigo / Bacterial Infections · Eczema · Exanthems and Drug Eruptions · Hair Loss / Alopecia · Herpes / HPV / STDs · Light Diseases and Pigmentation Disorders · Lupus / Connective Tissue diseases · Melanoma / Nevi / Moles · Nail Fungus / Nail Disease · Poison Ivy / Contact Dermatitis · Psoriasis / Lichen Planus · Scabies / Lyme Disease / Infestations and Bites · Seborrheic Keratoses / Benign Tumors · Systemic Disease · Tinea / Ringworm / Candidiasis · Urticaria (Hives) · Vascular Tumors · Vasculitis · Warts / Molluscum / Viral Infections.

**Using the Kaggle version instead:** download and unzip it from the Kaggle link so that the folders look like `dataset/train/<class>/` and `dataset/test/<class>/`. Nothing else in the project changes.

HAM10000 (https://www.kaggle.com/datasets/kmader/skin-cancer-mnist-ham10000) also works if you sort its images into the same `train/` + `test/` class-folder layout.

## 3. Model and algorithms

### Hybrid ensemble (CNN + Transformer)

The final predictor is a **hybrid ensemble of four ImageNet-22k pre-trained networks** from two different architecture families. Each model is fine-tuned separately; at prediction time their class probabilities are combined by **weighted soft voting**.


| Model                                                         | Family                        | Params | Input | Test accuracy alone | Ensemble weight |
| --------------------------------------------------------------- | ------------------------------- | -------- | ------- | --------------------- | ----------------- |
| Swin-Base (`swin_base_patch4_window7_224.ms_in22k_ft_in1k`)   | Transformer (shifted windows) | 88 M   | 224   | 76.2 %              | 0.5             |
| Swin-Small (`swin_small_patch4_window7_224.ms_in22k_ft_in1k`) | Transformer                   | 50 M   | 224   | 74.3 %              | 0.3             |
| ConvNeXt-Tiny (`convnext_tiny.fb_in22k_ft_in1k`)              | Modern CNN                    | 28 M   | 224   | 72.2 %              | 0.1             |
| EfficientNetV2-S (`tf_efficientnetv2_s.in21k_ft_in1k`)        | CNN (NAS-designed)            | 21 M   | 288   | 68.7 %              | 0.1             |
| **Hybrid ensemble**                                           |                               |        |       | **77.3 %**          |                 |

The ensemble weights are chosen by a grid search that minimises log-loss on the **validation split only** (stored in `models/ensemble.json`). The test set is never used for any choice. Combining CNNs (local texture features) with Swin Transformers (global context) makes the models' errors partly independent, which is why the ensemble beats every single model.

### Training recipe (same for every model, `train.py`)


| Component                 | Detail                                                                                                                               |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Framework                 | PyTorch + [timm](https://github.com/huggingface/pytorch-image-models); CUDA GPU used automatically when available                    |
| Fine-tuning               | **All layers trained**, differential learning rates: backbone 1e-4, new classifier head 1e-3                                         |
| Optimiser                 | AdamW, weight decay 0.05, gradient clipping 2.0                                                                                      |
| LR schedule               | 1 epoch linear warm-up, then cosine decay                                                                                            |
| Augmentation (train only) | RandomResizedCrop (scale 0.5-1), horizontal + vertical flip, rotation +-20 degrees, TrivialAugmentWide, colour jitter, RandomErasing |
| Mixup / CutMix            | probability 0.8 (alpha 0.2 / 1.0) with label smoothing 0.1, soft-target cross-entropy                                                |
| Regularisation            | Dropout 0.3 before the classifier, stochastic depth 0.1                                                                              |
| Class imbalance           | Weighted sampling with weight 1/sqrt(class count)                                                                                    |
| EMA                       | Exponential moving average of the weights (decay up to 0.999); the better of raw / EMA weights is saved                              |
| Precision                 | Mixed precision (AMP, fp16) on GPU                                                                                                   |
| Validation                | 10 % stratified split of `dataset/train` (seed 42) picks the best epoch (early stopping patience 8)                                  |
| Inference                 | Test-time augmentation: average of the image and its horizontal flip, then weighted soft voting over the models                      |

### Accuracy history


| Version                                                                                     | Test accuracy |
| --------------------------------------------------------------------------------------------- | --------------- |
| 1. EfficientNetB0, TensorFlow, frozen backbone + partial fine-tune (first version, removed from the repo, see git history) | 50.9 %        |
| 2. ConvNeXt-Tiny, full fine-tune + Mixup/CutMix/EMA/TTA                                     | 72.2 %        |
| 3. **Hybrid ensemble of 4 models (current)**                                                | **77.3 %**    |

**Metrics reported:** accuracy, top-3 / top-5 accuracy, per-class precision / recall / F1, macro and weighted averages, confusion matrix, confidence histogram, training curves, model comparison chart.

## 4. Setup on any PC (.venv)

Requirements: **Python 3.10, 3.11 or 3.12** (64-bit) and ~6 GB free disk (packages) + ~3 GB for the dataset. Internet is needed for the first setup only.

Everything is installed into a local `.venv` folder so it never touches your system Python.

### Windows

```powershell
setup.bat
```

### Linux / macOS (or WSL / Git Bash)

```bash
bash setup.sh
```

Or manually (any OS):

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# Linux/macOS:  source .venv/bin/activate
pip install -r requirements.txt
```

All commands below can be run either with the venv **activated**, or by calling the venv Python directly (`.venv\Scripts\python.exe …` on Windows, `.venv/bin/python …` on Linux/macOS). The examples use the activated form (`python …`).

## 5. Train the model (on another PC)

Run everything from the project root folder.

**Step 1 – Clone the repository and set up** (see the Quick start above and section 4).

```bash
git clone https://github.com/ZAN-Tech-bd/Skin-disease-detection-system.git
cd Skin-disease-detection-system
setup.bat            # or: bash setup.sh
```

**Step 2 – Download and prepare the dataset** (~1.5 GB download, takes ~10 min):

```bash
python ml/prepare_dataset.py
```

This creates `dataset/train/` and `dataset/test/` with one folder per class. (Add `--keep-raw` to keep the downloaded parquet files in `_hf_raw/`; by default they are deleted.)

**Step 3 – Train all four models:**

```bash
python ml/train_all.py
```

Outputs: `models/convnext_tiny.pt`, `models/swin_small.pt`, `models/efficientnetv2_s.pt`, `models/swin_base.pt`, `class_names.json`, `reports/history_<model>.json`. Models that already exist in `models/` are skipped, so an interrupted run can simply be restarted. `python ml/train_all.py --epochs-scale 0.2` does a quick test run.

Train a single model (or your own choice from [timm](https://huggingface.co/timm)):

```bash
python ml/train.py --arch swin_base_patch4_window7_224.ms_in22k_ft_in1k --name swin_base --epochs 25 --batch 24
```

Pre-trained weights (~100-350 MB each) are downloaded automatically on first use.

Training time on an RTX 3060 Ti: ConvNeXt-Tiny ~50 min, Swin-Small ~60 min, EfficientNetV2-S ~75 min, Swin-Base ~65 min, **about 4 hours in total**. On a CPU-only PC it takes days: use a GPU PC, or `--epochs-scale 0.2`, or just copy the trained `models/` folder.

**GPU:** `setup.bat` / `setup.sh` detect an NVIDIA GPU (via `nvidia-smi`) and install the CUDA build of PyTorch automatically, on Windows and Linux alike. Check with:

```bash
.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"   # Windows
.venv/bin/python -c "import torch; print(torch.cuda.is_available())"            # Linux / macOS
```

It must print `True` for GPU training. On a PC without NVIDIA GPU training runs on CPU.

**Smaller experiments:** copy only 3-5 class folders into `dataset/train/` and `dataset/test/` (delete the rest); training then finishes in minutes. `class_names.json` is regenerated automatically.

**Step 4 – Evaluate** (section 6).

> `models/*.pt` is not stored in git (`.gitignore`). To use the same trained models on another PC, copy the whole `models/` folder and `class_names.json` into the project folder (skip training), or train again with the steps above.

## 6. Evaluate the model and generate reports

```bash
python ml/evaluate.py
```

Runs the model on `dataset/test/` and writes into `reports/`:


| File                        | Content                                                                 |
| ----------------------------- | ------------------------------------------------------------------------- |
| `summary.json`              | accuracy, top-3/top-5, macro & weighted precision/recall/F1             |
| `classification_report.txt` | per-class precision, recall, F1, support                                |
| `training_curves.png`       | accuracy/loss per epoch (train vs validation, fine-tuning start marked) |
| `confusion_matrix.png`      | 23 × 23 confusion matrix                                               |
| `per_class_metrics.png`     | precision / recall / F1 for every class                                 |
| `confidence_hist.png`       | model confidence for correct vs wrong predictions                       |
| `test_probs.npy`            | raw test probabilities                                                  |

## 7. Results

Final **hybrid ensemble**, evaluated on the **2,334 unseen test images** (flip TTA):


| Metric                           | Hybrid ensemble    | ConvNeXt-Tiny only | First version (TensorFlow) |
| ---------------------------------- | -------------------- | -------------------- | ---------------------------- |
| **Accuracy**                     | **77.3 %**         | 72.2 %             | 50.9 %                     |
| Top-3 accuracy                   | 91.9 %             | 88.6 %             | 73.0 %                     |
| Top-5 accuracy                   | 94.8 %             | 92.6 %             | 82.4 %                     |
| Macro precision / recall / F1    | 0.75 / 0.76 / 0.75 | 0.70 / 0.70 / 0.70 | 0.49 / 0.51 / 0.49         |
| Weighted precision / recall / F1 | 0.77 / 0.77 / 0.77 | 0.72 / 0.72 / 0.72 | 0.54 / 0.51 / 0.51         |
| Random-guess baseline            | 4.3 %              | 4.3 %              | 4.3 %                      |

Single models on the same test set: Swin-Base 76.2 %, Swin-Small 74.3 %, ConvNeXt-Tiny 72.2 %, EfficientNetV2-S 68.7 % (see `reports/model_comparison.png`).

Per-class F1 of the ensemble (test set):


| Best                                 | F1   | Weakest                           | F1   |
| -------------------------------------- | ------ | ----------------------------------- | ------ |
| Acne and Rosacea                     | 0.90 | Lupus / Connective Tissue         | 0.59 |
| Urticaria (Hives)                    | 0.89 | Cellulitis / Impetigo / Bacterial | 0.60 |
| Melanoma / Nevi / Moles              | 0.84 | Exanthems and Drug Eruptions      | 0.65 |
| Nail Fungus / Nail Disease           | 0.83 | Light Diseases / Pigmentation     | 0.71 |
| Seborrheic Keratoses / Benign Tumors | 0.78 | Bullous Disease                   | 0.75 |

Full table: `reports/classification_report.txt`. Graphs: `reports/*.png`.

![Model comparison](reports/model_comparison.png)
![Training curves](reports/training_curves.png)
![Confusion matrix](reports/confusion_matrix.png)
![Per-class metrics](reports/per_class_metrics.png)

**How to read it:** many DermNet classes look alike (for example eczema, atopic dermatitis and psoriasis), so exact-match accuracy is ~77 %, but the correct disease is among the top-3 guesses ~92 % of the time. The app therefore shows the top result plus the next two possibilities. Treat low-confidence results as unreliable. This is a research prototype, not a medical device.

## 8. Run the web app and how to use it

The app needs the `models/` folder and `class_names.json` in the project folder (created by training, section 5).

**Start the app**


| OS                | Command                |
| ------------------- | ------------------------ |
| Windows           | `run_app.bat`          |
| Linux / macOS     | `bash run_app.sh`      |
| Any (venv active) | `streamlit run app/app.py` |

Your browser opens **http://localhost:8501**. (If not, open that address manually. Stop the app with `Ctrl+C` in the terminal.)

**Use it**

1. Wait for the **Skin Check** page to load (first start loads the model, a few seconds).
2. **Drag & drop** a `.jpg`, `.jpeg` or `.png` image onto the upload box, or click it to browse. On a laptop, switch on **Use camera instead** to take a photo directly (the browser asks for camera permission only then).
3. A single result card names the **most likely skin condition** in plain words with a short explanation and a confidence label:
   - green, **High confidence** (70 % or more);
   - amber, **Medium confidence** (40–69 %);
   - red, **Low confidence** (below 40 %). The app asks for a clearer photo.
4. **Other possibilities** shows the next two likely conditions. Open **See all conditions** for the chart of all 23 classes.
5. Upload another image to test again. Results update instantly.

The layout is responsive and works on phones, tablets and desktops, in light or dark mode.

**Use the USB scanner (ESP32-S3 CAM device)**

1. Build the device and flash the firmware: [hardware/README.md](hardware/README.md).
2. Plug it into the PC with a USB cable and open the **USB scanner** tab.
3. Pick the port, press **Connect**: live skin temperature, humidity, light and UV values appear and refresh every second.
4. Press **Take photo and analyse**: the device lights its LED, sends a photo over USB and the model shows the result below the sensor values.

**Tips for good photos:** sharp focus, good light, the affected skin filling most of the frame, no heavy filters.

**Use from other devices (phone, tablet, another PC) on the same Wi-Fi:** `run_app.bat` / `run_app.sh` already listen on all network interfaces. Find this PC's IP (`ipconfig` on Windows, `ip a` on Linux) and open `http://<this-pc-ip>:8501` on the other device. Allow Python through the firewall if Windows asks. Browsers allow the in-page camera only on `localhost` or HTTPS, so on a phone use *Upload* (it can pick from the phone's camera) instead of the camera toggle.

## 9. Troubleshooting


| Problem                                                   | Fix                                                                                                                                                                                                                    |
| ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `python` not found / old Python                           | Install Python 3.10–3.12 (64-bit); on Windows tick "Add to PATH"                                                                                                                                                      |
| App error: model files not found                          | Run `python ml/train.py` first, or copy the `models/` folder + `class_names.json` into the project folder                                                                                                                 |
| `No such file or directory: dataset/train`                | Run `python ml/prepare_dataset.py` from the project root                                                                                                                                                          |
| Training is slow / `torch.cuda.is_available()` is `False` | No NVIDIA GPU, or the CPU build of PyTorch was installed. Re-run `setup.bat` / `setup.sh` on the GPU PC, or install the CUDA build: `pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128` |
| `The paging file is too small` (Windows)                  | Windows ran out of virtual memory. Close other heavy programs or stop leftover Python processes (`Get-Process python`), and/or enlarge the page file (System > Advanced > Performance > Virtual memory)                |
| `CUDA out of memory`                                      | `train_all.py` retries automatically with half the batch size; for a single model use e.g. `python ml/train.py --batch 8`                                                                                                 |
| Port 8501 busy                                            | `streamlit run app/app.py --server.port 8502`                                                                                                                                                                              |
| Hugging Face download is slow / interrupted               | Run `prepare_dataset.py` again; downloaded files are resumed                                                                                                                                                           |

## 10. Improving accuracy

- Add more models to the ensemble (for example `eva02` / `beit_base` / a 384-px Swin): train with `train.py --arch ... --name ...`, then `python ml/evaluate.py` re-tunes the weights automatically.
- Use higher resolution (`--size 288` for CNNs) or train longer (`--epochs 50`).
- Train on train + validation data for the final model once the recipe is fixed.
- Merge confusing classes, or add more data (e.g. HAM10000 for pigmented lesions).
- For a real clinical-grade system: clinically validated datasets, patient-level splits and expert evaluation are required.
