from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

# -------------------------------------------------------------
# Base Health & Status
# -------------------------------------------------------------
class HealthResponse(BaseModel):
    status: str
    version: str
    timestamp: str

# -------------------------------------------------------------
# Auth & User Schemas
# -------------------------------------------------------------
class UserCreate(BaseModel):
    email: str
    full_name: str
    password: str
    phone: Optional[str] = None
    farm_name: Optional[str] = "My Farm"
    total_area_ha: Optional[float] = 0.0
    preferred_language: Optional[str] = "en"
    theme_preference: Optional[str] = "SYSTEM"

class UserLogin(BaseModel):
    email: str
    password: str

class ForgotPasswordRequest(BaseModel):
    email: str

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    farm_name: Optional[str] = None
    total_area_ha: Optional[float] = None
    preferred_language: Optional[str] = None
    theme_preference: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    phone: Optional[str] = None
    farm_name: str
    total_area_ha: float
    preferred_language: str
    theme_preference: str
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

class TokenData(BaseModel):
    email: Optional[str] = None

# -------------------------------------------------------------
# Field & Geospatial Schemas
# -------------------------------------------------------------
class FieldCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120, description="Farmer-assigned field parcel name", examples=["Thanjavur East Plot"])
    crop_type: str = Field("Corn (Dent)", min_length=1, max_length=120, description="Cultivated crop name", examples=["Paddy (Rice)"])
    soil_type: Optional[str] = Field("Loam", description="Primary soil texture", examples=["Clay Loam"])
    area_acres: float = Field(120.4, gt=0.0, le=50000.0, description="Measured parcel area in acres", examples=[2.5])
    sowing_date: Optional[str] = Field("2026-04-15", description="Sowing/transplanting date YYYY-MM-DD", examples=["2026-10-15"])
    latitude: float = Field(37.7749, ge=-90.0, le=90.0, description="Parcel centroid latitude in WGS84", examples=[10.787])
    longitude: float = Field(-122.4194, ge=-180.0, le=180.0, description="Parcel centroid longitude in WGS84", examples=[79.1378])
    boundary: Optional[str] = Field(None, description="WGS84 WKT Polygon boundary", examples=["POLYGON((79.137 10.786, 79.139 10.786, 79.139 10.788, 79.137 10.788, 79.137 10.786))"])

class FieldUpdate(BaseModel):
    name: Optional[str] = None
    crop_type: Optional[str] = None
    soil_type: Optional[str] = None
    area_acres: Optional[float] = None
    sowing_date: Optional[str] = None
    status: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    boundary: Optional[str] = None
    boundary_wkt: Optional[str] = None

class FieldSchema(BaseModel):
    id: int
    user_id: Optional[int] = None
    name: str
    crop_type: str
    soil_type: Optional[str] = "Loam"
    area_acres: float
    sowing_date: Optional[str] = None
    status: str
    latitude: float
    longitude: float
    boundary: Optional[str] = None
    updated_at: Optional[datetime] = None
    land_validation_status: Optional[str] = "UNCERTAIN"
    land_validation_confidence: Optional[str] = "LOW"
    land_validation_score: Optional[float] = None
    land_validated_at: Optional[datetime] = None
    land_validation_summary: Optional[str] = None

    class Config:
        from_attributes = True


class LandValidationRequest(BaseModel):
    boundary_wkt: Optional[str] = Field(None, description="Closed WKT polygon for land suitability verification", examples=["POLYGON((79.1635 10.8145, 79.1665 10.8145, 79.1665 10.8165, 79.1635 10.8165, 79.1635 10.8145))"])
    latitude: Optional[float] = Field(None, description="Optional fallback center latitude", examples=[10.8155])
    longitude: Optional[float] = Field(None, description="Optional fallback center longitude", examples=[79.165])
    area_acres: Optional[float] = Field(None, description="Declared plot size in acres", examples=[1.8])
    field_id: Optional[int] = Field(None, description="Optional owned field ID to re-validate", examples=[1])


class LandValidationResponse(BaseModel):
    status: str  # AGRICULTURAL, BUILT_UP, MIXED, UNCERTAIN, UNAVAILABLE
    is_agricultural_valid: bool
    can_register: bool
    confidence_level: str  # HIGH, MODERATE, LOW
    suitability_score: Optional[float] = None
    area_m2: float
    area_acres: float
    centroid_lat: float
    centroid_lon: float
    building_count: int = 0
    minor_farm_structures_count: int = 0
    building_coverage_pct: float = 0.0
    built_up_pct: float = 0.0
    cropland_pct: float = 0.0
    vegetation_pct: float = 0.0
    water_pct: float = 0.0
    mean_ndvi: Optional[float] = None
    mean_ndbi: Optional[float] = None
    cloud_cover_pct: Optional[float] = None
    title: str
    farmer_message: str
    farmer_message_ta: str
    recommended_action: str
    recommended_action_ta: str
    reasons: List[str] = []
    data_sources_used: List[str] = []
    missing_or_unavailable_sources: List[str] = []
    image_acquisition_date: Optional[str] = None
    land_cover_source: Optional[str] = None
    building_footprint_source: Optional[str] = None
    building_footprint_date: Optional[str] = None
    limitations: List[str] = []
    validated_at: str
    retry_recommended: bool = False

# -------------------------------------------------------------
# Satellite Remote Sensing Schemas
# -------------------------------------------------------------
class SatelliteRecordSchema(BaseModel):
    id: int
    field_id: int
    recorded_date: str
    ndvi_value: Optional[float] = None
    ndwi_value: Optional[float] = None
    chlorophyll_spad: Optional[float] = None
    canopy_cover_pct: Optional[float] = None
    health_status: str
    layman_advice: str
    is_sample: bool
    disclaimer: str
    provenance: Optional[str] = None
    data_type: Optional[str] = None
    cloud_mask_applied: Optional[bool] = None
    cloud_cover_pct: Optional[float] = None
    is_cached: bool = False
    acquisition_time: Optional[str] = None
    contract: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True

# Compatibility alias for legacy endpoint
VegetationHealthSchema = SatelliteRecordSchema

class SatelliteHistoryResponse(BaseModel):
    field_id: int
    field_name: str
    crop_type: str
    latest_ndvi: Optional[float] = None
    growth_trend_pct: float
    history: List[SatelliteRecordSchema]

# -------------------------------------------------------------
# Weather & Spray Window Schemas
# -------------------------------------------------------------
class WeatherSchema(BaseModel):
    id: int
    location: str
    temperature_c: float
    apparent_temperature_c: Optional[float] = None
    humidity_percent: float
    precipitation_mm: float
    rain_next_24h_mm: Optional[float] = None
    rain_next_48h_mm: Optional[float] = None
    precipitation_probability_pct: Optional[float] = None
    wind_speed_kmh: float
    wind_direction_deg: Optional[float] = None
    wind_gusts_kmh: Optional[float] = None
    cloud_cover_pct: Optional[float] = None
    uv_index: Optional[float] = None
    temp_min_c: Optional[float] = None
    temp_max_c: Optional[float] = None
    weather_code: Optional[int] = None
    condition_text: Optional[str] = None
    condition_text_ta: Optional[str] = None
    spray_safe: bool
    spray_advice: str
    spray_advice_ta: Optional[str] = None
    status_message: str
    data_source: str
    data_freshness_label: Optional[str] = None
    is_live: bool = True
    is_cached: bool = False
    is_model_forecast: bool = True
    field_id: Optional[int] = None
    field_name: Optional[str] = None
    updated_at: datetime
    hourly_forecast: Optional[List[Dict[str, Any]]] = None
    daily_forecast: Optional[List[Dict[str, Any]]] = None
    information_type: Optional[str] = None
    confidence: Optional[str] = None
    fallback_level: Optional[int] = None
    farmer_message: Optional[str] = None
    assumptions: Optional[List[str]] = None
    contract: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True

class SprayWindowResponse(BaseModel):
    is_safe_now: bool
    current_wind_kmh: float
    current_humidity_pct: float
    current_rain_prob_pct: float
    verdict: str
    verdict_ta: Optional[str] = None
    recommended_hours: List[str]
    recommended_hours_ta: Optional[List[str]] = None
    cautions: List[str]
    cautions_ta: Optional[List[str]] = None
    current_wind_gusts_kmh: Optional[float] = None
    temperature_c: Optional[float] = None
    field_id: Optional[int] = None
    field_name: Optional[str] = None
    contract: Optional[Dict[str, Any]] = None

# -------------------------------------------------------------
# Soil Moisture Schemas
# -------------------------------------------------------------
class SoilMoistureSchema(BaseModel):
    id: int
    field_id: int
    moisture_percentage: float
    depth_cm: float
    status: Optional[str] = "Optimal"
    watering_advice: Optional[str] = "Optimal moisture level."
    recorded_at: str
    data_source: str
    information_type: Optional[str] = None
    confidence: Optional[str] = None
    confidence_score: Optional[float] = None
    fallback_level: Optional[int] = None
    farmer_message: Optional[str] = None
    assumptions: Optional[List[str]] = None
    minimum_info_needed: Optional[List[str]] = None
    limitations: Optional[str] = None
    soil_hydraulic_profile: Optional[Dict[str, Any]] = None
    contract: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True

# -------------------------------------------------------------
# Alerts & Advisory Tasks Schemas
# -------------------------------------------------------------
class AlertSchema(BaseModel):
    id: int
    field_id: Optional[int] = None
    severity: str
    message: str
    category: Optional[str] = "Weather"
    timestamp: datetime
    is_resolved: bool

    class Config:
        from_attributes = True

class AdvisoryTaskCreate(BaseModel):
    field_id: Optional[int] = None
    task_type: str = Field(..., min_length=1, max_length=100)
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1, max_length=2000)
    time_badge: Optional[str] = "Today"
    priority: Optional[str] = "High"

class AdvisoryTaskSchema(BaseModel):
    id: int
    user_id: Optional[int] = None
    field_id: Optional[int] = None
    task_type: str
    title: str
    description: str
    time_badge: str
    priority: str
    is_completed: bool
    created_at: datetime

    class Config:
        from_attributes = True

# -------------------------------------------------------------
# Mandi Wholesale Market Prices Schemas
# -------------------------------------------------------------
class MandiPriceSchema(BaseModel):
    id: int
    commodity: str
    mandi_name: str
    state: str
    min_price: float
    max_price: float
    modal_price: float
    price_unit: str
    trend_pct: float
    recorded_date: str

    class Config:
        from_attributes = True

# -------------------------------------------------------------
# Fertilizer Calculation Schemas
# -------------------------------------------------------------
class FertilizerCalculateRequest(BaseModel):
    crop_type: str = Field(..., description="Target crop name", examples=["Paddy (Rice)"])
    area_acres: float = Field(..., description="Plot area in acres (0 withholds bulk totals)", examples=[2.0])
    vigor_status: Optional[str] = Field("Moderate", description="Canopy vigor tier from Sentinel-2 NDVI", examples=["Moderate"])
    soil_dryness: Optional[str] = Field("Normal", description="Root-zone moisture status", examples=["Normal"])
    soil_texture: Optional[str] = Field("loam", description="Soil texture class", examples=["Clay Loam"])
    field_id: Optional[int] = Field(None, description="Owned field ID for land-validation and soil lookup", examples=[1])
    soil_test_n_kg_ha: Optional[float] = Field(None, description="Soil Health Card available Nitrogen (kg/ha)", examples=[210.0])
    soil_test_p_kg_ha: Optional[float] = Field(None, description="Soil Health Card available Phosphorus (kg/ha)", examples=[18.0])
    soil_test_k_kg_ha: Optional[float] = Field(None, description="Soil Health Card available Potassium (kg/ha)", examples=[160.0])
    growth_stage: Optional[str] = Field(None, description="Crop phenology stage", examples=["vegetative"])

class FertilizerCalculateResponse(BaseModel):
    crop_type: str
    area_acres: float
    urea_total_kg: float
    dap_total_kg: float
    mop_total_kg: float
    urea_per_acre_kg: float
    dap_per_acre_kg: float
    mop_per_acre_kg: float
    schedule: List[Dict[str, str]]
    safety_tips: List[str]
    soil_texture: Optional[str] = "Loam"
    elemental_nutrients_kg: Optional[Dict[str, float]] = None
    information_type: Optional[str] = None
    confidence: Optional[str] = None
    confidence_score: Optional[float] = None
    fallback_level: Optional[int] = None
    farmer_message: Optional[str] = None
    assumptions: Optional[List[str]] = None
    minimum_info_needed: Optional[List[str]] = None
    recommendation: Optional[Dict[str, Any]] = None
    soil_assumptions: Optional[Dict[str, Any]] = None
    contract: Optional[Dict[str, Any]] = None

# -------------------------------------------------------------
# Farm Budget & Expense Schemas
# -------------------------------------------------------------
class FarmExpenseCreate(BaseModel):
    field_id: Optional[int] = None
    category: str = Field(..., min_length=1, max_length=100)
    amount: float = Field(..., gt=0.0, le=100_000_000.0)
    notes: Optional[str] = Field(None, max_length=500)
    expense_date: Optional[str] = None

class FarmExpenseSchema(BaseModel):
    id: int
    user_id: Optional[int] = None
    field_id: Optional[int] = None
    category: str
    amount: float
    notes: Optional[str] = None
    expense_date: str

    class Config:
        from_attributes = True

class BudgetSummaryResponse(BaseModel):
    total_expenses: float
    expected_revenue: float
    net_profit: float
    profit_margin_pct: float
    expenses_by_category: Dict[str, float]
    recent_expenses: List[FarmExpenseSchema]

# -------------------------------------------------------------
# Dashboard Aggregated Summary Schema
# -------------------------------------------------------------
class DashboardSummaryResponse(BaseModel):
    farmer_name: str = ""
    farm_name: str = ""
    total_fields: int
    active_alerts_count: int
    average_soil_moisture: float
    average_crop_vigor: float
    spraying_safe_today: bool
    system_status: str
    data_disclaimer: str
    fields: List[FieldSchema]
    recent_alerts: List[AlertSchema]
    todays_tasks: List[AdvisoryTaskSchema]
    weather: Optional[WeatherSchema] = None
    mandi_highlights: List[MandiPriceSchema] = []

    class Config:
        from_attributes = True


# -------------------------------------------------------------
# Intelligent Farmer Notification Subsystem Schemas
# -------------------------------------------------------------

class DeviceRegisterRequest(BaseModel):
    fcm_token: str
    device_type: Optional[str] = "android"
    device_name: Optional[str] = "Android Device"
    app_version: Optional[str] = "1.0.0"


class DeviceRegisterResponse(BaseModel):
    id: int
    fcm_token: str
    is_active: bool
    message: str

    class Config:
        from_attributes = True


class DeviceUnregisterRequest(BaseModel):
    fcm_token: str


class NotificationPreferenceSchema(BaseModel):
    quiet_hours_enabled: bool = True
    quiet_hours_start: str = "22:00"
    quiet_hours_end: str = "06:00"
    language: str = "en"
    irrigation_enabled: bool = True
    weather_enabled: bool = True
    spraying_enabled: bool = True
    agronomy_enabled: bool = True
    crop_health_enabled: bool = True
    inspection_enabled: bool = True
    min_priority: str = "LOW"

    class Config:
        from_attributes = True


class NotificationPreferenceUpdate(BaseModel):
    quiet_hours_enabled: Optional[bool] = None
    quiet_hours_start: Optional[str] = None
    quiet_hours_end: Optional[str] = None
    language: Optional[str] = None
    irrigation_enabled: Optional[bool] = None
    weather_enabled: Optional[bool] = None
    spraying_enabled: Optional[bool] = None
    agronomy_enabled: Optional[bool] = None
    crop_health_enabled: Optional[bool] = None
    inspection_enabled: Optional[bool] = None
    min_priority: Optional[str] = None


class NotificationEventSchema(BaseModel):
    id: int
    user_id: int
    field_id: Optional[int] = None
    field_name: Optional[str] = None
    category: str
    priority: str
    deduplication_key: str
    title: str
    message: str
    title_en: str
    title_ta: Optional[str] = None
    message_en: str
    message_ta: Optional[str] = None
    action_needed: Optional[str] = None
    recommended_datetime: Optional[str] = None
    input_quantity: Optional[str] = None
    reason: Optional[str] = None
    source: Optional[str] = None
    source_data_timestamp: Optional[str] = None
    confidence: Optional[str] = None
    created_at: datetime
    expires_at: Optional[datetime] = None
    is_read: bool = False
    read_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class NotificationDeliverySchema(BaseModel):
    id: int
    event_id: int
    device_id: Optional[int] = None
    status: str
    fcm_message_id: Optional[str] = None
    error_message: Optional[str] = None
    sent_at: datetime

    class Config:
        from_attributes = True


class NotificationEvaluationResponse(BaseModel):
    evaluated_fields_count: int
    notifications_generated_count: int
    notifications_sent_count: int
    notifications: List[NotificationEventSchema] = []
    evaluation_summary: List[str] = []


# -------------------------------------------------------------
# Agricultural Intelligence & Satellite Fallback Schemas
# -------------------------------------------------------------
class StandardPredictionMetadata(BaseModel):
    module: str
    classification: str
    confidence_level: str
    confidence_score: float
    data_source: str
    source_timestamp: Optional[str] = None
    validity_window_hours: int
    physical_limitations: str
    last_observation_date: Optional[str] = None
    observation_age_days: Optional[float] = None


class ModulePredictionResponse(BaseModel):
    module: str
    classification: str
    confidence_level: str
    confidence_score: float
    data_source: str
    source_timestamp: Optional[str] = None
    validity_window_hours: int
    physical_limitations: str
    metrics: Dict[str, Any]
    bilingual: Dict[str, Any]


class FieldIntelligenceResponse(BaseModel):
    status: str
    field_id: int
    field_name: str
    crop_type: str
    soil_type: str
    latitude: float
    longitude: float
    evaluation_timestamp: str
    satellite_fallback_status: Dict[str, Any]
    modules: Dict[str, Any]
    bilingual_dashboard: Dict[str, Any]
    guarantees: Dict[str, Any]


# -------------------------------------------------------------
# Unified AI-First Intelligence & Farmer Observation Schemas
# -------------------------------------------------------------
class FarmerObservationCreate(BaseModel):
    field_id: int = Field(..., description="Owned field parcel ID", examples=[1])
    observation_type: str = Field(..., description="soil_moisture, soil_sensor, soil_test_npk, weather, crop_stage, pest_disease, yield_record, or market_price", examples=["soil_moisture"])
    observed_value: Optional[float] = Field(None, description="Numeric measurement observed by farmer", examples=[32.0])
    observed_text: Optional[str] = Field(None, description="Qualitative observation note", examples=["Topsoil moist after evening rain"])
    unit: Optional[str] = Field(None, description="Measurement unit (%, kg/ha, kg, etc.)", examples=["%"])
    payload: Optional[Dict[str, Any]] = Field(None, description="Structured sensor/Soil Health Card JSON payload", examples=[{"n_kg_ha": 210, "p_kg_ha": 18, "k_kg_ha": 160}])
    source_label: Optional[str] = Field(None, description="Source attribution label", examples=["Farmer field inspection"])
    recorded_at: Optional[str] = Field(None, description="Observation ISO-8601 timestamp", examples=["2026-12-05T07:30:00Z"])


class FarmerObservationSchema(BaseModel):
    id: int
    user_id: int
    field_id: int
    observation_type: str
    observed_value: Optional[float] = None
    observed_text: Optional[str] = None
    unit: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    source_label: str
    information_type: str
    recorded_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class AgronomistQueryRequest(BaseModel):
    field_id: Optional[int] = None
    question: Optional[str] = None
    crop_type: Optional[str] = None
    language: Optional[str] = "en"

