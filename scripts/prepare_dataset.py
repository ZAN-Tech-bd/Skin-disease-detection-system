"""Download the DermNet mirror (Hugging Face) and export it to dataset/train|test/<class>/*.jpg
Usage: python scripts/prepare_dataset.py [project_root] [--keep-raw]"""
import io, os, re, sys
from huggingface_hub import snapshot_download
import pyarrow.parquet as pq
from PIL import Image

_args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = _args[0] if _args else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
p = snapshot_download("Muzmmillcoste/dermnet", repo_type="dataset",
                      local_dir=os.path.join(ROOT, "_hf_raw"))
names = None
import json, glob
for split in ("train", "test"):
    for f in sorted(glob.glob(os.path.join(p, "data", f"{split}-*.parquet"))):
        pf = pq.ParquetFile(f)
        if names is None:
            meta = json.loads(pf.schema_arrow.metadata[b"huggingface"])
            names = meta["info"]["features"]["label"]["names"]
        for b in pf.iter_batches(batch_size=200):
            d = b.to_pydict()
            for img, lab in zip(d["image"], d["label"]):
                cls = names[lab]
                out = os.path.join(ROOT, "dataset", split, cls)
                os.makedirs(out, exist_ok=True)
                n = len(os.listdir(out))
                Image.open(io.BytesIO(img["bytes"])).convert("RGB").save(
                    os.path.join(out, f"{n:05d}.jpg"), quality=95)
        print("done", f, flush=True)

import shutil
if "--keep-raw" not in sys.argv:
    shutil.rmtree(os.path.join(ROOT, "_hf_raw"), ignore_errors=True)
print("Dataset ready in", os.path.join(ROOT, "dataset"))
