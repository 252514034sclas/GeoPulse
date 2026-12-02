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
    val boundary: String?
)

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
    @SerializedName("daily_forecast") val dailyForecast: List<DailyForecastDto> = emptyList()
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
    val confidence: String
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
    @SerializedName("recorded_at") val recordedAt: String? = null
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
data class FertilizerCalcDto(
    @SerializedName("crop_type") val cropType: String,
    @SerializedName("area_acres") val areaAcres: Double,
    @SerializedName("urea_total_kg") val ureaTotalKg: Double,
    @SerializedName("dap_total_kg") val dapTotalKg: Double,
    @SerializedName("mop_total_kg") val mopTotalKg: Double,
    @SerializedName("urea_per_acre_kg") val ureaPerAcreKg: Double,
    @SerializedName("dap_per_acre_kg") val dapPerAcreKg: Double,
    @SerializedName("mop_per_acre_kg") val mopPerAcreKg: Double,
    @SerializedName("safety_tips") val safetyTips: List<String>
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



