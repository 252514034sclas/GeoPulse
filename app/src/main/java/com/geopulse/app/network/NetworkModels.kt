package com.geopulse.app.network

import com.google.gson.annotations.SerializedName

// -------------------------------------------------------------
// Authentication & User Profile
// -------------------------------------------------------------
data class LoginRequestDto(
    val email: String,
    val password: String
)

data class RegisterRequestDto(
    val email: String,
    val password: String,
    @SerializedName("full_name") val fullName: String,
    val phone: String? = null,
    @SerializedName("farm_name") val farmName: String? = null,
    @SerializedName("total_area_ha") val totalAreaHa: Double? = 10.0,
    @SerializedName("preferred_language") val preferredLanguage: String? = "en",
    @SerializedName("theme_preference") val themePreference: String? = "SYSTEM"
)

data class UserDto(
    val id: Int,
    val email: String,
    @SerializedName("full_name") val fullName: String,
    val phone: String?,
    @SerializedName("farm_name") val farmName: String?,
    @SerializedName("total_area_ha") val totalAreaHa: Double?,
    @SerializedName("preferred_language") val preferredLanguage: String?,
    @SerializedName("theme_preference") val themePreference: String?
)

data class AuthResponseDto(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String,
    val user: UserDto?
)

data class ForgotPasswordRequestDto(
    val email: String
)

data class ForgotPasswordResponseDto(
    val status: String,
    @SerializedName("email_sent") val emailSent: Boolean,
    val message: String
)

// -------------------------------------------------------------
// Health
// -------------------------------------------------------------
data class HealthDto(
    val status: String,
    val version: String,
    val timestamp: String
)

// -------------------------------------------------------------
// Fields & Land Marking
// -------------------------------------------------------------
data class FieldDto(
    val id: Int,
    @SerializedName("user_id") val userId: Int?,
    val name: String,
    @SerializedName("crop_type") val cropType: String,
    @SerializedName("area_acres") val areaAcres: Double,
    @SerializedName("sowing_date") val sowingDate: String?,
    val status: String,
    val latitude: Double,
    val longitude: Double,
    val boundary: String?,
    @SerializedName("land_validation_status") val landValidationStatus: String? = "UNCERTAIN",
    @SerializedName("land_validation_confidence") val landValidationConfidence: String? = null,
    @SerializedName("land_validation_summary") val landValidationSummary: String? = null
)

data class LandValidationRequestDto(
    @SerializedName("boundary_wkt") val boundaryWkt: String? = null,
    val latitude: Double? = null,
    val longitude: Double? = null,
    @SerializedName("area_acres") val areaAcres: Double? = null,
    @SerializedName("field_id") val fieldId: Int? = null
)

data class LandValidationResponseDto(
    val status: String,
    @SerializedName("is_agricultural_valid") val isAgriculturalValid: Boolean,
    @SerializedName("can_register") val canRegister: Boolean,
    @SerializedName("confidence_level") val confidenceLevel: String = "LOW",
    @SerializedName("suitability_score") val suitabilityScore: Double? = null,
    @SerializedName("building_count") val buildingCount: Int = 0,
    @SerializedName("minor_farm_structures_count") val minorFarmStructuresCount: Int = 0,
    @SerializedName("building_coverage_pct") val buildingCoveragePct: Double = 0.0,
    @SerializedName("built_up_pct") val builtUpPct: Double = 0.0,
    @SerializedName("cropland_pct") val croplandPct: Double = 0.0,
    @SerializedName("vegetation_pct") val vegetationPct: Double = 0.0,
    @SerializedName("mean_ndvi") val meanNdvi: Double? = null,
    val title: String,
    @SerializedName("farmer_message") val farmerMessage: String,
    @SerializedName("farmer_message_ta") val farmerMessageTa: String = "",
    @SerializedName("recommended_action") val recommendedAction: String = "",
    @SerializedName("recommended_action_ta") val recommendedActionTa: String = "",
    val reasons: List<String> = emptyList(),
    @SerializedName("data_sources_used") val dataSourcesUsed: List<String> = emptyList(),
    @SerializedName("missing_or_unavailable_sources") val missingOrUnavailableSources: List<String> = emptyList(),
    @SerializedName("image_acquisition_date") val imageAcquisitionDate: String? = null,
    @SerializedName("building_footprint_source") val buildingFootprintSource: String? = null,
    @SerializedName("retry_recommended") val retryRecommended: Boolean = false
)

sealed class FieldCreateOutcome {
    data class Success(val field: FieldDto) : FieldCreateOutcome()
    data class ValidationRejected(val validation: LandValidationResponseDto) : FieldCreateOutcome()
    data class Error(val message: String) : FieldCreateOutcome()
}

// -------------------------------------------------------------
// Weather & Spray Window
// -------------------------------------------------------------
data class WeatherDto(
    val id: Int,
    val location: String,
    @SerializedName("temperature_c") val temperatureC: Double,
    @SerializedName("humidity_percent") val humidityPercent: Double,
    @SerializedName("precipitation_mm") val precipitationMm: Double,
    @SerializedName("wind_speed_kmh") val windSpeedKmh: Double,
    @SerializedName("spray_safe") val spraySafe: Boolean,
    @SerializedName("spray_advice") val sprayAdvice: String,
    @SerializedName("status_message") val statusMessage: String,
    @SerializedName("apparent_temperature_c") val apparentTemperatureC: Double? = null,
    @SerializedName("temp_min_c") val tempMinC: Double? = null,
    @SerializedName("temp_max_c") val tempMaxC: Double? = null,
    @SerializedName("wind_direction_deg") val windDirectionDeg: Double? = null,
    @SerializedName("wind_gusts_kmh") val windGustsKmh: Double? = null,
    @SerializedName("cloud_cover_pct") val cloudCoverPct: Double? = null,
    @SerializedName("uv_index") val uvIndex: Double? = null,
    @SerializedName("weather_code") val weatherCode: Int? = null,
    @SerializedName("condition_text") val conditionText: String? = null,
    @SerializedName("condition_text_ta") val conditionTextTa: String? = null,
    @SerializedName("field_id") val fieldId: Int? = null,
    @SerializedName("field_name") val fieldName: String? = null,
    @SerializedName("is_live") val isLive: Boolean? = null,
    @SerializedName("is_cached") val isCached: Boolean? = null,
    @SerializedName("is_model_forecast") val isModelForecast: Boolean? = null,
    @SerializedName("data_freshness_label") val dataFreshnessLabel: String? = null,
    @SerializedName("spray_advice_ta") val sprayAdviceTa: String? = null,
    @SerializedName("hourly_forecast") val hourlyForecast: List<HourlyForecastDto> = emptyList(),
    @SerializedName("daily_forecast") val dailyForecast: List<DailyForecastDto> = emptyList(),
    @SerializedName("information_type") val informationType: String? = null,
    val confidence: String? = null,
    @SerializedName("fallback_level") val fallbackLevel: Int? = null,
    @SerializedName("farmer_message") val farmerMessage: String? = null,
    val assumptions: List<String>? = null
)

data class HourlyForecastDto(
    val time: String,
    @SerializedName("temperature_c") val temperatureC: Double? = null,
    @SerializedName("precipitation_mm") val precipitationMm: Double? = null,
    @SerializedName("precipitation_prob_pct") val precipitationProbabilityPct: Double? = null,
    @SerializedName("wind_speed_kmh") val windSpeedKmh: Double? = null,
    @SerializedName("condition_text") val conditionText: String? = null,
    @SerializedName("condition_text_ta") val conditionTextTa: String? = null
)

data class DailyForecastDto(
    val date: String,
    @SerializedName("temp_max_c") val tempMaxC: Double? = null,
    @SerializedName("temp_min_c") val tempMinC: Double? = null,
    @SerializedName("precipitation_sum_mm") val precipitationSumMm: Double? = null,
    @SerializedName("precipitation_probability_pct") val precipitationProbabilityPct: Double? = null,
    @SerializedName("condition_text") val conditionText: String? = null,
    @SerializedName("condition_text_ta") val conditionTextTa: String? = null
)

data class WeatherHistoryDto(
    val status: String? = null,
    @SerializedName("field_id") val fieldId: Int? = null,
    @SerializedName("data_provenance") val dataProvenance: String? = null,
    val daily: List<DailyForecastDto> = emptyList()
)

data class SprayWindowDto(
    @SerializedName("is_safe_now") val isSafeNow: Boolean,
    @SerializedName("current_wind_kmh") val currentWindKmh: Double,
    @SerializedName("current_wind_gusts_kmh") val currentWindGustsKmh: Double? = null,
    @SerializedName("current_humidity_pct") val currentHumidityPct: Double,
    @SerializedName("temperature_c") val temperatureC: Double? = null,
    @SerializedName("field_id") val fieldId: Int? = null,
    @SerializedName("field_name") val fieldName: String? = null,
    val verdict: String,
    @SerializedName("verdict_ta") val verdictTa: String? = null,
    @SerializedName("recommended_hours") val recommendedHours: List<String>,
    @SerializedName("recommended_hours_ta") val recommendedHoursTa: List<String>? = null,
    val cautions: List<String>,
    @SerializedName("cautions_ta") val cautionsTa: List<String>? = null
)

// -------------------------------------------------------------
// FAO-56 Irrigation Intelligence (mm & Litres)
// -------------------------------------------------------------
data class IrrigationDto(
    @SerializedName("field_area_ha") val fieldAreaHa: Double,
    @SerializedName("field_area_acres") val fieldAreaAcres: Double,
    val crop: String,
    @SerializedName("growth_stage") val growthStage: String,
    @SerializedName("daily_crop_water_demand_mm") val dailyCropWaterDemandMm: Double,
    @SerializedName("current_moisture_pct") val currentMoisturePct: Double,
    @SerializedName("irrigation_recommendation") val irrigationRecommendation: String,
    @SerializedName("irrigation_recommendation_ta") val irrigationRecommendationTa: String? = null,
    @SerializedName("action_explanation") val actionExplanation: String,
    @SerializedName("action_explanation_ta") val actionExplanationTa: String? = null,
    @SerializedName("recommended_timing") val recommendedTiming: String,
    @SerializedName("recommended_timing_ta") val recommendedTimingTa: String? = null,
    @SerializedName("recommended_depth_mm") val recommendedDepthMm: Double,
    @SerializedName("total_water_volume_litres") val totalWaterVolumeLitres: Long,
    @SerializedName("total_water_volume_m3") val totalWaterVolumeM3: Double,
    val confidence: String,
    @SerializedName("information_type") val informationType: String? = null,
    @SerializedName("fallback_level") val fallbackLevel: Int? = null,
    @SerializedName("sources_used") val sourcesUsed: List<String>? = null,
    val assumptions: List<String>? = null,
    @SerializedName("minimum_info_needed") val minimumInfoNeeded: List<String>? = null
)

// -------------------------------------------------------------
// AI-Powered Sowing & Seed Variety Recommendation
// -------------------------------------------------------------
data class SowingDto(
    @SerializedName("crop_name") val cropName: String,
    @SerializedName("field_area_ha") val fieldAreaHa: Double,
    @SerializedName("field_area_acres") val fieldAreaAcres: Double,
    @SerializedName("recommended_variety") val recommendedVariety: String,
    val season: String,
    val duration: String,
    @SerializedName("soil_suitability") val soilSuitability: String,
    @SerializedName("recommended_sowing_window") val recommendedSowingWindow: String,
    @SerializedName("soil_preparation_steps") val soilPreparationSteps: String,
    @SerializedName("seed_rate_per_ha_kg") val seedRatePerHaKg: Double,
    @SerializedName("seed_rate_per_acre_kg") val seedRatePerAcreKg: Double,
    @SerializedName("total_seed_required_kg") val totalSeedRequiredKg: Double,
    @SerializedName("approx_bags_needed") val approxBagsNeeded: String,
    @SerializedName("planting_geometry") val plantingGeometry: String,
    @SerializedName("sowing_depth") val sowingDepth: String,
    @SerializedName("expected_yield_range") val expectedYieldRange: String,
    @SerializedName("total_water_requirement") val totalWaterRequirement: String,
    @SerializedName("authoritative_source") val authoritativeSource: String
)

// -------------------------------------------------------------
// Satellite Health (NDVI) & Soil Moisture
// -------------------------------------------------------------
data class SatelliteRecordDto(
    val id: Int,
    @SerializedName("field_id") val fieldId: Int,
    @SerializedName("recorded_date") val recordedDate: String,
    @SerializedName("ndvi_value") val ndviValue: Double? = null,
    @SerializedName("ndwi_value") val ndwiValue: Double? = null,
    @SerializedName("chlorophyll_spad") val chlorophyllSpad: Double? = null,
    @SerializedName("canopy_cover_pct") val canopyCoverPct: Double? = null,
    @SerializedName("health_status") val healthStatus: String,
    @SerializedName("layman_advice") val laymanAdvice: String,
    @SerializedName("disclaimer") val disclaimer: String? = null,
    @SerializedName("provenance") val provenance: String? = null,
    @SerializedName("data_type") val dataType: String? = null,
    @SerializedName("cloud_mask_applied") val cloudMaskApplied: Boolean? = null,
    @SerializedName("cloud_cover_pct") val cloudCoverPct: Double? = null,
    @SerializedName("is_cached") val isCached: Boolean = false,
    @SerializedName("acquisition_time") val acquisitionTime: String? = null
)

data class SoilMoistureDto(
    val id: Int,
    @SerializedName("field_id") val fieldId: Int,
    @SerializedName("moisture_percentage") val moisturePercentage: Double,
    @SerializedName("depth_cm") val depthCm: Double,
    val status: String,
    @SerializedName("watering_advice") val wateringAdvice: String,
    @SerializedName("data_source") val dataSource: String? = null,
    @SerializedName("recorded_at") val recordedAt: String? = null,
    @SerializedName("information_type") val informationType: String? = null,
    val confidence: String? = null,
    @SerializedName("confidence_score") val confidenceScore: Double? = null,
    @SerializedName("fallback_level") val fallbackLevel: Int? = null,
    @SerializedName("farmer_message") val farmerMessage: String? = null,
    val assumptions: List<String>? = null,
    @SerializedName("minimum_info_needed") val minimumInfoNeeded: List<String>? = null,
    val limitations: String? = null
)

// -------------------------------------------------------------
// Advisory Tasks
// -------------------------------------------------------------
data class AdvisoryTaskDto(
    val id: Int,
    @SerializedName("task_type") val taskType: String,
    val title: String,
    val description: String,
    @SerializedName("time_badge") val timeBadge: String,
    val priority: String,
    @SerializedName("is_completed") val isCompleted: Boolean
)

// -------------------------------------------------------------
// Mandi Market Rates
// -------------------------------------------------------------
data class MandiPriceDto(
    val id: Int,
    val commodity: String,
    @SerializedName("mandi_name") val mandiName: String,
    val state: String,
    @SerializedName("min_price") val minPrice: Double,
    @SerializedName("max_price") val maxPrice: Double,
    @SerializedName("modal_price") val modalPrice: Double,
    @SerializedName("price_unit") val priceUnit: String,
    @SerializedName("trend_pct") val trendPct: Double,
    @SerializedName("recorded_date") val recordedDate: String
)

// -------------------------------------------------------------
// Fertilizer Calculation Response
// -------------------------------------------------------------
data class FertilizerCalcRequestDto(
    @SerializedName("crop_type") val cropType: String,
    @SerializedName("area_acres") val areaAcres: Double,
    @SerializedName("vigor_status") val vigorStatus: String = "Moderate",
    @SerializedName("soil_dryness") val soilDryness: String = "Normal",
    @SerializedName("soil_texture") val soilTexture: String = "loam"
)

data class FertilizerScheduleStepDto(
    val stage: String,
    val timing: String,
    val recommendation: String
)

data class FertilizerCalcDto(
    @SerializedName("crop_type") val cropType: String,
    @SerializedName("area_acres") val areaAcres: Double,
    @SerializedName("urea_total_kg") val ureaTotalKg: Double,
    @SerializedName("dap_total_kg") val dapTotalKg: Double,
    @SerializedName("mop_total_kg") val mopTotalKg: Double,
    @SerializedName("urea_per_acre_kg") val ureaPerAcreKg: Double,
    @SerializedName("dap_per_acre_kg") val dapPerAcreKg: Double,
    @SerializedName("mop_per_acre_kg") val mopPerAcreKg: Double,
    @SerializedName("soil_texture") val soilTexture: String? = "Loam",
    val schedule: List<FertilizerScheduleStepDto> = emptyList(),
    @SerializedName("safety_tips") val safetyTips: List<String>,
    @SerializedName("information_type") val informationType: String? = null,
    val confidence: String? = null,
    @SerializedName("fallback_level") val fallbackLevel: Int? = null,
    @SerializedName("farmer_message") val farmerMessage: String? = null,
    @SerializedName("minimum_info_needed") val minimumInfoNeeded: List<String>? = null,
    @SerializedName("soil_assumptions") val soilAssumptions: Map<String, Any>? = null
)

// -------------------------------------------------------------
// Dashboard Summary
// -------------------------------------------------------------
data class DashboardSummaryDto(
    @SerializedName("farmer_name") val farmerName: String,
    @SerializedName("farm_name") val farmName: String,
    @SerializedName("total_fields") val totalFields: Int,
    @SerializedName("active_alerts_count") val activeAlertsCount: Int,
    @SerializedName("average_soil_moisture") val averageSoilMoisture: Double,
    @SerializedName("average_crop_vigor") val averageCropVigor: Double,
    @SerializedName("spraying_safe_today") val sprayingSafeToday: Boolean,
    val fields: List<FieldDto>,
    @SerializedName("todays_tasks") val todaysTasks: List<AdvisoryTaskDto>,
    val weather: WeatherDto?,
    @SerializedName("mandi_highlights") val mandiHighlights: List<MandiPriceDto>
)

// -------------------------------------------------------------
// GeoJSON Field Boundaries & Properties
// -------------------------------------------------------------
data class GeoJsonFeatureCollectionDto(
    val type: String,
    val features: List<GeoJsonFeatureDto>
)

data class GeoJsonFeatureDto(
    val type: String,
    val id: Int,
    val geometry: com.google.gson.JsonElement? = null,
    val properties: GeoJsonFieldPropertiesDto
)

data class GeoJsonFieldPropertiesDto(
    val id: Int,
    val name: String,
    @SerializedName("crop_type") val cropType: String,
    @SerializedName("area_acres") val areaAcres: Double,
    @SerializedName("area_hectares") val areaHectares: Double,
    val status: String,
    @SerializedName("sowing_date") val sowingDate: String?,
    val latitude: Double,
    val longitude: Double,
    @SerializedName("boundary_wkt") val boundaryWkt: String?,
    @SerializedName("latest_satellite_date") val latestSatelliteDate: String?,
    @SerializedName("ndvi_value") val ndviValue: Double?,
    @SerializedName("health_status") val healthStatus: String?,
    @SerializedName("moisture_pct") val moisturePct: Double?,
    @SerializedName("moisture_status") val moistureStatus: String?,
    val disclaimer: String?
)

// -------------------------------------------------------------
// Farm Budget & Expense Models
// -------------------------------------------------------------
data class FarmExpenseDto(
    val id: Int,
    @SerializedName("user_id") val userId: Int,
    val category: String,
    val amount: Double,
    val description: String?,
    val date: String
)

data class BudgetSummaryDto(
    @SerializedName("total_expenses") val totalExpenses: Double,
    @SerializedName("expected_revenue") val expectedRevenue: Double,
    @SerializedName("net_profit") val netProfit: Double,
    @SerializedName("profit_margin_pct") val profitMarginPct: Double,
    @SerializedName("expenses_by_category") val expensesByCategory: Map<String, Double> = emptyMap(),
    @SerializedName("recent_expenses") val recentExpenses: List<FarmExpenseDto> = emptyList()
)

// -------------------------------------------------------------
// FCM Push Device & Intelligent Notification Subsystem Models
// -------------------------------------------------------------

data class DeviceRegisterRequestDto(
    @SerializedName("fcm_token") val fcmToken: String,
    @SerializedName("device_type") val deviceType: String = "android",
    @SerializedName("device_name") val deviceName: String? = "Android Device",
    @SerializedName("app_version") val appVersion: String? = "1.0.0"
)

data class DeviceRegisterResponseDto(
    val id: Int,
    @SerializedName("fcm_token") val fcmToken: String,
    @SerializedName("is_active") val isActive: Boolean,
    val message: String
)

data class DeviceUnregisterRequestDto(
    @SerializedName("fcm_token") val fcmToken: String
)

data class NotificationDto(
    val id: Int,
    @SerializedName("user_id") val userId: Int,
    @SerializedName("field_id") val fieldId: Int? = null,
    @SerializedName("field_name") val fieldName: String? = null,
    val category: String,
    val priority: String,
    @SerializedName("deduplication_key") val deduplicationKey: String,
    val title: String,
    val message: String,
    @SerializedName("title_en") val titleEn: String,
    @SerializedName("title_ta") val titleTa: String? = null,
    @SerializedName("message_en") val messageEn: String,
    @SerializedName("message_ta") val messageTa: String? = null,
    @SerializedName("action_needed") val actionNeeded: String? = null,
    @SerializedName("recommended_datetime") val recommendedDatetime: String? = null,
    @SerializedName("input_quantity") val inputQuantity: String? = null,
    val reason: String? = null,
    val source: String? = null,
    @SerializedName("source_data_timestamp") val sourceDataTimestamp: String? = null,
    val confidence: String? = null,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("expires_at") val expiresAt: String? = null,
    @SerializedName("is_read") val isRead: Boolean = false,
    @SerializedName("read_at") val readAt: String? = null
)

data class NotificationPreferenceDto(
    @SerializedName("quiet_hours_enabled") val quietHoursEnabled: Boolean = true,
    @SerializedName("quiet_hours_start") val quietHoursStart: String = "22:00",
    @SerializedName("quiet_hours_end") val quietHoursEnd: String = "06:00",
    val language: String = "en",
    @SerializedName("irrigation_enabled") val irrigationEnabled: Boolean = true,
    @SerializedName("weather_enabled") val weatherEnabled: Boolean = true,
    @SerializedName("spraying_enabled") val sprayingEnabled: Boolean = true,
    @SerializedName("agronomy_enabled") val agronomyEnabled: Boolean = true,
    @SerializedName("crop_health_enabled") val cropHealthEnabled: Boolean = true,
    @SerializedName("inspection_enabled") val inspectionEnabled: Boolean = true,
    @SerializedName("min_priority") val minPriority: String = "LOW"
)

// -------------------------------------------------------------
// Agricultural Intelligence & Multi-Source Fallback DTOs
// -------------------------------------------------------------
data class FieldIntelligenceDto(
    val status: String,
    @SerializedName("field_id") val fieldId: Int,
    @SerializedName("field_name") val fieldName: String,
    @SerializedName("crop_type") val cropType: String,
    @SerializedName("soil_type") val soilType: String,
    val latitude: Double,
    val longitude: Double,
    @SerializedName("evaluation_timestamp") val evaluationTimestamp: String,
    @SerializedName("satellite_fallback_status") val satelliteFallbackStatus: SatelliteFallbackStatusDto,
    val modules: IntelligenceModulesDto,
    @SerializedName("bilingual_dashboard") val bilingualDashboard: Map<String, Map<String, String>>?,
    val guarantees: Map<String, Boolean>?
)

data class SatelliteFallbackStatusDto(
    val status: String,
    val classification: String,
    val provider: String?,
    @SerializedName("last_observation_date") val lastObservationDate: String?,
    @SerializedName("data_age_days") val dataAgeDays: Double?,
    @SerializedName("active_fallback") val activeFallback: Boolean,
    @SerializedName("fallback_mechanism") val fallbackMechanism: String
)

data class IntelligenceModulesDto(
    @SerializedName("irrigation_demand") val irrigationDemand: ModulePredictionDto?,
    @SerializedName("water_stress_risk") val waterStressRisk: ModulePredictionDto?,
    @SerializedName("crop_growth_stage") val cropGrowthStage: ModulePredictionDto?,
    @SerializedName("spraying_suitability") val sprayingSuitability: ModulePredictionDto?,
    @SerializedName("vegetation_trend") val vegetationTrend: ModulePredictionDto?
)

data class ModulePredictionDto(
    val module: String,
    val classification: String,
    @SerializedName("confidence_level") val confidenceLevel: String,
    @SerializedName("confidence_score") val confidenceScore: Double,
    @SerializedName("data_source") val dataSource: String,
    @SerializedName("source_timestamp") val sourceTimestamp: String?,
    @SerializedName("validity_window_hours") val validityWindowHours: Int,
    @SerializedName("physical_limitations") val physicalLimitations: String,
    val metrics: Map<String, Any?>?,
    val bilingual: Map<String, Map<String, Any?>>?
)

data class CropFertilizerScheduleDto(
    @SerializedName("total_n") val totalN: Double,
    @SerializedName("total_p") val totalP: Double,
    @SerializedName("total_k") val totalK: Double,
    @SerializedName("split_schedule") val splitSchedule: String
)

data class CropIrrigationStageDto(
    val stage: String,
    val days: String,
    @SerializedName("water_need") val waterNeed: String
)

data class CropPestIpmDto(
    @SerializedName("pest_name") val pestName: String,
    @SerializedName("local_name") val localName: String?,
    @SerializedName("damage_symptoms") val damageSymptoms: String,
    @SerializedName("ipm_management") val ipmManagement: String
)

data class CropAdvisoryDto(
    val crop: String,
    @SerializedName("botanical_name") val botanicalName: String,
    @SerializedName("growth_stage_inquired") val growthStageInquired: String,
    @SerializedName("recommended_varieties") val recommendedVarieties: List<String> = emptyList(),
    @SerializedName("seed_rate_kg_ha") val seedRateKgHa: Double = 0.0,
    @SerializedName("sowing_windows") val sowingWindows: Map<String, String> = emptyMap(),
    @SerializedName("fertilizer_schedule") val fertilizerSchedule: CropFertilizerScheduleDto? = null,
    @SerializedName("critical_watering_stages") val criticalWateringStages: List<CropIrrigationStageDto> = emptyList(),
    @SerializedName("pest_and_disease_ipm") val pestAndDiseaseIpm: List<CropPestIpmDto> = emptyList(),
    @SerializedName("government_helpline") val governmentHelpline: String,
    @SerializedName("official_source") val officialSource: String
)

// -------------------------------------------------------------
// Unified AI-First Intelligence & Farmer Observation DTOs
// -------------------------------------------------------------
data class FarmerObservationRequestDto(
    @SerializedName("field_id") val fieldId: Int,
    @SerializedName("observation_type") val observationType: String,
    @SerializedName("observed_value") val observedValue: Double? = null,
    @SerializedName("observed_text") val observedText: String? = null,
    val unit: String? = null,
    val payload: Map<String, Any>? = null,
    @SerializedName("source_label") val sourceLabel: String? = null
)

data class FarmerObservationDto(
    val id: Int,
    @SerializedName("user_id") val userId: Int,
    @SerializedName("field_id") val fieldId: Int,
    @SerializedName("observation_type") val observationType: String,
    @SerializedName("observed_value") val observedValue: Double? = null,
    @SerializedName("observed_text") val observedText: String? = null,
    val unit: String? = null,
    @SerializedName("source_label") val sourceLabel: String,
    @SerializedName("information_type") val informationType: String,
    @SerializedName("recorded_at") val recordedAt: String
)

data class AgronomistAskRequestDto(
    @SerializedName("field_id") val fieldId: Int? = null,
    val question: String? = null,
    @SerializedName("crop_type") val cropType: String? = null,
    val language: String = "en"
)

data class AiRecommendationDto(
    val domain: String,
    val action: String,
    val reason: String,
    val timing: String,
    @SerializedName("estimated_quantity") val estimatedQuantity: String? = null,
    @SerializedName("expected_benefit") val expectedBenefit: String,
    @SerializedName("risks_and_conditions") val risksAndConditions: String,
    @SerializedName("confidence_level") val confidenceLevel: String,
    @SerializedName("confidence_score") val confidenceScore: Double,
    @SerializedName("information_type") val informationType: String,
    @SerializedName("sources_used") val sourcesUsed: List<String> = emptyList(),
    val assumptions: List<String> = emptyList(),
    @SerializedName("minimum_info_needed") val minimumInfoNeeded: List<String> = emptyList(),
    @SerializedName("farmer_message") val farmerMessage: String,
    val provisional: Boolean = false
)

data class AiAdvisoryDetailDto(
    val question: String,
    val answer: String,
    @SerializedName("answer_en") val answerEn: String? = null,
    @SerializedName("answer_ta") val answerTa: String? = null,
    @SerializedName("information_type") val informationType: String,
    @SerializedName("primary_recommendation") val primaryRecommendation: AiRecommendationDto? = null,
    @SerializedName("confidence_level") val confidenceLevel: String,
    @SerializedName("confidence_score") val confidenceScore: Double,
    @SerializedName("sources_used") val sourcesUsed: List<String> = emptyList(),
    @SerializedName("minimum_info_needed") val minimumInfoNeeded: List<String> = emptyList()
)

data class DiseaseRiskDetailDto(
    @SerializedName("risk_level") val riskLevel: String = "LOW",
    @SerializedName("risk_score") val riskScore: Double = 0.0,
    @SerializedName("primary_threat") val primaryThreat: String = "",
    @SerializedName("diagnosis_confirmed") val diagnosisConfirmed: Boolean = false,
    @SerializedName("possible_symptoms") val possibleSymptoms: List<String> = emptyList(),
    @SerializedName("growth_stage") val growthStage: String = "",
    @SerializedName("information_type") val informationType: String = "RULE_BASED_SCREENING",
    @SerializedName("confidence_level") val confidenceLevel: String = "MODERATE",
    val source: String = "",
    @SerializedName("prediction_horizon") val predictionHorizon: String? = null,
    val limitations: String? = null,
    @SerializedName("farmer_message") val farmerMessage: String = ""
)

data class UnifiedFieldAdvisoryDto(
    val status: String,
    @SerializedName("field_id") val fieldId: Int? = null,
    @SerializedName("field_name") val fieldName: String? = null,
    @SerializedName("crop_type") val cropType: String? = null,
    @SerializedName("recent_observations_count") val recentObservationsCount: Int = 0,
    @SerializedName("official_knowledge_source") val officialKnowledgeSource: String? = null,
    @SerializedName("government_helpline") val governmentHelpline: String? = null,
    @SerializedName("ai_advisory") val aiAdvisory: AiAdvisoryDetailDto? = null,
    @SerializedName("disease_risk_detail") val diseaseRiskDetail: DiseaseRiskDetailDto? = null,
    @SerializedName("ml_intelligence") val mlIntelligence: Map<String, Any>? = null
)

data class YieldEstimateDto(
    @SerializedName("display_value") val displayValue: String = "",
    @SerializedName("information_type") val informationType: String = "MODEL_ESTIMATED",
    @SerializedName("confidence_level") val confidenceLevel: String = "MODERATE",
    @SerializedName("confidence_score") val confidenceScore: Double = 0.0,
    val source: String = "",
    @SerializedName("farmer_message") val farmerMessage: String = "",
    @SerializedName("per_ha_low") val perHaLow: Double? = null,
    @SerializedName("per_ha_expected") val perHaExpected: Double? = null,
    @SerializedName("per_ha_high") val perHaHigh: Double? = null,
    @SerializedName("ml_prediction") val mlPrediction: Map<String, Any>? = null
)

data class MarketGuidanceDto(
    val commodity: String,
    @SerializedName("modal_price_per_quintal") val modalPricePerQuintal: Double,
    @SerializedName("min_price") val minPrice: Double,
    @SerializedName("max_price") val maxPrice: Double,
    @SerializedName("trend_summary") val trendSummary: String,
    @SerializedName("information_type") val informationType: String,
    @SerializedName("confidence_level") val confidenceLevel: String,
    @SerializedName("confidence_score") val confidenceScore: Double,
    @SerializedName("fallback_level") val fallbackLevel: Int,
    val source: String,
    val timestamp: String? = null,
    @SerializedName("farmer_message") val farmerMessage: String,
    @SerializedName("minimum_info_needed") val minimumInfoNeeded: List<String> = emptyList(),
    val records: List<MandiPriceDto> = emptyList(),
    @SerializedName("is_stale_archive") val isStaleArchive: Boolean = false,
    @SerializedName("stale_warning") val staleWarning: String? = null,
    @SerializedName("ml_prediction") val mlPrediction: Map<String, Any>? = null
)



