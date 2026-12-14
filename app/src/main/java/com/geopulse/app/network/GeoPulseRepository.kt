package com.geopulse.app.network

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class GeoPulseRepository(
    private val api: GeoPulseApiService = ApiClient.service
) {
    suspend fun getDashboardSummary(fieldId: Int? = null): DashboardSummaryDto = withContext(Dispatchers.IO) {
        try {
            val response = api.getDashboardSummary(fieldId)
            if (response.isSuccessful && response.body() != null) {
                return@withContext response.body()!!
            }
        } catch (_: Exception) {
            // Live network call failed: return clear offline empty state
        }
        return@withContext DashboardSummaryDto(
            farmerName = "Farmer",
            farmName = "My Farm",
            totalFields = 0,
            activeAlertsCount = 0,
            averageSoilMoisture = 0.0,
            averageCropVigor = 0.0,
            sprayingSafeToday = false,
            fields = emptyList(),
            todaysTasks = emptyList(),
            weather = null,
            mandiHighlights = emptyList()
        )
    }

    suspend fun getFields(): List<FieldDto> = withContext(Dispatchers.IO) {
        try {
            val response = api.getFields()
            if (response.isSuccessful && response.body() != null) {
                return@withContext response.body()!!
            }
        } catch (_: Exception) {}
        return@withContext emptyList()
    }

    suspend fun getFieldsGeoJson(): GeoJsonFeatureCollectionDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.getFieldsGeoJson()
            if (response.isSuccessful && response.body() != null) {
                return@withContext response.body()!!
            }
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getSatelliteHealth(fieldId: Int): SatelliteRecordDto = withContext(Dispatchers.IO) {
        try {
            val response = api.getSatelliteHealth(fieldId)
            if (response.isSuccessful && response.body() != null) {
                return@withContext response.body()!!
            }
        } catch (_: Exception) {}

        return@withContext SatelliteRecordDto(
            id = 0,
            fieldId = fieldId,
            recordedDate = "",
            ndviValue = null,
            ndwiValue = null,
            chlorophyllSpad = null,
            canopyCoverPct = null,
            healthStatus = "Data Unavailable",
            laymanAdvice = "Satellite observation is currently unavailable for this parcel. Please ensure live internet connectivity and retry.",
            disclaimer = "No Live Satellite Data",
            provenance = null,
            dataType = "UNAVAILABLE",
            cloudMaskApplied = null,
            isCached = false,
            acquisitionTime = null
        )
    }

    suspend fun getSatelliteMoisture(fieldId: Int): SoilMoistureDto = withContext(Dispatchers.IO) {
        try {
            val response = api.getSatelliteMoisture(fieldId)
            if (response.isSuccessful && response.body() != null) {
                return@withContext response.body()!!
            }
        } catch (_: Exception) {}

        return@withContext SoilMoistureDto(
            id = 0,
            fieldId = fieldId,
            moisturePercentage = 52.0,
            depthCm = 28.0,
            status = "Provisional Estimate",
            wateringAdvice = "Live connection unavailable. Inspect root-zone soil 10 cm deep by hand before running irrigation pumps.",
            dataSource = "Offline Soil-Crop Provisional Guidance",
            informationType = "MODEL_ESTIMATED",
            confidence = "VERY_LOW",
            fallbackLevel = 5,
            farmerMessage = "Backend unreachable. Using provisional guidance — inspect topsoil before irrigating."
        )
    }

    suspend fun getIrrigationRecommendation(fieldId: Int, method: String = "drip"): IrrigationDto = withContext(Dispatchers.IO) {
        try {
            val response = api.getIrrigationRecommendation(fieldId, method)
            if (response.isSuccessful && response.body() != null) {
                return@withContext response.body()!!
            }
        } catch (_: Exception) {}

        return@withContext IrrigationDto(
            fieldAreaHa = 0.0,
            fieldAreaAcres = 0.0,
            crop = "",
            growthStage = "",
            dailyCropWaterDemandMm = 0.0,
            currentMoisturePct = 0.0,
            irrigationRecommendation = "INSPECT_SOIL_FIRST",
            actionExplanation = "Backend unreachable right now. As a safe provisional step, check root-zone soil 10–15 cm deep with a hand trowel before irrigating and retry once online.",
            recommendedTiming = "Early morning (06:00–08:30 AM) only if topsoil is dry",
            recommendedDepthMm = 0.0,
            totalWaterVolumeLitres = 0L,
            totalWaterVolumeM3 = 0.0,
            confidence = "Very Low (Offline Provisional)",
            informationType = "MODEL_ESTIMATED",
            minimumInfoNeeded = listOf("Restore backend connection", "Log manual soil moisture observation")
        )
    }

    suspend fun getSowingRecommendation(fieldId: Int, season: String = "Kharif"): SowingDto = withContext(Dispatchers.IO) {
        try {
            val response = api.getSowingRecommendation(fieldId, season)
            if (response.isSuccessful && response.body() != null) {
                return@withContext response.body()!!
            }
        } catch (_: Exception) {}

        return@withContext SowingDto(
            cropName = "",
            fieldAreaHa = 0.0,
            fieldAreaAcres = 0.0,
            recommendedVariety = "Consult Local Extension",
            season = season,
            duration = "",
            soilSuitability = "Data unavailable offline.",
            recommendedSowingWindow = "Check local agricultural university calendar.",
            soilPreparationSteps = "Standard agronomic practices.",
            seedRatePerHaKg = 0.0,
            seedRatePerAcreKg = 0.0,
            totalSeedRequiredKg = 0.0,
            approxBagsNeeded = "0",
            plantingGeometry = "",
            sowingDepth = "",
            expectedYieldRange = "",
            totalWaterRequirement = "",
            authoritativeSource = "TNAU / ICAR"
        )
    }

    suspend fun validateLandPolygon(boundaryWkt: String, areaAcres: Double? = null): LandValidationResponseDto = withContext(Dispatchers.IO) {
        try {
            val response = api.validateLand(LandValidationRequestDto(boundaryWkt = boundaryWkt, areaAcres = areaAcres))
            if (response.isSuccessful && response.body() != null) {
                return@withContext response.body()!!
            }
            val errCode = response.code()
            val rawErr = response.errorBody()?.string()
            val parsedDetail = rawErr?.takeIf { it.isNotBlank() }?.let { raw ->
                try {
                    val json = com.google.gson.JsonParser.parseString(raw).asJsonObject
                    json.getAsJsonObject("detail")?.get("message")?.asString
                        ?: json.get("detail")?.asString
                } catch (_: Exception) {
                    null
                }
            }
            if (errCode == 401) {
                return@withContext LandValidationResponseDto(
                    status = "UNAVAILABLE",
                    isAgriculturalValid = false,
                    canRegister = false,
                    confidenceLevel = "LOW",
                    title = "Session Expired — Sign In Required",
                    farmerMessage = parsedDetail ?: "Please sign in again to verify and save your field boundary.",
                    farmerMessageTa = "தொடர மீண்டும் உள்நுழையவும்.",
                    recommendedAction = "Log in again and retry Verify & Save.",
                    retryRecommended = true
                )
            }
            return@withContext LandValidationResponseDto(
                status = "UNAVAILABLE",
                isAgriculturalValid = false,
                canRegister = false,
                confidenceLevel = "LOW",
                title = "Land Verification Error (HTTP $errCode)",
                farmerMessage = parsedDetail ?: "Verification server returned HTTP $errCode. Please check polygon vertices and retry.",
                farmerMessageTa = "நில சரிபார்ப்பு பிழை (HTTP $errCode). மீண்டும் முயற்சிக்கவும்.",
                recommendedAction = "Retry land check.",
                retryRecommended = true
            )
        } catch (e: Exception) {
            return@withContext LandValidationResponseDto(
                status = "UNAVAILABLE",
                isAgriculturalValid = false,
                canRegister = false,
                confidenceLevel = "LOW",
                title = "Land Verification Temporarily Unavailable",
                farmerMessage = "Could not reach GeoPulse land verification services (${e.javaClass.simpleName}). Confirm backend connection and retry.",
                farmerMessageTa = "நில சரிபார்ப்பு சேவைகள் தற்போது கிடைக்கவில்லை. மீண்டும் முயற்சிக்கவும்.",
                recommendedAction = "Ensure backend server is running and retry.",
                retryRecommended = true
            )
        }
    }

    suspend fun createValidatedDrawnField(name: String, cropType: String, boundaryWkt: String): FieldCreateOutcome = withContext(Dispatchers.IO) {
        try {
            val response = api.createDrawnField(name, cropType, boundaryWkt)
            if (response.isSuccessful && response.body() != null) {
                return@withContext FieldCreateOutcome.Success(response.body()!!)
            }
            val rawErr = response.errorBody()?.string()
            if (!rawErr.isNullOrBlank()) {
                try {
                    val json = com.google.gson.JsonParser.parseString(rawErr).asJsonObject
                    val detailObj = json.getAsJsonObject("detail")
                    if (detailObj != null && detailObj.has("validation")) {
                        val valDto = com.google.gson.Gson().fromJson(detailObj.get("validation"), LandValidationResponseDto::class.java)
                        if (valDto != null) return@withContext FieldCreateOutcome.ValidationRejected(valDto)
                    }
                    val detailStr = detailObj?.get("message")?.asString ?: json.get("detail")?.asString
                    if (!detailStr.isNullOrBlank()) return@withContext FieldCreateOutcome.Error(detailStr)
                } catch (_: Exception) {}
            }
            return@withContext FieldCreateOutcome.Error("Field validation failed (HTTP ${response.code()}).")
        } catch (e: Exception) {
            return@withContext FieldCreateOutcome.Error(e.message ?: "Unable to connect to GeoPulse backend.")
        }
    }

    suspend fun createDrawnField(name: String, cropType: String, boundaryWkt: String): FieldDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.createDrawnField(name, cropType, boundaryWkt)
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getMandiRates(commodity: String? = null): List<MandiPriceDto> = withContext(Dispatchers.IO) {
        try {
            val response = api.getMandiRates(commodity)
            if (response.isSuccessful && response.body() != null) return@withContext response.body()!!
        } catch (_: Exception) {}

        return@withContext emptyList()
    }

    suspend fun getCurrentWeather(fieldId: Int? = null, lat: Double? = null, lon: Double? = null): WeatherDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.getCurrentWeather(fieldId, lat, lon)
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getSprayWindow(fieldId: Int? = null, lat: Double? = null, lon: Double? = null): SprayWindowDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.getSprayWindow(fieldId, lat, lon)
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getWeatherHistory(fieldId: Int, daysBack: Int = 7): WeatherHistoryDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.getWeatherHistory(fieldId, daysBack)
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getBudgetSummary(): BudgetSummaryDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.getBudgetSummary()
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getFieldIntelligence(fieldId: Int): FieldIntelligenceDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.getFieldIntelligence(fieldId)
            if (response.isSuccessful && response.body() != null) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getCropAdvisory(crop: String, growthStage: String? = null): CropAdvisoryDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.getCropAdvisory(crop, growthStage)
            if (response.isSuccessful && response.body() != null) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun requestPasswordReset(email: String): ForgotPasswordResponseDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.forgotPassword(ForgotPasswordRequestDto(email.trim()))
            if (response.isSuccessful && response.body() != null) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun calculateFertilizer(
        cropType: String,
        areaAcres: Double,
        vigorStatus: String = "Moderate",
        soilTexture: String = "loam"
    ): FertilizerCalcDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.calculateFertilizer(
                FertilizerCalcRequestDto(
                    cropType = cropType,
                    areaAcres = areaAcres,
                    vigorStatus = vigorStatus,
                    soilTexture = soilTexture
                )
            )
            if (response.isSuccessful && response.body() != null) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun submitObservation(
        fieldId: Int,
        observationType: String,
        observedValue: Double? = null,
        observedText: String? = null,
        unit: String? = null
    ): FarmerObservationDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.submitObservation(
                fieldId,
                FarmerObservationRequestDto(
                    fieldId = fieldId,
                    observationType = observationType,
                    observedValue = observedValue,
                    observedText = observedText,
                    unit = unit
                )
            )
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getObservations(fieldId: Int): List<FarmerObservationDto> = withContext(Dispatchers.IO) {
        try {
            val response = api.getObservations(fieldId)
            if (response.isSuccessful && response.body() != null) return@withContext response.body()!!
        } catch (_: Exception) {}
        return@withContext emptyList()
    }

    suspend fun askAgronomist(
        fieldId: Int? = null,
        question: String? = null,
        cropType: String? = null,
        language: String = "en"
    ): UnifiedFieldAdvisoryDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.askAgronomist(
                AgronomistAskRequestDto(
                    fieldId = fieldId,
                    question = question,
                    cropType = cropType,
                    language = language
                )
            )
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getMarketGuidance(commodity: String? = "Paddy", fieldId: Int? = null): MarketGuidanceDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.getMarketGuidance(commodity, fieldId)
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getYieldEstimate(fieldId: Int): YieldEstimateDto? = withContext(Dispatchers.IO) {
        try {
            val response = api.getYieldEstimate(fieldId)
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getCropRecommendation(fieldId: Int): Map<String, Any>? = withContext(Dispatchers.IO) {
        try {
            val response = api.getCropRecommendation(fieldId)
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }

    suspend fun getWeatherRisks(fieldId: Int): Map<String, Any>? = withContext(Dispatchers.IO) {
        try {
            val response = api.getWeatherRisks(fieldId)
            if (response.isSuccessful) return@withContext response.body()
        } catch (_: Exception) {}
        return@withContext null
    }
}
