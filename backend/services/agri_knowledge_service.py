import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger("geopulse.agri_knowledge")

class AgriculturalKnowledgeService:
    """
    Expert agricultural extension service integrating official research-backed practices from:
    1. Tamil Nadu Agricultural University (TNAU) Agritech Portal (https://agritech.tnau.ac.in/)
    2. Indian Council of Agricultural Research (ICAR) (https://icar.gov.in/)
    3. Krishi Vigyan Kendra (KVK) Network (https://kvk.icar.gov.in/)
    4. Kisan Call Center (Government of India Toll-Free 1800-180-1551)

    Covers: Crop calendars, stage-specific fertilizer split dosages, irrigation water balance,
    and eco-friendly Integrated Pest Management (IPM).
    """

    KNOWLEDGE_BASE: Dict[str, Any] = {
        "corn": {
            "display_name": "Maize / Corn (Dent & Hybrid)",
            "botanical_name": "Zea mays L.",
            "recommended_varieties": ["TNAU Maize Hybrid CO 6", "COH(M) 8", "DKC 9108", "NK 6240"],
            "variety_profiles": [
                {
                    "name": "TNAU Maize Hybrid CO 6",
                    "season": "Kharif & irrigated Rabi",
                    "duration": "100–110 days",
                    "soil_fit": "Well-drained red loam or medium black soil",
                    "water_need": "Regular irrigation at knee-high and cob silking",
                    "why_choose": "Reliable public hybrid with good cob filling and tolerance to common leaf blight."
                },
                {
                    "name": "COH(M) 8",
                    "season": "Rainfed or supplemental irrigation",
                    "duration": "95–105 days",
                    "soil_fit": "Red sandy loam and loam soils",
                    "water_need": "Moderate water demand; tolerates short dry spells",
                    "why_choose": "Slightly shorter duration helps escape late-season dry weather."
                },
                {
                    "name": "DKC 9108 / NK 6240",
                    "season": "Irrigated Rabi & Kharif",
                    "duration": "105–115 days",
                    "soil_fit": "Fertile deep loam with good drainage",
                    "water_need": "Needs assured water during tasseling and grain fill",
                    "why_choose": "High grain yield potential where timely irrigation and split urea are available."
                }
            ],
            "recommended_seed_rate_kg_ha": 20.0,
            "sowing_windows": {
                "Kharif (Adipattam)": "June 15 – July 15",
                "Rabi (Purattasipattam)": "September 15 – October 15",
                "Summer": "January 15 – February 15"
            },
            "npk_recommendation_kg_ha": {
                "total_n": 135.0,
                "total_p": 62.5,
                "total_k": 50.0,
                "split_schedule": "At sowing: apply full phosphorus & potash with a quarter of urea; around Day 25 (knee-high): half the urea after weeding; around Day 45 (tasseling): remaining urea on damp soil.",
                "plain_farmer_schedule": [
                    {"stage": "At Sowing (Basal)", "timing": "Day 0", "what_to_do": "Put phosphorus (DAP) and potash (MOP) along with a small starter share of urea into the soil ridges."},
                    {"stage": "Knee-High Stage", "timing": "25 days after sowing", "what_to_do": "Top-dress the main urea split in moist soil right after weeding and earthing up."},
                    {"stage": "Tasseling / Before Cob Silk", "timing": "45 days after sowing", "what_to_do": "Apply the final light urea top-dress only if leaves stay pale and topsoil has moisture."}
                ]
            },
            "critical_irrigation_stages": [
                {"stage": "Germination", "days": "0–5 DAS", "water_need": "Keep seedbed lightly damp, avoid waterlogging"},
                {"stage": "Knee-high", "days": "25–30 DAS", "water_need": "Give a light irrigation before urea top-dressing"},
                {"stage": "Tasseling & Silking", "days": "45–55 DAS", "water_need": "Most important watering stage — dry soil now reduces cob grains"},
                {"stage": "Grain Filling / Dough", "days": "65–75 DAS", "water_need": "Keep soil evenly moist until grains harden"}
            ],
            "common_pests": [
                {
                    "pest_name": "Fall Armyworm (Spodoptera frugiperda)",
                    "local_name": "Padai Puzhu",
                    "damage_symptoms": "Pinholes, ragged window-pane patches on young whorl leaves, and sawdust-like droppings inside the central whorl.",
                    "field_scouting": "Walk in a W-pattern across 20 plants every 3–4 days from emergence to tasseling; look deep inside the central leaf whorl for fresh wet droppings or small caterpillars.",
                    "non_chemical_ipm": "Plant early and keep field bunds clean; set up 4–5 pheromone traps per acre to catch moths early; hand-crush small egg masses or caterpillars when feasible; apply Neem Seed Kernel Extract (5% NSKE) or Azadirachtin spray directly into the whorl at dusk.",
                    "chemical_precaution_only": "Use a chemical treatment only if more than 1 in 10 plants show fresh whorl damage (threshold crossed) and non-chemical control did not hold. Confirm the currently approved active product and exact label dose with your local KVK or authorized dealer, wear gloves and mask, spray in calm early morning/evening weather, and respect pre-harvest waiting periods.",
                    "ipm_management": "Scout 20 plants weekly in leaf whorls. Place pheromone traps (4–5/acre) and treat early whorls with neem (NSKE 5%) first. Escalate to an approved targeted spray only if whorl damage crosses local KVK threshold, following label PPE and waiting intervals."
                },
                {
                    "pest_name": "Stem Borer (Chilo partellus)",
                    "local_name": "Thandu Thulaipan",
                    "damage_symptoms": "Rows of tiny holes across unfolded leaves and drying of the central shoot ('dead heart') in young plants.",
                    "field_scouting": "Check 20–25 young plants weekly between 10 and 30 days after sowing for shot-holes on emerging leaves or wilting central shoots.",
                    "non_chemical_ipm": "Uproot and destroy dead-heart plants cleanly; remove old stubbles after harvest; release beneficial egg cards (Trichogramma chilonis) where available through your local KVK/coop.",
                    "chemical_precaution_only": "Never apply highly toxic granular insecticides banned or restricted for farmer safety. If severe damage exceeds threshold, ask your KVK agricultural officer for a currently registered safer whorl option and strictly follow label PPE and waiting period.",
                    "ipm_management": "Scout early leaves weekly, remove dead hearts, plough under post-harvest stubbles, and release Trichogramma egg cards. Consult local KVK before any chemical step if threshold is crossed."
                }
            ],
            "source": "TNAU Agritech Portal — Crop Production Guide (Maize) & ICAR-IIMR"
        },
        "soybean": {
            "display_name": "Soybean",
            "botanical_name": "Glycine max (L.) Merr.",
            "recommended_varieties": ["JS 335 (ICAR-IISR)", "JS 95-60", "CO (Soy) 3", "MACS 1407"],
            "variety_profiles": [
                {
                    "name": "JS 95-60",
                    "season": "Rainfed Kharif",
                    "duration": "82–88 days",
                    "soil_fit": "Medium black and loam soils",
                    "water_need": "Lower seasonal water use; avoids late-season drought",
                    "why_choose": "Extra-short duration helps harvest early before late monsoon withdrawal."
                },
                {
                    "name": "JS 335 / CO (Soy) 3",
                    "season": "Kharif & irrigated Summer",
                    "duration": "90–100 days",
                    "soil_fit": "Well-drained clay loam or deep black cotton soil",
                    "water_need": "Moderate; sensitive to water stagnation",
                    "why_choose": "Widely adapted varieties with good branching and pod fill."
                },
                {
                    "name": "MACS 1407",
                    "season": "Kharif",
                    "duration": "95–104 days",
                    "soil_fit": "Deep well-drained fertile soils",
                    "water_need": "Benefits from supplemental irrigation during pod filling",
                    "why_choose": "High yield potential with strong stem strength against lodging."
                }
            ],
            "recommended_seed_rate_kg_ha": 75.0,
            "sowing_windows": {
                "Kharif": "June 20 – July 10",
                "Summer": "January 15 – February 10"
            },
            "npk_recommendation_kg_ha": {
                "total_n": 20.0,
                "total_p": 60.0,
                "total_k": 40.0,
                "split_schedule": "Soybean makes much of its own nitrogen from root nodules. Apply basal DAP and MOP together with Rhizobium seed inoculation at sowing instead of heavy top-dress urea.",
                "plain_farmer_schedule": [
                    {"stage": "At Sowing (Basal Only)", "timing": "Day 0", "what_to_do": "Treat seeds with Rhizobium culture and place basal DAP + MOP below the seed furrow. Heavy urea top-dressing is normally not needed."}
                ]
            },
            "critical_irrigation_stages": [
                {"stage": "Branching", "days": "20–25 DAS", "water_need": "Light watering only if topsoil is dry"},
                {"stage": "Flowering", "days": "35–45 DAS", "water_need": "Critical — avoid moisture stress and flower drop"},
                {"stage": "Pod Development", "days": "55–65 DAS", "water_need": "Critical — keeps pods full and prevents shedding"}
            ],
            "common_pests": [
                {
                    "pest_name": "Girdle Beetle (Oberia brevis)",
                    "local_name": "Valayal Vandu",
                    "damage_symptoms": "Two parallel rings cut on the stem or leaf stalk causing upper leaves and branches to droop and dry.",
                    "field_scouting": "Walk rows twice a week during vegetative and early flowering growth; inspect drooping upper leaf stalks for twin ring cuts.",
                    "non_chemical_ipm": "Hand-pick and destroy freshly girdled stems/twigs immediately before grubs bore down to the main stem; avoid excess nitrogen that invites lush soft stems.",
                    "chemical_precaution_only": "Consider a spray only if fresh girdled plants increase across multiple spots past threshold. Verify an approved soybean insecticide and exact label dose with your KVK/dealer, wear PPE, avoid spraying blooming flowers during bee hours, and observe pre-harvest waiting periods.",
                    "ipm_management": "Scout twice weekly for drooping leaf petioles, prune and destroy infested twigs early, avoid over-fertilizing nitrogen, and consult KVK before any threshold-based spray."
                }
            ],
            "source": "ICAR - Indian Institute of Soybean Research (IISR) & TNAU Agritech Portal"
        },
        "paddy": {
            "display_name": "Paddy / Rice",
            "botanical_name": "Oryza sativa L.",
            "recommended_varieties": ["CR 1009 Sub 1", "BPT 5204 (Samba Mahsuri)", "CO 51", "ADT 43", "ASD 16"],
            "variety_profiles": [
                {
                    "name": "CO 51 / ADT 43 / ASD 16",
                    "season": "Kuruvai / Early Kharif / Summer",
                    "duration": "105–115 days (short duration)",
                    "soil_fit": "Clay loam and alluvial paddy soils",
                    "water_need": "Lower total seasonal water than long-duration rice",
                    "why_choose": "Suited where canal or borewell water is limited for a short season."
                },
                {
                    "name": "BPT 5204 (Samba Mahsuri)",
                    "season": "Samba / Main Kharif",
                    "duration": "135–145 days (medium-long)",
                    "soil_fit": "Heavy clay and delta alluvial soils",
                    "water_need": "Needs reliable canal or tank water through flowering",
                    "why_choose": "Fine grain quality fetching strong mandi demand when water is assured."
                },
                {
                    "name": "CR 1009 Sub 1",
                    "season": "Samba / Flood-prone lowlands",
                    "duration": "150–155 days (long duration)",
                    "soil_fit": "Low-lying heavy clay soils",
                    "water_need": "Tolerates temporary deep waterlogging/submergence",
                    "why_choose": "Sub1 trait helps survival if heavy monsoon floods submerge young paddy for a few days."
                }
            ],
            "recommended_seed_rate_kg_ha": 40.0,
            "sowing_windows": {
                "Kuruvai": "May – June",
                "Samba / Thaladi": "August – September",
                "Navarai": "December – January"
            },
            "npk_recommendation_kg_ha": {
                "total_n": 120.0,
                "total_p": 40.0,
                "total_k": 40.0,
                "split_schedule": "Apply basal DAP and half of MOP before last puddling; split urea evenly across active tillering (20 DAT), panicle initiation (45 DAT, with rest of MOP), and early heading.",
                "plain_farmer_schedule": [
                    {"stage": "Before Transplanting (Basal)", "timing": "Day 0", "what_to_do": "Mix full DAP and half the MOP with a starter share of urea into puddled mud."},
                    {"stage": "Active Tillering", "timing": "18–25 days after transplanting", "what_to_do": "Drain excess water to a thin film, weed, then broadcast the tillering urea split."},
                    {"stage": "Panicle Initiation", "timing": "40–45 days after transplanting", "what_to_do": "Top-dress urea + remaining MOP to support grain count per panicle."}
                ]
            },
            "critical_irrigation_stages": [
                {"stage": "Establishment & Tillering", "days": "5–30 DAT", "water_need": "Hold shallow 2–3 cm standing water or let thin film subside briefly (AWD) to encourage strong tillers"},
                {"stage": "Panicle Initiation", "days": "40–50 DAT", "water_need": "Crucial stage — keep 2–5 cm standing water; never let the soil crack dry"},
                {"stage": "Flowering / Grain Filling", "days": "65–80 DAT", "water_need": "Keep 2–5 cm shallow standing water until soft dough stage"},
                {"stage": "Late Maturity / Pre-Harvest", "days": "Last 10–15 days", "water_need": "Stop irrigation and drain standing water so grains ripen evenly and field dries for harvest"}
            ],
            "common_pests": [
                {
                    "pest_name": "Yellow Stem Borer (Scirpophaga incertulas)",
                    "local_name": "Kuruthu Poochi",
                    "damage_symptoms": "Dried central shoots ('dead hearts') during vegetative growth, or pale empty panicles ('white ears') at heading.",
                    "field_scouting": "Examine 20 hills across the paddy plot every 5–7 days; count dead hearts or look for white moth egg masses on leaf tips.",
                    "non_chemical_ipm": "Clip seedling leaf tips before transplanting if egg masses are seen; install pheromone traps (4–5/acre) or light traps; release Trichogramma japonicum egg cards weekly where advised by KVK; conserve frogs, spiders, and dragonflies in paddy water.",
                    "chemical_precaution_only": "Consider granular or spray treatment only if dead hearts cross ~5–10% or moth catch rises sharply. Consult local KVK/agri officer for an approved paddy-safe product, verify label dosage per acre, wear PPE, avoid draining treated field water into fish ponds/streams, and respect waiting intervals.",
                    "ipm_management": "Scout 20 hills weekly for dead hearts/egg masses. Clip nursery leaf tips before planting, set pheromone traps, and release Trichogramma japonicum. Escalate only if threshold is crossed after checking local KVK advice."
                }
            ],
            "source": "TNAU Agritech Portal — Crop Production Guide (Paddy) & ICAR-NRRI"
        },
        "wheat": {
            "display_name": "Wheat",
            "botanical_name": "Triticum aestivum L.",
            "recommended_varieties": ["HD 2967", "PBW 550", "GW 322", "DBW 187"],
            "variety_profiles": [
                {
                    "name": "DBW 187 (Karan Vandana) / HD 2967",
                    "season": "Timely sown Rabi",
                    "duration": "135–145 days",
                    "soil_fit": "Fertile loam and clay loam soils",
                    "water_need": "4–5 well-timed irrigations starting at Crown Root Initiation",
                    "why_choose": "Strong tolerance against yellow and brown rust with sturdy straw."
                },
                {
                    "name": "GW 322 / PBW 550",
                    "season": "Timely to slightly late Rabi",
                    "duration": "120–130 days",
                    "soil_fit": "Medium loam to black soil",
                    "water_need": "Needs timely CRI (Day 21) and flowering watering",
                    "why_choose": "Reliable grain boldness under warm late-winter conditions."
                }
            ],
            "recommended_seed_rate_kg_ha": 100.0,
            "sowing_windows": {
                "Timely Sown": "November 01 – November 15",
                "Late Sown": "November 25 – December 10"
            },
            "npk_recommendation_kg_ha": {
                "total_n": 120.0,
                "total_p": 60.0,
                "total_k": 40.0,
                "split_schedule": "Drill full DAP and MOP with half the urea at sowing; broadcast the remaining urea in two equal passes right after the Day 21 (CRI) and Day 45 irrigations.",
                "plain_farmer_schedule": [
                    {"stage": "At Sowing (Basal)", "timing": "Day 0", "what_to_do": "Place full DAP, MOP, and half of urea with seed drill before sowing."},
                    {"stage": "After First Irrigation (CRI)", "timing": "21–25 days after sowing", "what_to_do": "Top-dress half the remaining urea once soil drains to moist condition."},
                    {"stage": "Jointing Stage", "timing": "40–45 days after sowing", "what_to_do": "Apply final urea share if leaves lack dark green vigor."}
                ]
            },
            "critical_irrigation_stages": [
                {"stage": "Crown Root Initiation (CRI)", "days": "20–25 DAS", "water_need": "Most critical irrigation — missing CRI reduces tillers permanently"},
                {"stage": "Tillering & Jointing", "days": "40–45 DAS", "water_need": "Supports stem elongation and ear formation"},
                {"stage": "Flowering & Milking", "days": "75–85 DAS", "water_need": "Essential for grain filling; avoid strong wind lodging when irrigating"}
            ],
            "common_pests": [
                {
                    "pest_name": "Yellow Rust (Puccinia striiformis)",
                    "local_name": "Manjal Thirunooru",
                    "damage_symptoms": "Bright yellow powder-like pustules lined up in narrow stripes along the leaf blade that rub off on fingers.",
                    "field_scouting": "Walk cool shaded field edges weekly in January–February; rub suspect yellow leaf stripes with white tissue to confirm yellow rust spores.",
                    "non_chemical_ipm": "Prioritize rust-resistant varieties (such as DBW 187), avoid sowing overly dense late crops with excess urea, and spot-check early focus patches.",
                    "chemical_precaution_only": "If yellow rust stripes appear and begin spreading in cool humid weather, verify a recommended rust fungicide (such as registered triazole label instructions) with your KVK/agri officer, wear PPE, treat only affected zones/crop evenly at label dose, and follow pre-harvest waiting periods.",
                    "ipm_management": "Grow rust-resistant varieties and avoid excess nitrogen. Check shaded field borders weekly; if yellow powder stripes confirm infection, contact KVK immediately for approved spot fungicide guidance and label safety."
                }
            ],
            "source": "ICAR-Indian Institute of Wheat & Barley Research (IIWBR) & TNAU"
        },
        "cotton": {
            "display_name": "Cotton",
            "botanical_name": "Gossypium hirsutum L.",
            "recommended_varieties": ["CO 17", "Suraj (ICAR-CICR)", "MCU 13", "Regionally Approved Bt Hybrids"],
            "variety_profiles": [
                {
                    "name": "CO 17 / Suraj",
                    "season": "Irrigated winter or rainfed",
                    "duration": "135–155 days (compact plant type)",
                    "soil_fit": "Black cotton soil and medium sandy loam",
                    "water_need": "Needs good drainage; avoid stagnant water at roots",
                    "why_choose": "Compact canopy suits closer spacing and easier picking."
                },
                {
                    "name": "MCU 13",
                    "season": "Rainfed & winter irrigated",
                    "duration": "150–160 days",
                    "soil_fit": "Red loam and black soils",
                    "water_need": "Tolerates moderate dry intervals before flowering",
                    "why_choose": "Good fibre length with steady boll retention under dryland stress."
                }
            ],
            "recommended_seed_rate_kg_ha": 15.0,
            "sowing_windows": {
                "Winter Irrigated": "August – September",
                "Summer Irrigated": "February – March",
                "Rainfed Monsoon": "June – July (after soaking rain)"
            },
            "npk_recommendation_kg_ha": {
                "total_n": 80.0,
                "total_p": 40.0,
                "total_k": 40.0,
                "split_schedule": "Apply DAP and half of MOP at sowing; split urea across thinning/earthing up (30 DAS) and square formation/flowering (50–60 DAS) along with remaining MOP.",
                "plain_farmer_schedule": [
                    {"stage": "At Sowing (Basal)", "timing": "Day 0", "what_to_do": "Apply full DAP and half the potash along seed ridges."},
                    {"stage": "Vegetative / Earthing Up", "timing": "25–30 days after sowing", "what_to_do": "Top-dress first half of urea into damp soil after hoeing."},
                    {"stage": "Square & Early Boll Stage", "timing": "50–60 days after sowing", "what_to_do": "Give second urea split + remaining potash to prevent square/boll drop."}
                ]
            },
            "critical_irrigation_stages": [
                {"stage": "Vegetative Growth", "days": "25–35 DAS", "water_need": "Light irrigation only; excess water causes tall leafy growth with fewer bolls"},
                {"stage": "Flowering & Square Formation", "days": "50–70 DAS", "water_need": "Critical moisture period — dry stress triggers square shedding"},
                {"stage": "Boll Development", "days": "80–110 DAS", "water_need": "Keep even soil moisture until first bolls begin opening cleanly"}
            ],
            "common_pests": [
                {
                    "pest_name": "Pink Bollworm & Sucking Pests (Whitefly / Jassids)",
                    "local_name": "Ilavampaalai Puzhu / Saaru Urinji",
                    "damage_symptoms": "Rosette-shaped closed flowers, tiny boreholes inside green bolls, leaf curling or sticky honeydew on undersides.",
                    "field_scouting": "Check 20 plants weekly: turn lower leaves to count nymphs/whiteflies and open 10 green bolls to inspect for pink larvae or exit holes; track pheromone trap moth counts.",
                    "non_chemical_ipm": "Adopt timely sowing and avoid extending cotton beyond 160–170 days; remove infested shed squares/rosette flowers; set up 4–5 pink bollworm pheromone traps/acre and yellow sticky traps for whitefly; spray 5% NSKE neem or encourage ladybird beetles first.",
                    "chemical_precaution_only": "Never mix unrecommended cocktail sprays (synthetic pyrethroids early in the season flare whitefly!). Apply a single approved spray only when sucking pests or bollworms cross local KVK economic threshold. Check approved product label dose, wear full PPE, spray calm mornings/evenings, and obey waiting days before picking.",
                    "ipm_management": "Monitor leaves and green bolls weekly, hang pink bollworm pheromone traps + yellow sticky traps, pick out rosette flowers early, and start with neem (NSKE 5%). Escalate only after confirming threshold with KVK."
                }
            ],
            "source": "ICAR - Central Institute for Cotton Research (CICR) & TNAU Agritech Portal"
        },
        "groundnut": {
            "display_name": "Groundnut (Peanut)",
            "botanical_name": "Arachis hypogaea L.",
            "recommended_varieties": ["TMV 13", "VRI 8", "Kadiri Lepakshi (K-1812)", "CO 7"],
            "variety_profiles": [
                {
                    "name": "TMV 13 / VRI 8",
                    "season": "Rainfed Kharif & irrigated Rabi/Summer",
                    "duration": "100–110 days (bunch type)",
                    "soil_fit": "Loose sandy loam and red loamy soils (easy peg penetration)",
                    "water_need": "Moderate; avoid hard soil crust during pegging and pod set",
                    "why_choose": "Early uniform maturity and good kernel-to-shell shelling weight."
                },
                {
                    "name": "Kadiri Lepakshi (K-1812)",
                    "season": "Rainfed & low-input tracts",
                    "duration": "110–115 days",
                    "soil_fit": "Red sandy loam and light soils",
                    "water_need": "Drought-tolerant recovery after mid-season dry spells",
                    "why_choose": "Strong tolerance to dry spells and foliar leaf spots."
                }
            ],
            "recommended_seed_rate_kg_ha": 110.0,
            "sowing_windows": {
                "Kharif (Adipattam)": "June – July",
                "Rabi / Summer Irrigated": "December – January"
            },
            "npk_recommendation_kg_ha": {
                "total_n": 25.0,
                "total_p": 50.0,
                "total_k": 75.0,
                "split_schedule": "Groundnut fixes atmospheric nitrogen cleanly. Apply basal phosphorus, potash, and light starter urea at sowing; apply Gypsum (about 160–200 kg/acre) at pegging/earthing up around Day 40–45 for well-filled pods.",
                "plain_farmer_schedule": [
                    {"stage": "At Sowing (Basal)", "timing": "Day 0", "what_to_do": "Inoculate seed with Rhizobium and apply DAP + MOP + small starter urea in the root zone."},
                    {"stage": "Pegging & Earthing Up", "timing": "40–45 days after sowing", "what_to_do": "Apply agricultural Gypsum around root zones during earthing up so pods fill without empty shells ('pops')."}
                ]
            },
            "critical_irrigation_stages": [
                {"stage": "Flowering & Pegging", "days": "25–45 DAS", "water_need": "Keep topsoil loose and moist so pegs enter soil smoothly"},
                {"stage": "Pod Development", "days": "50–75 DAS", "water_need": "Critical moisture phase; avoid standing stagnant water"}
            ],
            "common_pests": [
                {
                    "pest_name": "Leaf Miner & Tikka Leaf Spot",
                    "local_name": "Ilai Surul Puzhu / Tikka Pulli Noi",
                    "damage_symptoms": "Small folded browned leaflets with tiny mines, or dark brown circular spots surrounded by yellow halos on older lower leaves.",
                    "field_scouting": "Inspect lower and middle leaves across 20 plants weekly starting Day 25 after rain or humid mornings.",
                    "non_chemical_ipm": "Rotate with cereal crops, clean volunteer plants, install light traps for leaf miner moths, avoid heavy dense shading, and try Trichoderma/neem options early.",
                    "chemical_precaution_only": "Treat only if defoliation or fresh leaf mines exceed threshold before pod filling. Ask your local KVK for a registered fungicide/insecticide, use label dosage per acre, wear PPE, and follow waiting periods before harvest.",
                    "ipm_management": "Scout lower leaves weekly from Day 25. Rotate away from continuous groundnut, use light traps for moths, and consult KVK if leaf spots spread quickly."
                }
            ],
            "source": "ICAR - Directorate of Groundnut Research (DGR) & TNAU Agritech Portal"
        },
        "sugarcane": {
            "display_name": "Sugarcane",
            "botanical_name": "Saccharum officinarum L.",
            "recommended_varieties": ["CO 86032", "CO 0238 (Karan 4)", "CO 11015 (Atulya)"],
            "variety_profiles": [
                {
                    "name": "CO 86032",
                    "season": "Main & Special planting",
                    "duration": "11–12 months",
                    "soil_fit": "Well-drained deep loam and clay loam",
                    "water_need": "Steady moisture; performs well under drip fertigation",
                    "why_choose": "Reliable mill recovery, good ratoon growth, and wide regional adaptability."
                },
                {
                    "name": "CO 11015 (Atulya)",
                    "season": "Early maturing cane zones",
                    "duration": "8–9 months (short duration)",
                    "soil_fit": "Medium fertile loam soils",
                    "water_need": "Saves 2–3 months of summer irrigation compared to 12-month cane",
                    "why_choose": "High early sucrose content for earlier factory crushing."
                }
            ],
            "recommended_seed_rate_kg_ha": 7500.0,
            "sowing_windows": {
                "Main Season": "December – February",
                "Early / Spring": "February – March"
            },
            "npk_recommendation_kg_ha": {
                "total_n": 275.0,
                "total_p": 62.5,
                "total_k": 112.5,
                "split_schedule": "Place basal DAP in furrows; split urea and potash cleanly across Days 30, 60, and 90 alongside weeding and earthing up.",
                "plain_farmer_schedule": [
                    {"stage": "Furrow Planting (Basal)", "timing": "Day 0", "what_to_do": "Apply phosphorus (DAP) in planting furrows along with compost/pressmud."},
                    {"stage": "Tillering Splits", "timing": "30, 60, and 90 days after planting", "what_to_do": "Divide urea and potash into 3 equal pocket applications followed by light irrigation and earthing up."}
                ]
            },
            "critical_irrigation_stages": [
                {"stage": "Germination & Sett Sprouting", "days": "0–35 DAP", "water_need": "Frequent light irrigations to keep buds moist without waterlogging"},
                {"stage": "Tillering & Grand Growth", "days": "45–210 DAP", "water_need": "High water demand; drip + trash mulching cuts evaporation markedly"},
                {"stage": "Ripening / Pre-Harvest", "days": "Last 30 days", "water_need": "Gradually extend irrigation interval so cane sugar concentrates"}
            ],
            "common_pests": [
                {
                    "pest_name": "Early Shoot Borer & Red Rot",
                    "local_name": "Kuruval Thulaipan / Sivappu Azhugal",
                    "damage_symptoms": "Dead heart with foul odor when pulled cleanly in young shoots, or reddened split cane stalks with white cross-bands.",
                    "field_scouting": "Walk young cane furrows weekly up to 90 days for drying central shoots; split suspected yellow stalks near base to check for red rot discoloration.",
                    "non_chemical_ipm": "Use healthy disease-free setts from nursery plots, apply sugarcane trash mulching between rows (suppresses shoot borer naturally), earth up lightly around Day 45, and remove/burn red-rot clumps safely.",
                    "chemical_precaution_only": "Avoid stagnant water or ratooning red-rot fields. Only use KVK-recommended targeted biological/chemical options if shoot borer crosses threshold, strictly following label PPE and dosage.",
                    "ipm_management": "Select clean nursery setts, spread cane trash mulch between rows to deter early shoot borer, remove red-rot clumps early, and ask local KVK/mill cane officer before any chemical step."
                }
            ],
            "source": "ICAR - Sugarcane Breeding Institute (SBI) & TNAU Agritech Portal"
        }
    }

    @classmethod
    def get_crop_advisory(cls, crop_name: str, growth_stage: Optional[str] = None) -> Dict[str, Any]:
        """Lookup expert research advisory for crop with honest fallback notice if uncatalogued."""
        c_lower = (crop_name or "").lower()
        key = None
        if "corn" in c_lower or "maize" in c_lower:
            key = "corn"
        elif "soy" in c_lower:
            key = "soybean"
        elif "rice" in c_lower or "paddy" in c_lower:
            key = "paddy"
        elif "wheat" in c_lower:
            key = "wheat"
        elif "cotton" in c_lower:
            key = "cotton"
        elif "groundnut" in c_lower or "peanut" in c_lower:
            key = "groundnut"
        elif "sugarcane" in c_lower or "cane" in c_lower:
            key = "sugarcane"

        matched = key is not None
        crop_info = cls.KNOWLEDGE_BASE[key] if key else {
            "display_name": f"{crop_name or 'Your Crop'} (General Field Guide)",
            "botanical_name": "Crop-specific guide pending local verification",
            "recommended_varieties": ["Ask local KVK / seed center for season-suited certified seed"],
            "variety_profiles": [
                {
                    "name": "Local Certified Variety",
                    "season": "Match your local sowing season",
                    "duration": "Check local KVK seasonal chart",
                    "soil_fit": "Match field drainage and texture",
                    "water_need": "Check local irrigation water availability",
                    "why_choose": f"Specific variety details for '{crop_name}' are not yet saved in GeoPulse; call Kisan Helpline 1800-180-1551 for exact local hybrids."
                }
            ],
            "recommended_seed_rate_kg_ha": 0.0,
            "sowing_windows": {"Local Season": "Follow local KVK / agriculture department calendar"},
            "npk_recommendation_kg_ha": {
                "total_n": 0.0,
                "total_p": 0.0,
                "total_k": 0.0,
                "split_schedule": "Crop-specific nutrient chart is not stored yet for this crop. Use a Soil Health Card or call Kisan Helpline 1800-180-1551 before applying bulk fertilizer.",
                "plain_farmer_schedule": [
                    {"stage": "Soil Test First", "timing": "Before planting", "what_to_do": "Verify crop-specific Urea, DAP, and Potash quantities with your local agriculture office before buying fertilizer."}
                ]
            },
            "critical_irrigation_stages": [
                {"stage": "Flowering & Fruiting", "days": "Check crop phase", "water_need": "Avoid dry stress during flowering and fruit/grain fill; check topsoil 10 cm deep by hand"}
            ],
            "common_pests": [
                {
                    "pest_name": "Regular Crop Scouting (General IPM)",
                    "local_name": "Field Check",
                    "damage_symptoms": "Check leaf undersides, growing tips, and fruits every 4–5 days for holes, spots, or curling.",
                    "field_scouting": "Walk 20 random plants across the plot before deciding on any spray.",
                    "non_chemical_ipm": "Keep weeds cleared around bunds, remove heavily damaged leaves/fruits early, and use sticky/pheromone traps or gentle neem extract first.",
                    "chemical_precaution_only": "Never spray unverified mixtures. Ask your nearest KVK or Kisan Call Center (1800-180-1551) for an approved product and label dosage for this specific crop.",
                    "ipm_management": "Inspect 20 plants weekly, clear damaged parts and weeds first, and confirm any treatment with local KVK (1800-180-1551)."
                }
            ],
            "source": "ICAR / KVK General Good Agricultural Practices (Crop not in local preset)"
        }

        return {
            "crop": crop_info["display_name"],
            "is_exact_crop_match": matched,
            "botanical_name": crop_info["botanical_name"],
            "growth_stage_inquired": growth_stage or "Vegetative to Flowering",
            "recommended_varieties": crop_info["recommended_varieties"],
            "variety_profiles": crop_info["variety_profiles"],
            "seed_rate_kg_ha": crop_info["recommended_seed_rate_kg_ha"],
            "sowing_windows": crop_info["sowing_windows"],
            "fertilizer_schedule": crop_info["npk_recommendation_kg_ha"],
            "critical_watering_stages": crop_info["critical_irrigation_stages"],
            "pest_and_disease_ipm": crop_info["common_pests"],
            "government_helpline": "Kisan Call Center: 1800-180-1551 (Toll-Free, 6 AM - 10 PM, 22 languages)",
            "official_source": crop_info["source"]
        }
