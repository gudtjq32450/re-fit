import csv
import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.designs.models import (
    CustomDesign,
    FabricMaterial,
    GarmentTemplate,
    StyleCategory,
    StyleReference,
)

DATA_DIR = Path(__file__).resolve().parents[4] / "data"


class Command(BaseCommand):
    help = "Loads RE:FIT seed data (styles, fabrics, templates, 544 garments) or Kaggle styles.csv"

    def add_arguments(self, parser):
        parser.add_argument(
            "--kaggle-csv",
            type=str,
            default="",
            help="Optional path to Kaggle Fashion Product Images styles.csv",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=600,
            help="Max rows to import when using --kaggle-csv",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        styles_data = json.loads((DATA_DIR / "seed_styles.json").read_text(encoding="utf-8"))
        templates_data = json.loads((DATA_DIR / "seed_garment_templates.json").read_text(encoding="utf-8"))
        fabrics_data = json.loads((DATA_DIR / "seed_fabrics.json").read_text(encoding="utf-8"))

        style_map = {}
        for item in styles_data:
            obj, _ = StyleCategory.objects.update_or_create(
                name=item["name"],
                defaults={
                    "parent_category": item["parent_category"],
                    "keywords": item["keywords"],
                },
            )
            style_map[item["name"]] = obj

        tpl_map = {}
        for item in templates_data:
            obj, _ = GarmentTemplate.objects.update_or_create(
                garment_type=item["garment_type"],
                name=item["name"],
                defaults={
                    "base_labor_cost": item["base_labor_cost"],
                    "model_glb_url": item.get("model_glb_url", ""),
                },
            )
            tpl_map[item["garment_type"]] = obj

        fabric_id_map = {}
        for item in fabrics_data:
            obj, _ = FabricMaterial.objects.update_or_create(
                name=item["name"],
                defaults={
                    "gsm_weight": item["gsm_weight"],
                    "thickness_level": item["thickness_level"],
                    "wrinkle_level": item["wrinkle_level"],
                    "cost_per_unit": item["cost_per_unit"],
                    "pbr_textures": item.get("pbr_textures", {}),
                },
            )
            fabric_id_map[item["id"]] = obj

        User = get_user_model()
        seed_user, _ = User.objects.get_or_create(
            username="refit_seed",
            defaults={"email": "seed@refit.local"},
        )

        # Load structured 544 garment designs
        garments_data = json.loads((DATA_DIR / "seed_garments_544.json").read_text(encoding="utf-8"))
        created_designs = 0
        for g in garments_data:
            tpl = tpl_map.get(g["garment_type"])
            style = style_map.get(g["style_name"])
            fab = fabric_id_map.get(g["fabric_id"])
            _, created = CustomDesign.objects.get_or_create(
                creator=seed_user,
                title=f"[{g['external_id']}] {g['title']}",
                defaults={
                    "template": tpl,
                    "style": style,
                    "outer_fabric": fab,
                    "description": f"{g['style_name']} · {g['fabric_id']} ({g['gsm_weight']} GSM) · {g['season']}",
                    "custom_spec": {
                        "external_id": g["external_id"],
                        "color": g["color"],
                        "fit": g["fit"],
                        "season": g["season"],
                        "gender": g["gender"],
                        "tags": g["tags"],
                    },
                    "estimated_cost": (tpl.base_labor_cost if tpl else 20000) + (fab.cost_per_unit if fab else 20000),
                    "status": CustomDesign.Status.PUBLISHED,
                },
            )
            if created:
                created_designs += 1

        # Optional: Kaggle Fashion Product Images styles.csv -> StyleReference
        kaggle_csv = options["kaggle_csv"]
        kaggle_count = 0
        if kaggle_csv:
            csv_path = Path(kaggle_csv)
            if not csv_path.exists():
                self.stderr.write(self.style.WARNING(f"Kaggle CSV not found: {csv_path}"))
            else:
                default_style = next(iter(style_map.values()))
                with open(csv_path, encoding="utf-8", errors="ignore") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        if kaggle_count >= options["limit"]:
                            break
                        if row.get("masterCategory") != "Apparel":
                            continue
                        prod_id = row.get("id", "").strip()
                        if not prod_id:
                            continue
                        StyleReference.objects.get_or_create(
                            style=default_style,
                            image_url=f"/media/kaggle/images/{prod_id}.jpg",
                            defaults={
                                "tags": [
                                    row.get("subCategory", ""),
                                    row.get("articleType", ""),
                                    row.get("baseColour", ""),
                                    row.get("season", ""),
                                    row.get("usage", ""),
                                ]
                            },
                        )
                        kaggle_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded {len(style_map)} styles, {len(tpl_map)} templates, "
                f"{len(fabric_id_map)} fabrics, {created_designs} new designs"
                + (f", {kaggle_count} Kaggle apparel references." if kaggle_csv else ".")
            )
        )
