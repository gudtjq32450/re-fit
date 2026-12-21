import csv
import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalog.models import Category, Item, ItemTag, StyleTag
from apps.studio.models import GarmentModel, Material, Preset

DATA_DIR = Path(__file__).resolve().parents[4] / "data"

GARMENT_MODELS = [
    {"code": "tshirt", "name": "티셔츠", "glb": "", "version": "1.0"},
    {"code": "hoodie", "name": "후디", "glb": "", "version": "1.0"},
    {"code": "jacket", "name": "재킷", "glb": "", "version": "1.0"},
    {"code": "dress", "name": "원피스", "glb": "", "version": "1.0"},
    {"code": "pants", "name": "팬츠", "glb": "", "version": "1.0"},
]

TYPE_TO_MODEL = {
    "TSHIRT": "tshirt",
    "SWEATSHIRT": "hoodie",
    "HOODIE": "hoodie",
    "WINDBREAKER": "jacket",
    "PADDING": "jacket",
    "COAT": "jacket",
}


class Command(BaseCommand):
    help = "Loads 2026-12-21 v1 catalog (544+ items), 5 garment models, 6 materials, and presets"

    def add_arguments(self, parser):
        parser.add_argument("--kaggle-csv", type=str, default="")
        parser.add_argument("--limit", type=int, default=600)

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Garment base models (5 types)
        models_map = {}
        for m in GARMENT_MODELS:
            obj, _ = GarmentModel.objects.update_or_create(code=m["code"], defaults=m)
            models_map[m["code"]] = obj

        # 2. Materials (6 fabrics with Poly Haven CC0 texture paths)
        fabrics_data = json.loads((DATA_DIR / "seed_fabrics.json").read_text(encoding="utf-8"))
        materials_map = {}
        for f in fabrics_data:
            obj, _ = Material.objects.update_or_create(
                code=f["id"],
                defaults={
                    "name": f["name"],
                    "texture": f.get("pbr_textures", {}),
                    "composition": f.get("fiber_taxonomy", "미상"),
                    "gsm_weight": f.get("gsm_weight", 200),
                },
            )
            materials_map[f["id"]] = obj

        # 3. Supported presets (5 models x 6 materials = 30)
        preset_count = 0
        for model in models_map.values():
            for mat in materials_map.values():
                Preset.objects.update_or_create(
                    model=model,
                    material=mat,
                    version="1.0",
                    defaults={
                        "allowed_sizes": ["XS", "S", "M", "L", "XL", "2XL", "3XL"],
                        "allowed_colors": [
                            "black", "navy", "white", "cream", "charcoal",
                            "khaki", "burgundy", "indigo", "gray",
                        ],
                        "allowed_lighting": ["studio", "daylight", "fluorescent", "night", "streetlight"],
                    },
                )
                preset_count += 1

        # 4. Catalog items (544 structured seed items)
        garments_data = json.loads((DATA_DIR / "seed_garments_544.json").read_text(encoding="utf-8"))
        item_count = 0
        for g in garments_data:
            parent_cat, _ = Category.objects.get_or_create(parent=None, name=g["parent_style"])
            sub_cat, _ = Category.objects.get_or_create(parent=parent_cat, name=g["style_name"])
            item, created = Item.objects.get_or_create(
                source="refit_seed",
                external_id=g["external_id"],
                defaults={
                    "category": sub_cat,
                    "name": g["title"],
                    "image": "",
                    "rights": {"license": "Project-Internal", "public_display": True},
                    "attributes": {
                        "garment_type": g["garment_type"],
                        "model_code": TYPE_TO_MODEL.get(g["garment_type"], "tshirt"),
                        "fabric_code": g["fabric_id"],
                        "gsm_weight": g["gsm_weight"],
                        "color": g["color"],
                        "fit": g["fit"],
                        "season": g["season"],
                        "gender": g["gender"],
                    },
                },
            )
            if created:
                item_count += 1
                for tag_name in g.get("tags", [])[:4]:
                    tag, _ = StyleTag.objects.get_or_create(name=tag_name)
                    ItemTag.objects.get_or_create(item=item, tag=tag)

        # 5. Optional Kaggle styles.csv import
        kaggle_csv = options["kaggle_csv"]
        kaggle_count = 0
        if kaggle_csv:
            csv_path = Path(kaggle_csv)
            if csv_path.exists():
                with open(csv_path, encoding="utf-8", errors="ignore") as f:
                    for row in csv.DictReader(f):
                        if kaggle_count >= options["limit"]:
                            break
                        if row.get("masterCategory") != "Apparel":
                            continue
                        prod_id = (row.get("id") or "").strip()
                        title = (row.get("productDisplayName") or "").strip()
                        if not prod_id or not title:
                            continue
                        parent_cat, _ = Category.objects.get_or_create(
                            parent=None,
                            name=row.get("subCategory") or "Apparel",
                        )
                        sub_cat, _ = Category.objects.get_or_create(
                            parent=parent_cat,
                            name=row.get("articleType") or "General",
                        )
                        Item.objects.get_or_create(
                            source="kaggle",
                            external_id=prod_id,
                            defaults={
                                "category": sub_cat,
                                "name": title,
                                "image": f"/media/kaggle/images/{prod_id}.jpg",
                                "rights": {"license": "MIT", "public_display": False},
                                "attributes": {
                                    "gender": row.get("gender", ""),
                                    "baseColour": row.get("baseColour", ""),
                                    "season": row.get("season", ""),
                                    "usage": row.get("usage", ""),
                                    "year": row.get("year", ""),
                                    "composition": "미상",
                                },
                            },
                        )
                        kaggle_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded {len(models_map)} models, {len(materials_map)} materials, "
                f"{preset_count} presets, {item_count} new seed items"
                + (f", {kaggle_count} Kaggle items." if kaggle_csv else ".")
            )
        )
