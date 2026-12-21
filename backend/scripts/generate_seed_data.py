"""
Generates RE:FIT structured seed datasets (540+ garment references, styles, fabrics,
templates, and RAG cost tables) under backend/data/.
"""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "backend" / "data"

STYLES = [
    {"id": "STREET_GORPCORE", "parent_category": "스트릿", "name": "고프코어", "keywords": ["아웃도어", "나일론", "테크", "스트링"]},
    {"id": "STREET_VINTAGE", "parent_category": "스트릿", "name": "빈티지 스트릿", "keywords": ["워싱", "피그먼트", "루즈핏", "레트로"]},
    {"id": "STREET_TECHWEAR", "parent_category": "스트릿", "name": "테크웨어", "keywords": ["다크", "포켓", "발수", "기능성"]},
    {"id": "ROCK_CHIC_GRUNGE", "parent_category": "락시크", "name": "그런지 락시크", "keywords": ["블랙", "디스트로이", "레이어드", "레더"]},
    {"id": "HIPHOP_OVERSIZED", "parent_category": "힙합", "name": "오버사이즈 힙합", "keywords": ["헤비코튼", "박시", "그래픽", "드롭숄더"]},
    {"id": "MODERN_MINIMAL", "parent_category": "모던", "name": "미니멀 컨템포러리", "keywords": ["무지", "톤온톤", "테일러드", "클린"]},
    {"id": "CASUAL_AMEKAJI", "parent_category": "캐주얼", "name": "아메카지 캐주얼", "keywords": ["워크웨어", "데님", "코튼", "내추럴"]},
    {"id": "CUTE_LOVELY", "parent_category": "큐트", "name": "러블리 키치", "keywords": ["파스텔", "포인트", "크롭", "자수"]},
]

TEMPLATES = [
    {"garment_type": "TSHIRT", "name": "오버핏 그래픽 티셔츠", "base_labor_cost": 12000, "model_glb_url": ""},
    {"garment_type": "SWEATSHIRT", "name": "헤비웨이트 맨투맨", "base_labor_cost": 18000, "model_glb_url": ""},
    {"garment_type": "HOODIE", "name": "빅후드 풀오버 후드티", "base_labor_cost": 24000, "model_glb_url": ""},
    {"garment_type": "WINDBREAKER", "name": "유틸리티 바람막이", "base_labor_cost": 32000, "model_glb_url": ""},
    {"garment_type": "PADDING", "name": "숏 푸퍼 패딩", "base_labor_cost": 48000, "model_glb_url": ""},
    {"garment_type": "COAT", "name": "세미오버 발마칸 코트", "base_labor_cost": 54000, "model_glb_url": ""},
]

FABRICS = [
    {
        "id": "silk",
        "name": "실크 (Silk)",
        "gsm_weight": 120,
        "thickness_level": 1,
        "wrinkle_level": 2,
        "cost_per_unit": 28000,
        "fiber_taxonomy": "Natural / Protein / Satin weave",
        "reference_note": "Relative stiffness calibrated from Wang (2011) & Fabric-101 concepts (approximate)",
        "pbr_textures": {"map": "/assets/textures/silk/map.jpg", "roughnessMap": "/assets/textures/silk/roughnessMap.jpg"},
    },
    {
        "id": "linen",
        "name": "린넨 (Linen)",
        "gsm_weight": 165,
        "thickness_level": 2,
        "wrinkle_level": 5,
        "cost_per_unit": 22000,
        "fiber_taxonomy": "Natural / Bast / Plain slub weave",
        "reference_note": "High residual crease retention (approximate simulation parameter)",
        "pbr_textures": {},
    },
    {
        "id": "cotton",
        "name": "코튼 (Cotton)",
        "gsm_weight": 200,
        "thickness_level": 2,
        "wrinkle_level": 3,
        "cost_per_unit": 16000,
        "fiber_taxonomy": "Natural / Seed / Plain jersey weave",
        "reference_note": "Balanced drape and recovery baseline",
        "pbr_textures": {"map": "/assets/textures/cotton/map.jpg", "roughnessMap": "/assets/textures/cotton/roughnessMap.jpg"},
    },
    {
        "id": "heavyCotton",
        "name": "헤비 코튼 (Heavy Cotton)",
        "gsm_weight": 480,
        "thickness_level": 4,
        "wrinkle_level": 2,
        "cost_per_unit": 24000,
        "fiber_taxonomy": "Natural / Seed / Loopback French terry",
        "reference_note": "High volume retention for hoodies & sweatshirts",
        "pbr_textures": {"map": "/assets/textures/heavyCotton/map.jpg", "roughnessMap": "/assets/textures/heavyCotton/roughnessMap.jpg"},
    },
    {
        "id": "denim",
        "name": "데님 (Denim)",
        "gsm_weight": 400,
        "thickness_level": 5,
        "wrinkle_level": 3,
        "cost_per_unit": 26000,
        "fiber_taxonomy": "Natural / Seed / 3x1 Twill weave",
        "reference_note": "High bending stiffness relative to cotton/silk",
        "pbr_textures": {"map": "/assets/textures/denim/map.jpg", "roughnessMap": "/assets/textures/denim/roughnessMap.jpg"},
    },
    {
        "id": "canvas",
        "name": "캔버스 (Canvas)",
        "gsm_weight": 500,
        "thickness_level": 5,
        "wrinkle_level": 4,
        "cost_per_unit": 27000,
        "fiber_taxonomy": "Natural / Duck basket weave",
        "reference_note": "Stiff workwear outerwear approximation",
        "pbr_textures": {},
    },
]

COLORS = ["블랙", "차콜", "오프화이트", "크림", "네이비", "카키", "버건디", "스톤그레이", "인디고"]
FITS = ["오버핏", "세미오버", "레귤러핏", "박시핏", "크롭핏"]
SEASONS = ["Spring", "Summer", "Fall", "Winter"]
GENDERS = ["Unisex", "Men", "Women"]

RAG_COST_TABLE = {
    "version": "2026-12",
    "currency": "KRW",
    "base_labor_cost": {t["garment_type"]: t["base_labor_cost"] for t in TEMPLATES},
    "fabric_unit_cost": {f["id"]: f["cost_per_unit"] for f in FABRICS},
    "options": {
        "double_layered": 14000,
        "oversized_hood": 4000,
        "printing_dtg": 6000,
        "embroidery": 9000,
        "custom_woven_label": 2500,
    },
    "volume_discount": [
        {"min_qty": 1, "factor": 1.45, "label": "소량 샘플 (1~49벌)"},
        {"min_qty": 50, "factor": 1.15, "label": "미니 공구 (50~99벌)"},
        {"min_qty": 100, "factor": 1.0, "label": "표준 공구 (100~299벌)"},
        {"min_qty": 300, "factor": 0.88, "label": "대량 생산 (300벌 이상)"},
    ],
}


def generate_540_garments() -> list[dict]:
    rng = random.Random(42)
    items = []
    idx = 1
    for style in STYLES:
        for _ in range(68):  # 8 * 68 = 544 items (exceeds 500+ SSAFY requirement)
            tpl = rng.choice(TEMPLATES)
            fab = rng.choice(FABRICS)
            color = rng.choice(COLORS)
            fit = rng.choice(FITS)
            season = rng.choice(SEASONS)
            gender = rng.choice(GENDERS)
            items.append({
                "external_id": f"REFIT-{idx:04d}",
                "title": f"{color} {fit} {tpl['name']}",
                "style_name": style["name"],
                "parent_style": style["parent_category"],
                "garment_type": tpl["garment_type"],
                "fabric_id": fab["id"],
                "gsm_weight": fab["gsm_weight"],
                "color": color,
                "fit": fit,
                "season": season,
                "gender": gender,
                "tags": list(set([style["name"], color, fit, fab["id"], season, *style["keywords"][:2]])),
                "source": "RE:FIT structured seed (swap with Kaggle Fashion Product Images CSV)",
                "license": "Project-Internal / MIT-Compatible",
            })
            idx += 1
    return items


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "seed_styles.json").write_text(json.dumps(STYLES, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "seed_garment_templates.json").write_text(json.dumps(TEMPLATES, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "seed_fabrics.json").write_text(json.dumps(FABRICS, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "rag_cost_table.json").write_text(json.dumps(RAG_COST_TABLE, indent=2, ensure_ascii=False), encoding="utf-8")

    garments = generate_540_garments()
    (DATA_DIR / "seed_garments_544.json").write_text(json.dumps(garments, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Generated {len(garments)} garment seed records under {DATA_DIR}")


if __name__ == "__main__":
    main()
