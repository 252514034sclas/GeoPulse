package com.geopulse.app.util

import com.geopulse.app.map.GeospatialMath
import com.geopulse.app.network.GeoJsonFeatureCollectionDto
import com.google.gson.GsonBuilder
import java.util.Locale

data class IrrigationUiState(
    val waterNeeded: Boolean,
    val badgePositive: Boolean,
    val badgeLabel: String,
    val displayDepthMm: Double?,
    val displayVolumeLitres: Long?,
    val hasValidArea: Boolean,
    val areaCaption: String,
    val cropDemandDisplay: String,
    val soilMoistureDisplay: String,
    val formulaNote: String,
    val methodologyNote: String
)

data class SatelliteVigorUiState(
    val hasMeasuredNdvi: Boolean,
    val vigorFraction: Float,
    val vigorPercent: Int?,
    val statusText: String,
    val observationDateDisplay: String,
    val adviceText: String,
    val freshnessNotice: String,
    val ndviChipValue: String
)

data class YieldEstimateUiState(
    val headline: String,
    val missingInputs: List<String>,
    val detailText: String,
    val progressDisplay: String,
    val harvestInDisplay: String
)

data class FieldWorkabilityUiState(
    val statusTier: String, // "UNAVAILABLE", "CAUTION", "DRY", "WORKABLE"
    val statusHeadline: String,
    val advice: String,
    val moistureDisplay: String,
    val workabilityDisplay: String,
    val windDisplay: String
)

data class OrganicSoilUiState(
    val soilTypeDisplay: String,
    val carbonDisplay: String,
    val moistureDisplay: String,
    val subtitle: String,
    val recommendation: String,
    val disclosureNote: String
)

object SecondaryScreenHelper {

    fun evaluateYieldEstimate(
        cropType: String,
        areaAcres: Double,
        sowingDate: String?,
        ndviValue: Double?,
        expectedYieldRange: String?,
        stageLabel: String?,
        daysToHarvest: Int?,
        progressPct: Int?,
        isTamil: Boolean,
        daysAfterSowing: Int? = null
    ): YieldEstimateUiState {
        val missing = mutableListOf<String>()
        if (sowingDate.isNullOrBlank()) {
            missing.add(if (isTamil) "விதைப்பு தேதி" else "Sowing date")
        }
        if (ndviValue == null) {
            missing.add(if (isTamil) "மேகமற்ற NDVI" else "Cloud-free satellite NDVI")
        }
        if (expectedYieldRange.isNullOrBlank()) {
            missing.add(if (isTamil) "TNAU/ICAR விளைச்சல் குறிப்பு" else "TNAU/ICAR yield benchmark")
        }

        val formattedAreaAc = GeospatialMath.formatAcres(areaAcres)
        val headline = if (!expectedYieldRange.isNullOrBlank()) {
            if (isTamil) {
                "மாதிரி மதிப்பீடு ($cropType · ${formattedAreaAc.replace(" ac", " ஏக்கர்")}): $expectedYieldRange"
            } else {
                "Model Benchmark Estimate ($cropType · $formattedAreaAc): $expectedYieldRange"
            }
        } else {
            if (isTamil) {
                "விளைச்சல் மதிப்பீடு கிடைக்கவில்லை ($cropType)"
            } else {
                "Model Benchmark Estimate Unavailable ($cropType)"
            }
        }

        val stagePart = stageLabel?.takeIf { it.isNotBlank() }
            ?: if (isTamil) "வளர்ச்சி நிலை கிடைக்கவில்லை." else "Phenological stage unavailable."
        val ndviPart = if (ndviValue != null) {
            if (isTamil) "பதிவான NDVI: ${String.format(Locale.US, "%.2f", ndviValue)}."
            else "Observed NDVI: ${String.format(Locale.US, "%.2f", ndviValue)}."
        } else {
            if (isTamil) "சமீபத்திய மேகமற்ற NDVI இல்லை." else "No recent cloud-free NDVI observation."
        }
        val overduePart = if (daysAfterSowing != null && daysAfterSowing > 160) {
            if (isTamil) " விதைப்பு தேதி ($daysAfterSowing நாட்கள்) வழக்கமான பருவத்தைத் தாண்டியுள்ளது; புதிய பருவ விதைப்பு தேதியைப் புதுப்பிக்கவும்."
            else " Note: Sowing date ($daysAfterSowing days ago) is past a typical single-season harvest window — confirm harvest or update sowing date."
        } else {
            ""
        }
        val missingPart = if (missing.isNotEmpty()) {
            if (isTamil) "விடுபட்ட உள்ளீடுகள்: ${missing.joinToString(", ")}."
            else "Missing inputs: ${missing.joinToString(", ")}."
        } else {
            if (isTamil) "மதிப்பீடு — வானிலை மற்றும் மேலாண்மையைப் பொறுத்து உண்மையான விளைச்சல் மாறுபடும்."
            else "Estimate only — actual harvest depends on seasonal weather and field management."
        }

        val unavail = if (isTamil) "கிடைக்கவில்லை" else "Unavailable"
        return YieldEstimateUiState(
            headline = headline,
            missingInputs = missing,
            detailText = "$stagePart $ndviPart$overduePart $missingPart",
            progressDisplay = progressPct?.let { "$it%" } ?: unavail,
            harvestInDisplay = daysToHarvest?.let { "~$it d" } ?: unavail
        )
    }

    fun evaluateFieldWorkability(
        cropType: String,
        moisturePct: Double?,
        isSafeNow: Boolean?,
        windKmh: Double?,
        weatherVerdict: String?,
        isTamil: Boolean
    ): FieldWorkabilityUiState {
        val unavail = if (isTamil) "கிடைக்கவில்லை" else "Unavailable"
        val windDisplay = windKmh?.let { "${String.format(Locale.US, "%.1f", it)} km/h" } ?: unavail
        val moistureDisplay = moisturePct?.let { "${String.format(Locale.US, "%.0f", it)}%" } ?: unavail

        if (moisturePct == null && isSafeNow == null) {
            return FieldWorkabilityUiState(
                statusTier = "UNAVAILABLE",
                statusHeadline = if (isTamil) "மண் பணி நிலை கிடைக்கவில்லை" else "Soil Workability Unavailable",
                advice = if (isTamil)
                    "மண் ஈரப்பதம் மற்றும் வானிலை அளவீடுகள் இல்லாததால் இயந்திரப் பணி நிலையை மதிப்பிட முடியவில்லை."
                else
                    "Soil moisture and live weather telemetry are currently unavailable; inspect field topsoil directly before machinery entry.",
                moistureDisplay = unavail,
                workabilityDisplay = unavail,
                windDisplay = unavail
            )
        }

        val compactionRisk = (moisturePct != null && moisturePct > 75.0) || (isSafeNow == false)
        if (compactionRisk) {
            return FieldWorkabilityUiState(
                statusTier = "CAUTION",
                statusHeadline = if (isTamil) "எச்சரிக்கை: ஈரப்பதம் / வானிலை தாமதம்" else "Caution: Wet Soil / Weather Hold",
                advice = weatherVerdict?.takeIf { it.isNotBlank() } ?: if (isTamil)
                    "அதிக மண் ஈரப்பதம் அல்லது பாதகமான வானிலை; மண் இறுக்கத்தைத் தவிர்க்க கனரக இயந்திரங்களைத் தவிர்க்கவும்."
                else
                    "High moisture or adverse weather detected; defer heavy tractor tillage to prevent soil compaction.",
                moistureDisplay = moistureDisplay,
                workabilityDisplay = if (isTamil) "தவிர்க்கவும்" else "Hold",
                windDisplay = windDisplay
            )
        }

        if (moisturePct != null && moisturePct < 30.0) {
            return FieldWorkabilityUiState(
                statusTier = "DRY",
                statusHeadline = if (isTamil) "வறண்ட மேல்மண்: லேசான முன்-பாசனம் உதவும்" else "Dry Topsoil: Pre-Irrigation Conditioning",
                advice = if (isTamil)
                    "$cropType வயலில் மேல்மண் வறண்டுள்ளது; கடின உழவுக்கு முன் லேசான ஈரப்பதம் உதவும்."
                else
                    "Topsoil on $cropType is dry (${moistureDisplay}); light pre-tillage conditioning reduces clodding.",
                moistureDisplay = moistureDisplay,
                workabilityDisplay = if (isTamil) "உலர்ந்தது" else "Dry",
                windDisplay = windDisplay
            )
        }

        return FieldWorkabilityUiState(
            statusTier = "WORKABLE",
            statusHeadline = if (isTamil) "மண் நிலை: உறுதியானது & பணிக்கு உகந்தது" else "Soil Condition: Workable",
            advice = if (isTamil)
                "$cropType வயலில் களை எடுத்தல் மற்றும் இடை உழவுக்கு உகந்த நேரம்."
            else
                "Measured conditions support inter-row weeding and light tractor passes on $cropType.",
            moistureDisplay = moistureDisplay,
            workabilityDisplay = if (isTamil) "உகந்தது" else "Workable",
            windDisplay = windDisplay
        )
    }

    fun evaluateOrganicSoil(
        cropType: String,
        soilType: String?,
        moisturePct: Double?,
        isTamil: Boolean
    ): OrganicSoilUiState {
        val unavail = if (isTamil) "கிடைக்கவில்லை" else "Unavailable"
        val cleanSoil = soilType?.takeIf { it.isNotBlank() } ?: unavail
        val moistureDisplay = moisturePct?.let { "${String.format(Locale.US, "%.0f", it)}%" } ?: unavail
        val cropLower = cropType.lowercase(Locale.US)

        val recommendation = when {
            cropLower.contains("soy") || cropLower.contains("groundnut") || cropLower.contains("pulse") ->
                if (isTamil) "ரைசோபியம் + பாஸ்போபாக்டீரியா உயிர் உரத்துடன் தொழு உரம் இடவும்."
                else "Pair FYM/vermicompost with Rhizobium & Phosphobacteria biofertilizer (2 kg/ha) to boost biological N fixation."
            cropLower.contains("paddy") || cropLower.contains("rice") ->
                if (isTamil) "நடவுக்கு முன் பசுந்தாள் உரம் (தக்கைப்பூண்டு) & அசோஸ்பைரில்லம் இடவும்."
                else "Incorporate Green Manure (Dhaincha/Sunhemp) before puddling and apply Azospirillum biofertilizer."
            else ->
                if (isTamil) "உழவுக்கு முன் தொழு உரம் அல்லது மண்புழு உரம் இட்டு பயறு வகை பயிர் சுழற்சி செய்யவும்."
                else "Incorporate well-decomposed FYM or vermicompost before tilling and rotate with pulse/legume crops."
        }

        return OrganicSoilUiState(
            soilTypeDisplay = cleanSoil,
            carbonDisplay = if (isTamil) "ஆய்வு தேவை" else "Unavailable (Lab)",
            moistureDisplay = moistureDisplay,
            subtitle = if (isTamil) "$cropType (${cleanSoil}) வயலுக்கான இயற்கை மண் வள ஆலோசனை" else "Natural soil health guidance for $cropType (Soil: $cleanSoil)",
            recommendation = recommendation,
            disclosureNote = if (isTamil)
                "குறிப்பு: துல்லியமான மண் கரிமக் கார்பன் (SOC%) மற்றும் NPK அளவுகளுக்கு ஆய்வக மண் பரிசோதனை அவசியம்."
            else
                "Measured SOC% unavailable from satellite alone; lab Soil Health Card testing is required for exact Organic Carbon % and NPK figures."
        )
    }

    fun evaluateIrrigationUi(
        recommendation: String?,
        recommendationTa: String?,
        recommendedDepthMm: Double?,
        totalWaterVolumeLitres: Long?,
        fieldAreaHa: Double,
        dailyCropWaterDemandMm: Double?,
        currentMoisturePct: Double?,
        isTamil: Boolean
    ): IrrigationUiState {
        val unavail = if (isTamil) "கிடைக்கவில்லை" else "Unavailable"
        val recUpper = (recommendation ?: "").uppercase(Locale.US)
        val explicitNoWater = recUpper.contains("NO IRRIGATION") ||
            recUpper.contains("NO ") ||
            recUpper.startsWith("NO") ||
            recUpper.contains("WAIT") ||
            recUpper.contains("ADEQUATE") ||
            recUpper.contains("SUFFICIENT") ||
            recUpper.contains("OPTIMAL") ||
            recUpper.contains("HOLD") ||
            recUpper.contains("DRAIN") ||
            recUpper.contains("RESTRICTED") ||
            recUpper.contains("INSPECT")
        val hasValidArea = fieldAreaHa > 0.0
        val depthRaw = recommendedDepthMm ?: 0.0
        val waterNeeded = recommendation != null && !explicitNoWater && depthRaw > 0.0
        val displayDepth = when {
            recommendation == null -> null
            !waterNeeded -> 0.0
            else -> recommendedDepthMm
        }
        val displayVolume = when {
            recommendation == null -> null
            !waterNeeded -> 0L
            !hasValidArea -> null
            else -> totalWaterVolumeLitres ?: kotlin.math.round(depthRaw * fieldAreaHa * 10000.0).toLong()
        }
        val areaFormatted = if (hasValidArea) GeospatialMath.formatHectares(fieldAreaHa) else unavail
        val areaFormattedTa = if (hasValidArea) areaFormatted.replace(" ha", " ஹெக்டேர்") else unavail
        val badgeLabel = when {
            recommendation == null -> unavail
            isTamil && !recommendationTa.isNullOrBlank() -> recommendationTa
            else -> recommendation
        }
        val areaCaption = if (!hasValidArea) {
            if (isTamil) "நீர் அளவை (லிட்டர்) கணக்கிட வயல் பரப்பளவு தேவை. முதலில் வயல் எல்லையை வரையவும்."
            else "Verified field area is required before calculating pump litres. Trace your parcel boundary first."
        } else {
            if (isTamil) "$areaFormattedTa நிலத்திற்கான பயிர் நீர் சமநிலைப்படி கணக்கிடப்பட்டது."
            else "Calculated from crop water balance and forecasted rainfall for your $areaFormatted parcel."
        }
        val cropDemandDisplay = dailyCropWaterDemandMm?.takeIf { it > 0.0 }?.let {
            String.format(Locale.US, "%.1f mm/d", it)
        } ?: unavail
        val soilMoistureDisplay = currentMoisturePct?.takeIf { it > 0.0 || waterNeeded }?.let {
            "${it.toInt()}%"
        } ?: unavail
        val formulaNote = if (isTamil) {
            "• அடிப்படை அளவீடு: 1 ஹெக்டேர் நிலத்தில் 1 மிமீ நீர் ஆழம் = 10,000 லிட்டர் (10 கன மீட்டர்)."
        } else {
            "• Physical Conversion: 1 mm water depth over 1 hectare = 10,000 Litres (10 m³)."
        }
        val methodologyNote = if (isTamil) {
            if (hasValidArea) "• $areaFormattedTa நிலத்திற்கு உள்ளூர் வானிலை ஆவியாதல் (ET₀) மற்றும் மண் ஈரப்பத சமநிலை அடிப்படையில் கணக்கிடப்பட்டது."
            else "• வயல் பரப்பளவு பதிவு செய்யப்பட்ட பின்னரே மொத்த நீர் அளவு கணக்கிடப்படும்."
        } else {
            if (hasValidArea) "• Crop water balance derived from local evapotranspiration (ET₀), forecasted rainfall, and soil moisture model for $areaFormatted."
            else "• Total water litres remain withheld until a valid parcel area is registered."
        }
        return IrrigationUiState(
            waterNeeded = waterNeeded,
            badgePositive = explicitNoWater || !waterNeeded,
            badgeLabel = badgeLabel,
            displayDepthMm = displayDepth,
            displayVolumeLitres = displayVolume,
            hasValidArea = hasValidArea,
            areaCaption = areaCaption,
            cropDemandDisplay = cropDemandDisplay,
            soilMoistureDisplay = soilMoistureDisplay,
            formulaNote = formulaNote,
            methodologyNote = methodologyNote
        )
    }

    fun evaluateSatelliteVigorUi(
        ndviValue: Double?,
        dataType: String?,
        recordedDate: String?,
        laymanAdvice: String?,
        disclaimer: String?,
        isTamil: Boolean
    ): SatelliteVigorUiState {
        val unavail = if (isTamil) "கிடைக்கவில்லை" else "Unavailable"
        val isScreeningFallback = dataType.equals("CANOPY_SCREENING_FALLBACK", ignoreCase = true)
        val isUnavailable = ndviValue == null && !isScreeningFallback || dataType.equals("UNAVAILABLE", ignoreCase = true)
        val hasMeasured = ndviValue != null && !dataType.equals("UNAVAILABLE", ignoreCase = true)
        val clampedNdvi = if (hasMeasured) ndviValue!!.toFloat().coerceIn(0f, 1f) else 0f
        val pct = if (hasMeasured) (clampedNdvi * 100f).toInt().coerceIn(0, 100) else null
        val statusText = when {
            isScreeningFallback -> if (isTamil) "வளர்ச்சி நிலை மதிப்பீடு" else "Canopy Stress Screening"
            isUnavailable -> if (isTamil) "செயற்கைக்கோள் அளவீடு இல்லை" else "No Cloud-Free Observation"
            clampedNdvi >= 0.70f -> if (isTamil) "சிறந்த வளர்ச்சி" else "Healthy Growth"
            clampedNdvi >= 0.40f -> if (isTamil) "மிதமான வளர்ச்சி" else "Moderate Vigor"
            else -> if (isTamil) "பலவீனமான வளர்ச்சி" else "Low Vigor / Stressed"
        }
        val cleanDate = when {
            isScreeningFallback -> recordedDate?.takeIf { it.isNotBlank() } ?: if (isTamil) "மதிப்பீடு" else "Screening"
            isUnavailable -> unavail
            else -> recordedDate?.takeIf { it.isNotBlank() } ?: unavail
        }
        val adviceText = when {
            isScreeningFallback && !laymanAdvice.isNullOrBlank() -> laymanAdvice
            isScreeningFallback -> if (isTamil) {
                "மேகமூட்டம் காரணமாக நேரடி செயற்கைக்கோள் படம் கிடைக்காவிட்டாலும், வானிலை & வளர்ச்சி நிலை அடிப்படையில் பயிர் கண்காணிக்கப்படுகிறது."
            } else {
                "Recent optical passes were cloudy; canopy condition is screened from crop stage, weather, and root moisture."
            }
            isUnavailable -> if (isTamil) {
                "இந்த வயலுக்கு சமீபத்திய மேகமில்லா செயற்கைக்கோள் NDVI அளவீடு கிடைக்கவில்லை. களத்தில் பயிர் இலை நிறத்தை நேரடியாகப் பார்க்கவும்."
            } else {
                "No recent cloud-free satellite NDVI observation is available for this parcel. Inspect leaf color directly in the field while weather water balance remains active."
            }
            isTamil && !laymanAdvice.isNullOrBlank() && laymanAdvice.any { it in '\u0B80'..'\u0BFF' } -> laymanAdvice
            isTamil -> when {
                clampedNdvi >= 0.70f -> "செயற்கைக்கோள் பசுமை அளவு (${String.format(Locale.US, "%.2f", clampedNdvi)}) பயிர் இலை வளர்ச்சி சிறப்பாக உள்ளதைக் காட்டுகிறது. வழக்கமான பாசனம் மற்றும் கண்காணிப்பைத் தொடரவும்."
                clampedNdvi >= 0.40f -> "செயற்கைக்கோள் பசுமை அளவு (${String.format(Locale.US, "%.2f", clampedNdvi)}) மிதமான வளர்ச்சியைக் காட்டுகிறது. மண் ஈரப்பதம் மற்றும் இலைகளில் சத்துக் குறைபாடு உள்ளதா என வயலில் சரிபார்க்கவும்."
                else -> "செயற்கைக்கோள் பசுமை அளவு (${String.format(Locale.US, "%.2f", clampedNdvi)}) குறைவாக உள்ளது. நீர் பற்றாக்குறை, பூச்சி அல்லது இலை மஞ்சளாதல் உள்ளதா என வயலில் ஆய்வு செய்யவும்."
            }
            !laymanAdvice.isNullOrBlank() && !laymanAdvice.contains("No recent cloud-free", ignoreCase = true) -> laymanAdvice
            else -> "Measured satellite NDVI is ${String.format(Locale.US, "%.2f", clampedNdvi)} ($statusText). Confirm crop foliage uniformity directly in the field."
        }
        val freshnessNotice = when {
            !isTamil && !disclaimer.isNullOrBlank() -> disclaimer
            isScreeningFallback && isTamil -> "வானிலை & GDD வளர்ச்சி நிலை மதிப்பீடு (நேரடி NDVI பிக்சல் அல்ல)."
            isTamil -> "கடைசி பார்வை: $cleanDate · இடைவெளி: ~5-நாள் சுழற்சி பார்வை · Level-2A BOA (தொடர் நேரலை அல்ல)."
            else -> "Latest Observation: $cleanDate · Orbital revisit: ~5-day pass · Processing: Level-2A BOA (Not a continuous live feed)."
        }
        val ndviChip = when {
            hasMeasured -> String.format(Locale.US, "%.3f", clampedNdvi)
            isScreeningFallback -> if (isTamil) "மதிப்பீடு" else "Screened"
            else -> unavail
        }
        return SatelliteVigorUiState(
            hasMeasuredNdvi = hasMeasured,
            vigorFraction = clampedNdvi,
            vigorPercent = pct,
            statusText = statusText,
            observationDateDisplay = cleanDate,
            adviceText = adviceText,
            freshnessNotice = freshnessNotice,
            ndviChipValue = ndviChip
        )
    }

    fun isGeoJsonExportReady(featureCount: Int, fileWritten: Boolean): Boolean {
        return featureCount > 0 && fileWritten
    }

    fun serializeGeoJsonFeatureCollection(collection: GeoJsonFeatureCollectionDto): String {
        return GsonBuilder()
            .setPrettyPrinting()
            .serializeNulls()
            .create()
            .toJson(collection)
    }
}
