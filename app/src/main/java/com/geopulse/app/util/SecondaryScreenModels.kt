package com.geopulse.app.util

import com.geopulse.app.network.GeoJsonFeatureCollectionDto
import com.google.gson.GsonBuilder
import java.util.Locale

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

        val headline = if (!expectedYieldRange.isNullOrBlank()) {
            if (isTamil) {
                "மாதிரி மதிப்பீடு ($cropType · ${String.format(Locale.US, "%.1f", areaAcres)} ஏக்கர்): $expectedYieldRange"
            } else {
                "Model Benchmark Estimate ($cropType · ${String.format(Locale.US, "%.1f", areaAcres)} ac): $expectedYieldRange"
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
