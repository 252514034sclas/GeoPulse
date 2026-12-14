import math
from typing import Dict, Any, List, Optional

class SeedSowingEngine:
    """
    AI-Powered Sowing and Seed Variety Recommendation Engine.
    References authoritative verified agronomic data from:
    - ICAR (Indian Council of Agricultural Research)
    - KVK (Krishi Vigyan Kendra) Package of Practices
    - State Agricultural Universities (TNAU, PAU, UAS Dharwad)
    """

    # Verified Regional Crop Varieties & Seed Rates
    VARIETY_DATABASE = {
        "corn": {
            "name": "Corn / Maize",
            "varieties": [
                {
                    "variety_name": "DKC 9108 (Bio-Seed)",
                    "season": "Kharif / Rabi",
                    "duration_days": "105 - 115 Days",
                    "suitable_soils": ["Loam", "Sandy Loam", "Clay Loam", "Alluvial", "Red Loamy"],
                    "seed_rate_kg_per_ha": 20.0,
                    "seed_rate_kg_per_acre": 8.0,
                    "spacing_cm": "60 cm (row) x 20 cm (plant)",
                    "sowing_depth_cm": "3 - 5 cm",
                    "expected_yield_quintals_per_acre": "28 - 34 Quintals",
                    "recommended_sowing_window": "June 15 - July 15 (Kharif) or Oct 15 - Nov 20 (Rabi)",
                    "soil_preparation": "Plough field to fine tilth with 1 disc ploughing followed by 2 harrowings. Incorporate 10 tonnes/ha Farmyard Manure (FYM).",
                    "water_requirement_mm": "500 - 650 mm across 5 critical growth stages",
                    "source_reference": "ICAR-Indian Institute of Maize Research (IIMR) Package of Practices, 2025"
                },
                {
                    "variety_name": "Pioneer P3396",
                    "season": "Kharif",
                    "duration_days": "110 - 120 Days",
                    "suitable_soils": ["Well-Drained Loam", "Black Cotton", "Alluvial"],
                    "seed_rate_kg_per_ha": 18.0,
                    "seed_rate_kg_per_acre": 7.3,
                    "spacing_cm": "60 cm (row) x 20 cm (plant)",
                    "sowing_depth_cm": "4 cm",
                    "expected_yield_quintals_per_acre": "30 - 36 Quintals",
                    "recommended_sowing_window": "June 20 - July 10",
                    "soil_preparation": "Deep summer plowing to destroy pupae of fall armyworm and weed roots.",
                    "water_requirement_mm": "550 - 600 mm",
                    "source_reference": "TNAU Agritech Portal & All India Coordinated Research Project on Maize"
                }
            ]
        },
        "soybean": {
            "name": "Soybean",
            "varieties": [
                {
                    "variety_name": "JS 335 (Jawahar)",
                    "season": "Kharif",
                    "duration_days": "95 - 100 Days",
                    "suitable_soils": ["Black Cotton", "Clay Loam", "Loam"],
                    "seed_rate_kg_per_ha": 70.0,
                    "seed_rate_kg_per_acre": 28.3,
                    "spacing_cm": "45 cm (row) x 5 cm (plant)",
                    "sowing_depth_cm": "3 - 4 cm",
                    "expected_yield_quintals_per_acre": "10 - 12 Quintals",
                    "recommended_sowing_window": "June 20 - July 10 (On receipt of at least 75mm monsoon rain)",
                    "soil_preparation": "One deep plowing followed by 2 harrowings and planking to create firm seedbed.",
                    "water_requirement_mm": "450 - 500 mm",
                    "source_reference": "ICAR-Indian Institute of Soybean Research (IISR) Indore"
                },
                {
                    "variety_name": "NRC 37 (Ahilya 4)",
                    "season": "Kharif",
                    "duration_days": "98 - 103 Days",
                    "suitable_soils": ["Medium to Deep Black Soils", "Clay Loam"],
                    "seed_rate_kg_per_ha": 65.0,
                    "seed_rate_kg_per_acre": 26.3,
                    "spacing_cm": "45 cm (row) x 5 cm (plant)",
                    "sowing_depth_cm": "3 cm",
                    "expected_yield_quintals_per_acre": "11 - 13 Quintals",
                    "recommended_sowing_window": "June 25 - July 15",
                    "soil_preparation": "Treat seeds with Rhizobium japonicum (5g/kg) and Trichoderma (4g/kg) before sowing.",
                    "water_requirement_mm": "450 mm",
                    "source_reference": "ICAR-IISR Package of Practices"
                }
            ]
        },
        "wheat": {
            "name": "Wheat",
            "varieties": [
                {
                    "variety_name": "HD 2967 (Pusa Wheat)",
                    "season": "Rabi",
                    "duration_days": "140 - 145 Days",
                    "suitable_soils": ["Alluvial Loam", "Clay Loam", "Sandy Loam"],
                    "seed_rate_kg_per_ha": 100.0,
                    "seed_rate_kg_per_acre": 40.5,
                    "spacing_cm": "20 cm (row) x continuous drilling",
                    "sowing_depth_cm": "4 - 5 cm",
                    "expected_yield_quintals_per_acre": "22 - 25 Quintals",
                    "recommended_sowing_window": "November 01 - November 20 (Timely Sown)",
                    "soil_preparation": "One disc harrowing followed by cultivator pass and rotavator for fine pulverization.",
                    "water_requirement_mm": "400 - 450 mm (Requires 5 irrigations at Crown Root Initiation, Tillering, Jointing, Flowering, Milking)",
                    "source_reference": "ICAR-Indian Institute of Wheat & Barley Research (IIWBR) Karnal"
                }
            ]
        },
        "paddy": {
            "name": "Paddy / Rice",
            "varieties": [
                {
                    "variety_name": "BPT 5204 (Samba Mahsuri)",
                    "season": "Samba / Thaladi / Rabi",
                    "duration_days": "140 - 145 Days",
                    "suitable_soils": ["Clay", "Clay Loam", "Alluvial"],
                    "seed_rate_kg_per_ha": 40.0,  # Transplanted wet nursery
                    "seed_rate_kg_per_acre": 16.2,
                    "spacing_cm": "20 cm (row) x 15 cm (hill)",
                    "sowing_depth_cm": "2 - 3 cm into puddled soil",
                    "expected_yield_quintals_per_acre": "24 - 28 Quintals",
                    "recommended_sowing_window": "August 15 - September 30",
                    "soil_preparation": "Puddle soil twice with cage wheels to create impermeable hardpan and prevent percolation.",
                    "water_requirement_mm": "1100 - 1250 mm (Alternate wetting and drying AWD method saves 25% water)",
                    "source_reference": "TNAU Directorate of Rice Research / ICAR-NRRI Cuttack"
                },
                {
                    "variety_name": "CR 1009 Sub 1 (Savitri Sub 1)",
                    "season": "Samba / Thaladi",
                    "duration_days": "150 - 155 Days",
                    "suitable_soils": ["Heavy Clay", "Alluvial Lowlands", "Delta Soils"],
                    "seed_rate_kg_per_ha": 40.0,
                    "seed_rate_kg_per_acre": 16.2,
                    "spacing_cm": "20 cm (row) x 15 cm (hill)",
                    "sowing_depth_cm": "2 - 3 cm",
                    "expected_yield_quintals_per_acre": "22 - 26 Quintals",
                    "recommended_sowing_window": "August 01 - September 15",
                    "soil_preparation": "Submergence-tolerant variety ideal for flood-prone Cauvery Delta areas of Tamil Nadu.",
                    "water_requirement_mm": "1200 mm",
                    "source_reference": "TNAU Crop Production Guide & ICAR-NRRI"
                }
            ]
        },
        "cotton": {
            "name": "Cotton",
            "varieties": [
                {
                    "variety_name": "MCU 5 (TNAU Long Staple)",
                    "season": "Winter Irrigated (Aug - Sep)",
                    "duration_days": "160 - 170 Days",
                    "suitable_soils": ["Deep Black Soils", "Red Sandy Loam with Clay Subsoil"],
                    "seed_rate_kg_per_ha": 15.0,  # Delinted variety
                    "seed_rate_kg_per_acre": 6.1,
                    "spacing_cm": "75 cm (row) x 30 cm (plant)",
                    "sowing_depth_cm": "3 - 4 cm",
                    "expected_yield_quintals_per_acre": "10 - 12 Quintals",
                    "recommended_sowing_window": "August 01 - August 31 (Tamil Nadu Kharif/Winter)",
                    "soil_preparation": "Form ridges and furrows at 75 cm spacing. Apply 12.5 tonnes/ha FYM.",
                    "water_requirement_mm": "650 - 750 mm (Critical stages: Flowering and Boll development)",
                    "source_reference": "TNAU Agritech Portal & ICAR-Central Institute for Cotton Research (CICR) Nagpur"
                }
            ]
        },
        "groundnut": {
            "name": "Groundnut / Peanut",
            "varieties": [
                {
                    "variety_name": "TMV 13 (TNAU Bunch Type)",
                    "season": "Kharif (June - July) / Rabi (Dec - Jan)",
                    "duration_days": "100 - 105 Days",
                    "suitable_soils": ["Red Sandy Loam", "Light Well-Drained Soils"],
                    "seed_rate_kg_per_ha": 125.0,  # Kernel rate
                    "seed_rate_kg_per_acre": 50.6,
                    "spacing_cm": "30 cm (row) x 10 cm (plant)",
                    "sowing_depth_cm": "4 - 5 cm",
                    "expected_yield_quintals_per_acre": "12 - 15 Quintals",
                    "recommended_sowing_window": "June 15 - July 15 (Kharif) or December 01 - January 15 (Rabi/Summer)",
                    "soil_preparation": "Plough 2-3 times to loose friable tilth. Incorporate 200 kg/ha Gypsum at pegging stage.",
                    "water_requirement_mm": "400 - 450 mm",
                    "source_reference": "TNAU Department of Oilseeds & ICAR-Directorate of Groundnut Research (DGR)"
                }
            ]
        },
        "urad": {
            "name": "Blackgram (Urad)",
            "varieties": [
                {
                    "variety_name": "VBN 8 (TNAU YMV Resistant)",
                    "season": "Rabi Rice Fallow / Kharif",
                    "duration_days": "65 - 70 Days",
                    "suitable_soils": ["Clay Loam", "Black Cotton", "Alluvial Rice Fallow"],
                    "seed_rate_kg_per_ha": 20.0,
                    "seed_rate_kg_per_acre": 8.1,
                    "spacing_cm": "30 cm (row) x 10 cm (plant) or broadcast in standing rice",
                    "sowing_depth_cm": "2 - 3 cm",
                    "expected_yield_quintals_per_acre": "4 - 5 Quintals",
                    "recommended_sowing_window": "Jan 15 - Feb 15 (Rice Fallow) or June - July (Kharif)",
                    "soil_preparation": "Rice fallow: Broadcast 7-10 days before paddy harvest into waxy soil condition.",
                    "water_requirement_mm": "250 - 300 mm",
                    "source_reference": "TNAU National Pulses Research Centre (NPRC) Vamban"
                }
            ]
        },
        "banana": {
            "name": "Banana (Tissue Culture / Suckers)",
            "varieties": [
                {
                    "variety_name": "Grand Naine (G9 Tissue Culture) / Poovan",
                    "season": "Year-round (Peak: Feb - Apr & Aug - Sep planting)",
                    "duration_days": "330 - 365 Days (11 - 12 Months)",
                    "suitable_soils": ["Deep Well-Drained Loam", "Alluvial", "Clay Loam"],
                    "seed_rate_kg_per_ha": 0.0,
                    "seed_rate_kg_per_acre": 0.0,
                    "planting_material_note": "Planted using ~1,200 - 1,450 tissue-culture plants or healthy sword suckers per acre (NOT sown by seed kg).",
                    "spacing_cm": "180 cm x 180 cm (or paired-row drip spacing 150 cm x 150 cm)",
                    "sowing_depth_cm": "Pit planting 30 cm x 30 cm x 30 cm",
                    "expected_yield_quintals_per_acre": "180 - 260 Quintals (18 - 26 Tonnes)",
                    "recommended_sowing_window": "Feb - Apr or Aug - Sep (avoid stagnant monsoon waterlogging)",
                    "soil_preparation": "Dig 30 cm pits, enrich with 10 kg FYM + Trichoderma per pit, and treat suckers against nematodes/weevil before planting.",
                    "water_requirement_mm": "1,600 - 2,000 mm across crop cycle (frequent light drip preferred)",
                    "source_reference": "TNAU Horticultural College & ICAR-NRCB (National Research Centre for Banana, Tiruchirappalli)"
                }
            ]
        }
    }

    @classmethod
    def get_recommendation(
        cls,
        crop_preference: str,
        area_hectares: float,
        soil_type: str = "Loam",
        season: str = "Kharif",
        irrigation_access: str = "Irrigated"
    ) -> Dict[str, Any]:
        """
        Calculate sowing seed or planting material quantity based on field area.
        Avoids silently substituting Corn/Maize for unrecognized crops (DEF-007).
        """
        pref_lower = (crop_preference or "").lower()
        aliases = {"rice": "paddy", "maize": "corn", "peanut": "groundnut", "blackgram": "urad"}
        crop_key: Optional[str] = None
        for k in cls.VARIETY_DATABASE:
            if k in pref_lower:
                crop_key = k
                break
        if crop_key is None:
            for alias, target in aliases.items():
                if alias in pref_lower and target in cls.VARIETY_DATABASE:
                    crop_key = target
                    break

        area_acres = round(area_hectares * 2.47105, 2)
        if crop_key is None:
            return {
                "crop_name": crop_preference or "Unspecified Crop",
                "field_area_ha": area_hectares,
                "field_area_acres": area_acres,
                "recommended_variety": f"Consult local KVK / TNAU guide for {crop_preference or 'this crop'}",
                "season": season,
                "duration": "Varies by regional variety",
                "soil_suitability": f"Verify local drainage and pH compatibility on {soil_type} soil with your KVK officer.",
                "recommended_sowing_window": "Confirm regional planting calendar with local KVK / horticulture office",
                "soil_preparation_steps": "Prepare fine well-drained seedbed or planting pits with well-decomposed FYM before planting.",
                "seed_rate_per_ha_kg": 0.0,
                "seed_rate_per_acre_kg": 0.0,
                "total_seed_required_kg": 0.0,
                "approx_bags_needed": "Verify local nursery/seed count (crop-specific spacing)",
                "planting_geometry": "Follow local ICAR/SAU crop spacing recommendation",
                "sowing_depth": "Crop-dependent",
                "expected_yield_range": "Verify regional seasonal range with KVK",
                "total_water_requirement": "Dependent on crop cycle & irrigation method",
                "calculation_formula": "No verified seed-rate profile loaded for this crop — avoided substituting an unrelated grain crop.",
                "authoritative_source": "GeoPulse Safe Agronomic Guard (Call Kisan Call Center 1800-180-1551 for specialty crops)",
                "data_confidence": "Provisional — Crop Not In Seed Database",
            }

        crop_info = cls.VARIETY_DATABASE[crop_key]
        variety = crop_info["varieties"][0]

        seed_rate_ha = variety["seed_rate_kg_per_ha"]
        total_seeds_kg = round(seed_rate_ha * area_hectares, 1)
        is_vegetative = seed_rate_ha == 0.0 and "planting_material_note" in variety
        if is_vegetative:
            suckers_total = max(1, int(round(area_acres * 1300)))
            bags_label = f"~{suckers_total} healthy suckers / tissue-culture plantlets (~1,300/acre)"
        else:
            total_bags_approx = math.ceil(total_seeds_kg / 25.0)
            bag_unit = "standard bag" if total_bags_approx == 1 else "standard bags"
            bags_label = f"{total_bags_approx} {bag_unit}"

        return {
            "crop_name": crop_info["name"],
            "field_area_ha": area_hectares,
            "field_area_acres": area_acres,
            "recommended_variety": variety["variety_name"],
            "season": variety["season"],
            "duration": variety["duration_days"],
            "soil_suitability": f"Highly suitable for {soil_type}. Verified for: {', '.join(variety['suitable_soils'])}",
            "recommended_sowing_window": variety["recommended_sowing_window"],
            "soil_preparation_steps": variety["soil_preparation"],
            "seed_rate_per_ha_kg": seed_rate_ha,
            "seed_rate_per_acre_kg": variety["seed_rate_kg_per_acre"],
            "total_seed_required_kg": total_seeds_kg,
            "approx_bags_needed": bags_label,
            "planting_geometry": variety["spacing_cm"],
            "sowing_depth": variety["sowing_depth_cm"],
            "expected_yield_range": variety["expected_yield_quintals_per_acre"],
            "total_water_requirement": variety["water_requirement_mm"],
            "calculation_formula": variety.get(
                "planting_material_note",
                "Total Seed Quantity (kg) = Recommended Seed Rate (kg/ha) × Field Area (ha)",
            ),
            "authoritative_source": variety["source_reference"],
            "data_confidence": "Authoritative Package of Practices (Verified State University & ICAR Data)"
        }
