"""
Downloads CC0 HDRI & fabric PBR textures (1K JPG/HDR) from Poly Haven public API
into frontend/public/assets/ for RE:FIT 3D Interactive Studio.
"""
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HDRI_DIR = ROOT / "frontend" / "public" / "assets" / "hdri"
TEX_DIR = ROOT / "frontend" / "public" / "assets" / "textures"

HDRI_TARGETS = {
    "studio": "brown_photostudio_02",
    "studio_cool": "blue_photo_studio",
}

FABRIC_TARGETS = {
    "cotton": "cotton_jersey",
    "denim": "denim_fabric",
    "silk": "crepe_satin",
    "heavyCotton": "caban",
}


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "RE-FIT/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_file(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 1024:
        print(f"SKIP (exists): {dest.relative_to(ROOT)}")
        return
    req = urllib.request.Request(url, headers={"User-Agent": "RE-FIT/1.0"})
    with urllib.request.urlopen(req, timeout=45) as resp, open(dest, "wb") as f:
        f.write(resp.read())
    kb = dest.stat().st_size // 1024
    print(f"OK ({kb} KB): {dest.relative_to(ROOT)}")


def download_hdris() -> dict:
    manifest = {}
    for key, asset_id in HDRI_TARGETS.items():
        try:
            files = fetch_json(f"https://api.polyhaven.com/files/{asset_id}")
            hdri_info = files.get("hdri", {}).get("1k", {}).get("hdr")
            if not hdri_info:
                continue
            dest = HDRI_DIR / f"{asset_id}_1k.hdr"
            download_file(hdri_info["url"], dest)
            manifest[key] = f"/assets/hdri/{dest.name}"
        except Exception as exc:
            print(f"WARN HDRI {asset_id}: {exc}")
    return manifest


def download_fabrics() -> dict:
    manifest = {}
    for key, asset_id in FABRIC_TARGETS.items():
        try:
            files = fetch_json(f"https://api.polyhaven.com/files/{asset_id}")
            entry = {}
            for map_name, out_key in [("Diffuse", "map"), ("Rough", "roughnessMap"), ("nor_gl", "normalMap")]:
                slot = files.get(map_name, {}).get("1k", {})
                chosen = slot.get("jpg") or slot.get("png")
                if not chosen:
                    continue
                ext = "jpg" if slot.get("jpg") else "png"
                dest = TEX_DIR / key / f"{out_key}.{ext}"
                download_file(chosen["url"], dest)
                entry[out_key] = f"/assets/textures/{key}/{dest.name}"
            manifest[key] = entry
        except Exception as exc:
            print(f"WARN FABRIC {asset_id}: {exc}")
    return manifest


def main() -> None:
    hdri_manifest = download_hdris()
    fabric_manifest = download_fabrics()
    manifest_path = ROOT / "frontend" / "public" / "assets" / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source": "Poly Haven (CC0 1.0 Public Domain)",
        "hdris": hdri_manifest,
        "fabrics": fabric_manifest,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MANIFEST WRITTEN: {manifest_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
