package com.geopulse.app.ui.premium
import com.geopulse.app.map.*

import android.content.Intent
import android.net.Uri
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.automirrored.filled.TrendingUp
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.geopulse.app.*
import com.geopulse.app.notifications.NotificationRepository
import kotlinx.coroutines.launch

// -------------------------------------------------------------------------
// Design System Tokens (Farmer-First Palette with High-Contrast Readability)
// -------------------------------------------------------------------------
data class PremiumColors(
    val bg: Color = Color(0xFF101510),          // Deep forest green #101510
    val bgGradEnd: Color = Color(0xFF141F14),
    val cardBg: Color = Color(0xFF182418),
    val cardBgElevated: Color = Color(0xFF203020),
    val cardBorder: Color = Color(0xFF283A28),
    val glassBorder: Color = Color(0x22FFFFFF),
    val emerald: Color = Color(0xFF2E7D32),     // Primary agricultural green #2E7D32
    val lime: Color = Color(0xFF4CAF50),
    val accentGreen: Color = Color(0xFF2E7D32),
    val textPrimary: Color = Color(0xFFFFFFFF),
    val textSecondary: Color = Color(0xFF9EAFA0),
    val textMuted: Color = Color(0xFF6E8070),
    val amber: Color = Color(0xFFFFB300),
    val blue: Color = Color(0xFF0288D1),
    val coral: Color = Color(0xFFD32F2F),
    // Compatibility aliases:
    val pine: Color = Color(0xFF101510),
    val forest: Color = Color(0xFF141F14),
    val evergreen: Color = Color(0xFF203020),
    val mist: Color = Color(0xFFC2D9C8),
    val muted: Color = Color(0xFF9EAFA0),
    val glass: Color = Color(0x99182418),
    val cardBg2: Color = Color(0xFF203020),
    val textColor: Color = Color(0xFFFFFFFF)
)

@Composable
fun rememberPremiumColors(isDarkTheme: Boolean = true): PremiumColors {
    return remember(isDarkTheme) {
        if (isDarkTheme) {
            PremiumColors()
        } else {
            PremiumColors(
                bg = Color(0xFFF8F9F5),          // Light background #F8F9F5
                bgGradEnd = Color(0xFFEFF3EB),
                cardBg = Color(0xFFFFFFFF),      // White surface cards #FFFFFF
                cardBgElevated = Color(0xFFF4F7F1),
                cardBorder = Color(0xFFE2E7DF),
                glassBorder = Color(0x1F000000),
                emerald = Color(0xFF2E7D32),     // Primary agricultural green #2E7D32
                lime = Color(0xFF2E7D32),
                accentGreen = Color(0xFF2E7D32),
                textPrimary = Color(0xFF101510), // Deep forest green text
                textSecondary = Color(0xFF606860),// Secondary text #606860
                textMuted = Color(0xFF889488),
                pine = Color(0xFFF8F9F5),
                forest = Color(0xFFEFF3EB),
                evergreen = Color(0xFFE2E7DF),
                mist = Color(0xFF101510),
                muted = Color(0xFF606860),
                glass = Color(0xEEFFFFFF),
                cardBg2 = Color(0xFFF4F7F1),
                textColor = Color(0xFF101510)
            )
        }
    }
}

// -------------------------------------------------------------------------
// Strict 5-Tier Decision-Oriented Farmer-First Home Screen
// 1. Header (GeoPulse, greeting, farm switcher, notification bell)
// 2. Farm Map (250dp, real satellite/normal basemap toggle, boundary, image date)
// 3. Farm Condition (4 simple cards: Crop Health, Soil Water, Weather, Farm Alerts)
// 4. Today's Advice (What is happening, What to do, When, Why + Action)
// 5. Quick Actions (6 primary cards + expandable "View All Tools" sheet)
// -------------------------------------------------------------------------
@Composable
fun PremiumHomeScreen(
    isDarkTheme: Boolean = true,
    onFieldMapClick: () -> Unit = {},
    onVegetationHealthClick: () -> Unit = {},
    onSoilMoistureClick: () -> Unit = {},
    onWeatherClick: () -> Unit = {},
    onActionClick: () -> Unit = {},
    onProfileClick: () -> Unit = {},
    onNotificationClick: () -> Unit = {},
    onCropHealthClick: () -> Unit = {},
    onFieldBoundaryClick: () -> Unit = {},
    onYieldClick: () -> Unit = {},
    onActivityClick: () -> Unit = {},
    onNavigate: (Class<*>) -> Unit = {}
) {
    val context = LocalContext.current
    val colors = rememberPremiumColors(isDarkTheme)
    val isTamil = com.geopulse.app.util.GeoLanguageManager.isTamil
    val repo = remember { com.geopulse.app.network.GeoPulseRepository() }

    val coroutineScope = rememberCoroutineScope()
    var fieldsList by remember { mutableStateOf<List<com.geopulse.app.network.FieldDto>>(emptyList()) }
    var activeField by remember { mutableStateOf<com.geopulse.app.network.FieldDto?>(null) }
    var satHealth by remember { mutableStateOf<com.geopulse.app.network.SatelliteRecordDto?>(null) }
    var soilMoisture by remember { mutableStateOf<com.geopulse.app.network.SoilMoistureDto?>(null) }
    var weatherDto by remember { mutableStateOf<com.geopulse.app.network.WeatherDto?>(null) }
    var sprayWindow by remember { mutableStateOf<com.geopulse.app.network.SprayWindowDto?>(null) }
    var isSyncing by remember { mutableStateOf(true) }

    suspend fun loadFieldTelemetry(field: com.geopulse.app.network.FieldDto?) {
        weatherDto = repo.getCurrentWeather(fieldId = field?.id)
        sprayWindow = repo.getSprayWindow(fieldId = field?.id)
        if (field != null) {
            satHealth = repo.getSatelliteHealth(field.id)
            soilMoisture = repo.getSatelliteMoisture(field.id)
        } else {
            satHealth = null
            soilMoisture = null
        }
    }

    LaunchedEffect(Unit) {
        isSyncing = true
        try {
            val summary = repo.getDashboardSummary()
            val fields = if (summary.fields.isNotEmpty()) summary.fields else repo.getFields()
            fieldsList = fields
            val resolved = com.geopulse.app.network.UserSession.resolveSelectedField(context, fields)
            activeField = resolved
            loadFieldTelemetry(resolved)
        } catch (_: Exception) {
        } finally {
            isSyncing = false
        }
    }

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = colors.bg
    ) {
        BoxWithConstraints(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    Brush.verticalGradient(
                        listOf(colors.bg, colors.bgGradEnd, colors.bg)
                    )
                ),
            contentAlignment = Alignment.TopCenter
        ) {
            val isTablet = maxWidth > 600.dp
            val contentWidth = if (isTablet) 600.dp else maxWidth
            val horizontalPadding = if (maxWidth < 360.dp) 12.dp else 16.dp

            LazyColumn(
                modifier = Modifier
                    .width(contentWidth)
                    .fillMaxHeight(),
                contentPadding = PaddingValues(
                    start = horizontalPadding,
                    end = horizontalPadding,
                    top = 10.dp,
                    bottom = 120.dp // Ample breathing room so floating bottom dock never overlaps content
                ),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // Tier 1: Top Header (Logo, greeting, farm switcher dropdown, notifications, profile)
                item {
                    HomeHeader(
                        colors = colors,
                        isTamil = isTamil,
                        activeFieldName = activeField?.name,
                        onProfileClick = onProfileClick,
                        onNotificationClick = onNotificationClick
                    )
                }

                // Tier 2: Selected Field Summary & Map (Interactive Satellite Map, observation date, field area)
                item {
                    FieldMapCard(
                        colors = colors,
                        syncedSatHealth = satHealth,
                        syncedSoilMoisture = soilMoisture,
                        onFieldSelected = { parcel ->
                            val matched = fieldsList.firstOrNull { it.id == parcel.id }
                            if (matched != null && matched.id != activeField?.id) {
                                activeField = matched
                                coroutineScope.launch {
                                    isSyncing = true
                                    try {
                                        loadFieldTelemetry(matched)
                                    } finally {
                                        isSyncing = false
                                    }
                                }
                            }
                        },
                        onMapClick = onFieldMapClick,
                        onFieldBoundaryClick = onFieldBoundaryClick
                    )
                }

                // Tier 3: Farm Condition Summary (Weather, Crop Health NDVI, Soil Water, Alerts)
                item {
                    FarmConditionSection(
                        colors = colors,
                        isTamil = isTamil,
                        isSyncing = isSyncing,
                        satHealth = satHealth,
                        soilMoisture = soilMoisture,
                        weatherDto = weatherDto,
                        sprayWindow = sprayWindow,
                        onCropHealthClick = onCropHealthClick,
                        onSoilMoistureClick = onSoilMoistureClick,
                        onWeatherClick = onWeatherClick,
                        onAlertsClick = onNotificationClick
                    )
                }

                // Tier 4: Most Important Recommended Action (What is happening, What to do, When, Why + 1 Action)
                item {
                    TodaysAdviceSection(
                        colors = colors,
                        isTamil = isTamil,
                        activeField = activeField,
                        soilMoisture = soilMoisture,
                        sprayWindow = sprayWindow,
                        onActionClick = onActionClick
                    )
                }

                // Tier 5: Upcoming Task or Important Warning (What matters today - contextual deep dive)
                item {
                    UpcomingTaskOrWarningSection(
                        colors = colors,
                        isTamil = isTamil,
                        sprayWindow = sprayWindow,
                        weatherDto = weatherDto,
                        onViewTaskClick = onActivityClick,
                        onViewAdvisoryClick = onWeatherClick
                    )
                }
            }
        }
    }
}

// -------------------------------------------------------------------------
// 1. Home Header: Farm Selector, Notification Bell, User Avatar
// -------------------------------------------------------------------------
@Composable
private fun HomeHeader(
    colors: PremiumColors,
    isTamil: Boolean,
    activeFieldName: String?,
    onProfileClick: () -> Unit,
    onNotificationClick: () -> Unit
) {
    val context = LocalContext.current
    val unreadCount = NotificationRepository.getUnreadCount(context)
    var showFarmDialog by remember { mutableStateOf(false) }
    val savedFarmName = remember { com.geopulse.app.network.UserSession.getFarmName(context).ifBlank { if (isTamil) "என் பண்ணை" else "My Farm" } }
    val farmerName = remember { com.geopulse.app.network.UserSession.getFullName(context).ifBlank { if (isTamil) "உழவர்" else "Farmer" } }
    var selectedFarmName by remember(savedFarmName) { mutableStateOf(savedFarmName) }
    val defaultSubtitle = activeFieldName ?: if (isTamil) "செயற்கைக்கோள் & வானிலை கண்காணிப்பு" else "Satellite & Weather Telemetry"
    var selectedFieldSubtitle by remember(defaultSubtitle) { mutableStateOf(defaultSubtitle) }

    val farmsList = remember(savedFarmName, isTamil) {
        listOf(
            savedFarmName to (if (isTamil) "முதன்மை வேளாண் நிலம்" else "Primary Agricultural Property"),
            (if (isTamil) "புதிய வயல் எல்லை" else "Mark New Parcel") to (if (isTamil) "வயல் எல்லை வரைக (+)" else "Draw field boundary (+)")
        )
    }

    if (showFarmDialog) {
        AlertDialog(
            onDismissRequest = { showFarmDialog = false },
            title = {
                Text(
                    if (isTamil) "பண்ணையைத் தேர்ந்தெடுக்கவும்" else "Switch Farm Property",
                    fontWeight = FontWeight.Bold,
                    color = colors.textPrimary,
                    fontSize = 18.sp
                )
            },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    farmsList.forEach { (farm, field) ->
                        val isCurrent = farm == selectedFarmName
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = if (isCurrent) colors.emerald.copy(alpha = 0.2f) else colors.cardBg,
                            border = BorderStroke(1.dp, if (isCurrent) colors.lime else colors.cardBorder),
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable {
                                    selectedFarmName = farm
                                    selectedFieldSubtitle = field
                                    showFarmDialog = false
                                }
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(14.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Column {
                                    Text(farm, fontWeight = FontWeight.Bold, color = colors.textPrimary, fontSize = 14.sp)
                                    Text(field, fontSize = 12.sp, color = colors.textSecondary)
                                }
                                if (isCurrent) {
                                    Icon(Icons.Default.Check, contentDescription = null, tint = colors.lime, modifier = Modifier.size(18.dp))
                                }
                            }
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { showFarmDialog = false }) {
                    Text("Close", color = colors.lime, fontWeight = FontWeight.Bold)
                }
            },
            containerColor = colors.cardBg
        )
    }

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        // Circular Leaf Logo Icon
        Box(
            modifier = Modifier
                .size(40.dp)
                .clip(CircleShape)
                .background(Brush.linearGradient(listOf(colors.lime, colors.emerald))),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = Icons.Default.Eco,
                contentDescription = "Farm Logo",
                tint = colors.bg,
                modifier = Modifier.size(24.dp)
            )
        }

        Spacer(Modifier.width(10.dp))

        // Farm name dropdown and greeting subtitle
        Column(
            modifier = Modifier
                .weight(1f)
                .clip(RoundedCornerShape(8.dp))
                .clickable { showFarmDialog = true }
                .padding(vertical = 2.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Text(
                    text = selectedFarmName,
                    color = colors.textPrimary,
                    fontSize = 16.5.sp,
                    fontWeight = FontWeight.Bold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                Icon(
                    imageVector = Icons.Default.KeyboardArrowDown,
                    contentDescription = "Select farm",
                    tint = colors.lime,
                    modifier = Modifier.size(18.dp)
                )
            }
            Text(
                text = if (isTamil) "வணக்கம், $farmerName 👋" else "Welcome, $farmerName 👋",
                color = colors.textSecondary,
                fontSize = 11.5.sp,
                fontWeight = FontWeight.Medium,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            Text(
                text = "🛰️ $selectedFieldSubtitle",
                color = colors.emerald,
                fontSize = 10.5.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }

        Spacer(Modifier.width(8.dp))

        // Notification Bell Icon with Red Alert Indicator
        Box(
            modifier = Modifier
                .size(38.dp)
                .clip(CircleShape)
                .background(colors.cardBg)
                .border(1.dp, colors.cardBorder, CircleShape)
                .clickable(onClick = onNotificationClick),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = Icons.Default.Notifications,
                contentDescription = "Notifications",
                tint = colors.textPrimary,
                modifier = Modifier.size(19.dp)
            )
            if (unreadCount > 0) {
                // Red alert badge dot
                Box(
                    modifier = Modifier
                        .align(Alignment.TopEnd)
                        .padding(top = 8.dp, end = 8.dp)
                        .size(7.dp)
                        .clip(CircleShape)
                        .background(Color(0xFFFF5252))
                )
            }
        }

        Spacer(Modifier.width(8.dp))

        // Profile Avatar Circle
        Box(
            modifier = Modifier
                .size(38.dp)
                .clip(CircleShape)
                .border(1.5.dp, colors.lime, CircleShape)
                .background(colors.cardBg)
                .clickable(onClick = onProfileClick),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = Icons.Default.Person,
                contentDescription = "Profile",
                tint = colors.lime,
                modifier = Modifier.size(20.dp)
            )
        }
    }
}

// -------------------------------------------------------------------------
// 2. FieldMapCard: Real Interactive MapLibre Satellite Farm Map
// -------------------------------------------------------------------------
@Composable
private fun FieldMapCard(
    colors: PremiumColors,
    syncedSatHealth: com.geopulse.app.network.SatelliteRecordDto?,
    syncedSoilMoisture: com.geopulse.app.network.SoilMoistureDto?,
    onFieldSelected: (FarmFieldParcel) -> Unit,
    onMapClick: () -> Unit,
    onFieldBoundaryClick: () -> Unit
) {
    val context = LocalContext.current
    val farmName = remember { com.geopulse.app.network.UserSession.getFarmName(context).ifBlank { "My Farm" } }
    InteractiveSatelliteFarmMap(
        modifier = Modifier.fillMaxWidth(),
        farmName = farmName,
        syncedSatHealth = syncedSatHealth,
        syncedSoilMoisture = syncedSoilMoisture,
        onFieldSelected = onFieldSelected,
        onOpenFullGisMap = onMapClick,
        onDetailedHealthClick = { onFieldBoundaryClick() }
    )
}

// -------------------------------------------------------------------------
// 3. Farm Condition: 4 Simple Status Cards in a 2x2 Grid (Live Backend Data)
// -------------------------------------------------------------------------
@Composable
private fun FarmConditionSection(
    colors: PremiumColors,
    isTamil: Boolean,
    isSyncing: Boolean,
    satHealth: com.geopulse.app.network.SatelliteRecordDto?,
    soilMoisture: com.geopulse.app.network.SoilMoistureDto?,
    weatherDto: com.geopulse.app.network.WeatherDto?,
    sprayWindow: com.geopulse.app.network.SprayWindowDto?,
    onCropHealthClick: () -> Unit,
    onSoilMoistureClick: () -> Unit,
    onWeatherClick: () -> Unit,
    onAlertsClick: () -> Unit
) {
    val context = LocalContext.current
    val currentNotifications = NotificationRepository.getNotifications(context)
    val activeNotificationsCount = currentNotifications.size

    val cropValue = when {
        isSyncing -> if (isTamil) "இணைக்கிறது..." else "Syncing..."
        satHealth?.ndviValue != null -> {
            val pct = (satHealth.ndviValue * 100).toInt().coerceIn(0, 100)
            "$pct% · ${satHealth.healthStatus}"
        }
        satHealth != null -> if (isTamil) "பயிர் மதிப்பீடு" else "Canopy Screened"
        else -> if (isTamil) "வயல் சேர்க்க" else "Add Parcel"
    }
    val cropSubtitle = when {
        isSyncing -> if (isTamil) "வயல் தரவு புதுப்பிக்கிறது" else "Updating parcel telemetry"
        satHealth?.ndviValue != null -> "NDVI: ${String.format(java.util.Locale.US, "%.2f", satHealth.ndviValue)} (${satHealth.recordedDate})"
        satHealth != null -> if (isTamil) "மேகமூட்டம் · வானிலை மதிப்பீடு" else "Cloud-screened via climate"
        else -> if (isTamil) "வயலைத் தேர்ந்தெடுத்து பார்க்கவும்" else "Select parcel for greenness"
    }

    val moisturePct = soilMoisture?.moisturePercentage?.toInt()
    val isEstimatedSoil = (soilMoisture?.fallbackLevel ?: 1) >= 4
    val soilValue = when {
        isSyncing -> if (isTamil) "இணைக்கிறது..." else "Syncing..."
        moisturePct != null -> {
            val stLabel = if (moisturePct >= 50) (if (isTamil) "போதுமானது" else "Optimal")
            else if (moisturePct >= 30) (if (isTamil) "மிதமானது" else "Moderate")
            else (if (isTamil) "குறைவு" else "Deficit")
            "${if (isEstimatedSoil) "~" else ""}$moisturePct% · $stLabel"
        }
        else -> if (isTamil) "வயல் ஆய்வு" else "Field Check"
    }
    val soilSubtitle = when {
        isSyncing -> if (isTamil) "மண் ஈரப்பதம் புதுப்பிக்கிறது" else "Updating root-zone estimate"
        soilMoisture?.informationType == "MEASURED" -> if (isTamil) "வயல் மண் அளவீடு" else "Direct Field Measurement"
        soilMoisture?.informationType == "USER_REPORTED" -> if (isTamil) "உழவர் வயல் பதிவு" else "Farmer Field Report"
        soilMoisture != null -> if (isTamil) "செயற்கைக்கோள் & வானிலை மதிப்பீடு" else "Satellite & Weather Estimate"
        else -> if (isTamil) "மண் ஈரப்பதம் பார்க்க வயல் சேர்க்க" else "Add/select parcel to estimate"
    }

    val tempVal = sprayWindow?.temperatureC?.toInt() ?: weatherDto?.temperatureC?.toInt()
    val windVal = sprayWindow?.currentWindKmh?.toInt() ?: weatherDto?.windSpeedKmh?.toInt()
    val isSpraySafe = sprayWindow?.isSafeNow ?: weatherDto?.spraySafe
    val weatherValue = when {
        isSyncing -> if (isTamil) "இணைக்கிறது..." else "Syncing..."
        tempVal != null -> {
            val safeTag = when (isSpraySafe) {
                true -> if (isTamil) "தெளிக்கலாம்" else "Spray Safe"
                false -> if (isTamil) "தெளிக்க வேண்டாம்" else "Unsafe Spray"
                null -> if (isTamil) "சரிபார்க்க" else "Check"
            }
            "${tempVal}°C · $safeTag"
        }
        else -> if (isTamil) "பருவகால குறிப்பு" else "Climate Check"
    }
    val weatherSubtitle = if (windVal != null) {
        if (isTamil) "காற்று $windVal கி.மீ/மணி" else "Wind $windVal km/h"
    } else {
        if (isTamil) "நேரடி வானிலை" else "Live Open-Meteo NWP"
    }

    val alertsValue = if (isTamil) {
        "$activeNotificationsCount அறிவிப்புகள்"
    } else if (activeNotificationsCount == 1) {
        "1 Notice"
    } else {
        "$activeNotificationsCount Notices"
    }
    val latestAlertTitle = currentNotifications.firstOrNull()?.title
        ?: (if (isTamil) "விழிப்பூட்டல் மையம்" else "Open Alert Center")

    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = if (isTamil) "பண்ணை நிலைமை" else "Farm Condition",
                color = colors.textPrimary,
                fontSize = if (isTamil) 15.sp else 16.5.sp,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.weight(1f).padding(end = 8.dp)
            )
            Text(
                text = if (isTamil) "நேரடி செயற்கைக்கோள் & வானிலை" else "Live Telemetry & Model Status",
                color = colors.textSecondary,
                fontSize = 10.5.sp,
                lineHeight = 13.5.sp,
                maxLines = 2
            )
        }

        // 2x2 Grid: Row 1
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            ConditionStatusCard(
                modifier = Modifier.weight(1f),
                title = if (isTamil) "பயிர் நலம்" else "Crop Health",
                value = cropValue,
                subtitle = cropSubtitle,
                icon = Icons.Default.Eco,
                tint = colors.lime,
                colors = colors,
                onClick = onCropHealthClick
            )

            ConditionStatusCard(
                modifier = Modifier.weight(1f),
                title = if (isTamil) "மண் ஈரப்பதம்" else "Soil Water",
                value = soilValue,
                subtitle = soilSubtitle,
                icon = Icons.Default.WaterDrop,
                tint = colors.blue,
                colors = colors,
                onClick = onSoilMoistureClick
            )
        }

        // 2x2 Grid: Row 2
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            ConditionStatusCard(
                modifier = Modifier.weight(1f),
                title = if (isTamil) "வானிலை" else "Weather",
                value = weatherValue,
                subtitle = weatherSubtitle,
                icon = Icons.Default.WbSunny,
                tint = if (isSpraySafe == false) colors.coral else colors.amber,
                colors = colors,
                onClick = onWeatherClick
            )

            ConditionStatusCard(
                modifier = Modifier.weight(1f),
                title = if (isTamil) "எச்சரிக்கைகள்" else "Farm Alerts",
                value = alertsValue,
                subtitle = latestAlertTitle,
                icon = Icons.Default.Notifications,
                tint = colors.coral,
                colors = colors,
                onClick = onAlertsClick
            )
        }
    }
}

@Composable
private fun ConditionStatusCard(
    modifier: Modifier = Modifier,
    title: String,
    value: String,
    subtitle: String,
    icon: ImageVector,
    tint: Color,
    colors: PremiumColors,
    onClick: () -> Unit
) {
    Surface(
        modifier = modifier
            .clip(RoundedCornerShape(14.dp))
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(14.dp),
        color = colors.cardBg,
        shadowElevation = 2.dp,
        border = BorderStroke(1.dp, tint.copy(alpha = 0.28f))
    ) {
        Column(
            modifier = Modifier
                .background(
                    Brush.verticalGradient(
                        listOf(
                            tint.copy(alpha = 0.06f),
                            Color.Transparent
                        )
                    )
                )
                .padding(12.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    color = colors.textSecondary,
                    fontSize = 11.5.sp,
                    fontWeight = FontWeight.Medium
                )
                Box(
                    modifier = Modifier
                        .size(28.dp)
                        .clip(CircleShape)
                        .background(tint.copy(alpha = 0.15f)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = icon,
                        contentDescription = null,
                        tint = tint,
                        modifier = Modifier.size(15.dp)
                    )
                }
            }

            Spacer(Modifier.height(6.dp))

            Text(
                text = value,
                color = colors.textPrimary,
                fontSize = 15.sp,
                fontWeight = FontWeight.Bold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )

            Spacer(Modifier.height(2.dp))

            Text(
                text = subtitle,
                color = tint,
                fontSize = 10.5.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

// -------------------------------------------------------------------------
// 4. Today's Advice: Clear Practical Answers (What, What to do, When, Why)
// -------------------------------------------------------------------------
@Composable
private fun TodaysAdviceSection(
    colors: PremiumColors,
    isTamil: Boolean,
    activeField: com.geopulse.app.network.FieldDto?,
    soilMoisture: com.geopulse.app.network.SoilMoistureDto?,
    sprayWindow: com.geopulse.app.network.SprayWindowDto?,
    onActionClick: () -> Unit
) {
    val context = LocalContext.current
    val fieldLabel = activeField?.name ?: (if (isTamil) "உங்கள் வயல்" else "your field")
    val moistureOffline = soilMoisture?.id == 0 && (soilMoisture.fallbackLevel ?: 0) >= 5
    val moistureText = when {
        moistureOffline -> if (isTamil) "இணைப்பு இல்லை (கைமுறையாக மண்ணைச் சரிபார்க்கவும்)" else "offline — check soil moisture directly"
        soilMoisture != null -> "${soilMoisture.moisturePercentage.toInt()}% (${soilMoisture.status})"
        else -> if (isTamil) "மதிப்பிடப்படுகிறது" else "evaluating"
    }
    val sprayVerdict = sprayWindow?.let { if (isTamil) (it.verdictTa ?: it.verdict) else it.verdict }
        ?: (if (isTamil) "மருந்து தெளிப்பு நேரம் வானிலை அடிப்படையில் மதிப்பிடப்படுகிறது." else "Evaluating spray timing against live wind and rain conditions.")
    val nextWin = sprayWindow?.let {
        if (isTamil) it.recommendedHoursTa?.firstOrNull() else it.recommendedHours.firstOrNull()
    } ?: (if (isTamil) "காலை 06:00 - 09:00 IST" else "Early morning (06:00 - 09:00 IST)")

    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        color = colors.cardBgElevated,
        border = BorderStroke(1.dp, colors.lime.copy(alpha = 0.35f))
    ) {
        Column(
            modifier = Modifier.padding(15.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            // Header with Sprout Badge
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    modifier = Modifier.weight(1f).padding(end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(CircleShape)
                            .background(colors.lime.copy(alpha = 0.18f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = Icons.Default.Spa,
                            contentDescription = null,
                            tint = colors.lime,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = if (isTamil) "இன்றைய வேளாண் ஆலோசனை" else "TODAY'S FARM ADVICE",
                            color = colors.lime,
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.Bold,
                            letterSpacing = 0.6.sp
                        )
                        Text(
                            text = if (isTamil) "மண் ஈரப்பதம் & வானிலை அடிப்படையிலான வழிகாட்டுதல்" else "Timely guidance based on soil and live weather",
                            color = colors.textSecondary,
                            fontSize = 10.5.sp
                        )
                    }
                }

                Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = colors.emerald.copy(alpha = 0.2f)
                ) {
                    Text(
                        text = if (isTamil) "முக்கியம்" else "Active Advice",
                        color = colors.lime,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        softWrap = false,
                        modifier = Modifier.padding(horizontal = 7.dp, vertical = 3.dp)
                    )
                }
            }

            HorizontalDivider(color = colors.cardBorder)

            // 4 Clear Farmer Guidance Rows
            AdviceRow(
                label = if (isTamil) "தற்போதைய நிலை:" else "What is happening:",
                detail = if (isTamil) "$fieldLabel மண் ஈரப்பதம்: $moistureText." else "$fieldLabel root-zone moisture model: $moistureText.",
                colors = colors
            )
            AdviceRow(
                label = if (isTamil) "செய்ய வேண்டியது:" else "What to do:",
                detail = sprayVerdict,
                colors = colors
            )
            AdviceRow(
                label = if (isTamil) "எப்போது:" else "When:",
                detail = nextWin,
                colors = colors
            )
            AdviceRow(
                label = if (isTamil) "ஏன்:" else "Why:",
                detail = if (isTamil) "சரியான ஈரப்பதம் மற்றும் அமைதியான காற்றில் இடுபொருள் விரயமில்லாமல் பயிருக்குச் சேரும்."
                       else "Proper moisture and calm wind prevent nutrient/chemical loss and drift.",
                colors = colors
            )

            Spacer(Modifier.height(4.dp))

            // Primary Action Button
            Button(
                onClick = onActionClick,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(48.dp),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = colors.accentGreen,
                    contentColor = Color.White
                )
            ) {
                Text(
                    text = if (isTamil) "உரப் பரிந்துரையைப் பார்க்க >" else "View Fertilizer Recommendation >",
                    fontWeight = FontWeight.Bold,
                    fontSize = 14.sp
                )
            }

            // Secondary Call Kisan Helpline Prompt
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable {
                        val dialIntent = Intent(Intent.ACTION_DIAL, Uri.parse("tel:18001801551"))
                        context.startActivity(dialIntent)
                    },
                shape = RoundedCornerShape(10.dp),
                color = colors.cardBg,
                border = BorderStroke(1.dp, colors.cardBorder)
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Icon(
                        imageVector = Icons.Default.Phone,
                        contentDescription = null,
                        tint = colors.emerald,
                        modifier = Modifier.size(16.dp)
                    )
                    Text(
                        text = if (isTamil) "வேளாண் உதவி மையம்: 1800-180-1551" else "Need agronomist guidance? Call Kisan Helpline 1800-180-1551",
                        fontSize = 11.sp,
                        color = colors.textSecondary,
                        fontWeight = FontWeight.Medium
                    )
                }
            }
        }
    }
}

@Composable
private fun AdviceRow(
    label: String,
    detail: String,
    colors: PremiumColors
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(6.dp),
        verticalAlignment = Alignment.Top
    ) {
        Text(
            text = label,
            fontWeight = FontWeight.Bold,
            color = colors.textPrimary,
            fontSize = 12.sp,
            modifier = Modifier.width(115.dp)
        )
        Text(
            text = detail,
            color = colors.textSecondary,
            fontSize = 12.sp,
            lineHeight = 16.5.sp,
            modifier = Modifier.weight(1f)
        )
    }
}

// -------------------------------------------------------------------------
// 5. Upcoming Task or Important Warning: Contextual Operational Banner
// -------------------------------------------------------------------------
@Composable
private fun UpcomingTaskOrWarningSection(
    colors: PremiumColors,
    isTamil: Boolean,
    sprayWindow: com.geopulse.app.network.SprayWindowDto?,
    weatherDto: com.geopulse.app.network.WeatherDto?,
    onViewTaskClick: () -> Unit,
    onViewAdvisoryClick: () -> Unit
) {
    val windVal = sprayWindow?.currentWindKmh?.toInt() ?: weatherDto?.windSpeedKmh?.toInt()
    val tempVal = sprayWindow?.temperatureC?.toInt() ?: weatherDto?.temperatureC?.toInt()
    val isSafe = sprayWindow?.isSafeNow ?: weatherDto?.spraySafe ?: false
    val bannerTitle = if (isSafe) {
        if (isTamil) "இலைவழி ஊட்டச்சத்து தெளிப்பு நேரம்" else "Foliar Nutrient Spraying Window"
    } else {
        if (isTamil) "வானிலை & தெளிப்பு எச்சரிக்கை" else "Weather & Spray Caution Notice"
    }
    val bannerDetail = sprayWindow?.let { if (isTamil) (it.verdictTa ?: it.verdict) else it.verdict }
        ?: if (windVal != null && tempVal != null) {
            if (isTamil) "தற்போதைய வானிலை: காற்று $windVal கி.மீ/மணி, வெப்பநிலை ${tempVal}°C."
            else "Current microclimate: wind $windVal km/h, temperature ${tempVal}°C."
        } else {
            if (isTamil) "நெல்/பருத்தி வயலின் வானிலை மற்றும் பணிகள் சரிபார்க்கப்படுகின்றன."
            else "Checking live field weather and scheduled farming tasks."
        }

    Surface(
        shape = RoundedCornerShape(16.dp),
        color = colors.cardBg,
        border = BorderStroke(1.dp, colors.cardBorder),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    modifier = Modifier.weight(1f).padding(end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(CircleShape)
                            .background(colors.lime.copy(alpha = 0.15f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = Icons.Default.Assessment,
                            contentDescription = null,
                            tint = colors.lime,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = if (isTamil) "அடுத்த வயல் செயல்பாடு" else "UPCOMING FARM ACTIVITY",
                            color = colors.lime,
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.Bold,
                            letterSpacing = 0.5.sp
                        )
                        Text(
                            text = if (isTamil) "உங்கள் நிலத்திற்கான முக்கிய பணி" else "Priority task scheduled for your land",
                            color = colors.textSecondary,
                            fontSize = 10.5.sp
                        )
                    }
                }

                Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = colors.emerald.copy(alpha = 0.2f)
                ) {
                    Text(
                        text = if (isTamil) "இன்று" else "Today",
                        color = colors.lime,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        softWrap = false,
                        modifier = Modifier.padding(horizontal = 7.dp, vertical = 3.dp)
                    )
                }
            }

            HorizontalDivider(color = colors.cardBorder)

            Text(
                text = bannerTitle,
                fontWeight = FontWeight.Bold,
                fontSize = 14.sp,
                color = colors.textPrimary
            )

            Text(
                text = bannerDetail,
                fontSize = 12.sp,
                color = colors.textSecondary,
                lineHeight = 16.5.sp
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedButton(
                    onClick = onViewAdvisoryClick,
                    modifier = Modifier
                        .weight(1f)
                        .height(44.dp),
                    shape = RoundedCornerShape(10.dp),
                    colors = ButtonDefaults.outlinedButtonColors(contentColor = colors.lime),
                    border = BorderStroke(1.dp, colors.lime.copy(alpha = 0.6f))
                ) {
                    Text(
                        text = if (isTamil) "வானிலை விவரம்" else "Weather Details",
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 12.5.sp
                    )
                }

                Button(
                    onClick = onViewTaskClick,
                    modifier = Modifier
                        .weight(1f)
                        .height(44.dp),
                    shape = RoundedCornerShape(10.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = colors.accentGreen,
                        contentColor = Color.White
                    )
                ) {
                    Text(
                        text = if (isTamil) "பணிகளைத் திற >" else "Open Activity >",
                        fontWeight = FontWeight.Bold,
                        fontSize = 12.5.sp
                    )
                }
            }
        }
    }
}

// -------------------------------------------------------------------------
// 5. Quick Actions: Exactly 6 Primary Cards + Expandable "All 14 Tools"
// -------------------------------------------------------------------------
data class HubTileItem(
    val title: String,
    val subtitle: String,
    val icon: ImageVector,
    val tint: Color,
    val targetClass: Class<*>
)

@Composable
private fun QuickActionsSection(
    colors: PremiumColors,
    onNavigate: (Class<*>) -> Unit
) {
    var showAllTools by remember { mutableStateOf(false) }

    // 6 Primary Daily Operations Tools (Never overwhelming)
    val primaryTools = remember {
        listOf(
            HubTileItem("Watering Advice", "Irrigation scheduling", Icons.Default.WaterDrop, colors.blue, Screen13Activity::class.java),
            HubTileItem("Crop Health", "NDVI & canopy vigor", Icons.Default.Eco, colors.lime, Screen11Activity::class.java),
            HubTileItem("Weather Forecast", "Forecast & spray window", Icons.Default.WbSunny, colors.amber, Screen14Activity::class.java),
            HubTileItem("Fertilizer Guide", "Crop-specific dosage", Icons.Default.Spa, colors.emerald, Screen20Activity::class.java),
            HubTileItem("Pest Advisory", "Scouting & control", Icons.Default.BugReport, colors.coral, Screen15Activity::class.java),
            HubTileItem("Mandi Prices", "APMC wholesale rates", Icons.AutoMirrored.Filled.TrendingUp, colors.lime, Screen27Activity::class.java)
        )
    }

    // Additional Specialized Tools (Cleanly accessible when needed)
    val secondaryTools = remember {
        listOf(
            HubTileItem("Yield Predictor", "Field-based estimate", Icons.Default.Assessment, colors.lime, Screen16Activity::class.java),
            HubTileItem("GPS Boundary", "Verify Perimeter", Icons.Default.Place, colors.amber, Screen17Activity::class.java),
            HubTileItem("Crop Calendar", "Stage & operations", Icons.Default.CalendarToday, colors.blue, Screen18Activity::class.java),
            HubTileItem("Field Plowing", "Soil workability", Icons.Default.Agriculture, colors.amber, Screen19Activity::class.java),
            HubTileItem("Farm Budget", "Track expenses", Icons.Default.AttachMoney, colors.emerald, Screen22Activity::class.java),
            HubTileItem("Kisan Helpline", "1800-180-1551", Icons.Default.Phone, colors.emerald, Screen26Activity::class.java),
            HubTileItem("Alert Center", "Weather & field alerts", Icons.Default.Warning, colors.coral, Screen28Activity::class.java),
            HubTileItem("Organic Soil", "Compost & Biochar", Icons.Default.Spa, colors.lime, Screen25Activity::class.java)
        )
    }

    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text(
                    text = "Quick Farm Actions",
                    color = colors.textPrimary,
                    fontSize = 16.5.sp,
                    fontWeight = FontWeight.Bold
                )
                Text(
                    text = "Direct 1-tap access to everyday farming operations",
                    color = colors.textSecondary,
                    fontSize = 11.sp
                )
            }

            Surface(
                shape = RoundedCornerShape(8.dp),
                color = colors.emerald.copy(alpha = 0.18f)
            ) {
                Text(
                    text = "6 Core Actions",
                    fontSize = 10.5.sp,
                    fontWeight = FontWeight.Bold,
                    color = colors.emerald,
                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                )
            }
        }

        // 6 Primary Cards (2 Columns x 3 Rows)
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            primaryTools.chunked(2).forEach { rowPair ->
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    rowPair.forEach { tile ->
                        Surface(
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(12.dp))
                                .clickable { onNavigate(tile.targetClass) },
                            shape = RoundedCornerShape(12.dp),
                            color = colors.cardBg,
                            border = BorderStroke(1.dp, colors.cardBorder)
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 11.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(9.dp)
                            ) {
                                Box(
                                    modifier = Modifier
                                        .size(34.dp)
                                        .clip(CircleShape)
                                        .background(tile.tint.copy(alpha = 0.15f)),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(
                                        imageVector = tile.icon,
                                        contentDescription = tile.title,
                                        tint = tile.tint,
                                        modifier = Modifier.size(18.dp)
                                    )
                                }
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = tile.title,
                                        color = colors.textPrimary,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 12.sp,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                    Text(
                                        text = tile.subtitle,
                                        color = tile.tint,
                                        fontWeight = FontWeight.SemiBold,
                                        fontSize = 10.sp,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }

        // Expandable / Bottom Sheet Drawer Button for Remaining Tools
        OutlinedButton(
            onClick = { showAllTools = !showAllTools },
            modifier = Modifier
                .fillMaxWidth()
                .height(42.dp),
            shape = RoundedCornerShape(10.dp),
            border = BorderStroke(1.dp, colors.lime.copy(alpha = 0.4f)),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = colors.lime)
        ) {
            Text(
                text = if (showAllTools) "Hide Additional Tools ▴" else "View All 14 Farming Tools ▾",
                fontSize = 12.5.sp,
                fontWeight = FontWeight.Bold
            )
        }

        // Expandable Additional Tools
        AnimatedVisibility(
            visible = showAllTools,
            enter = fadeIn() + expandVertically(),
            exit = fadeOut() + shrinkVertically()
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                secondaryTools.chunked(2).forEach { rowPair ->
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        rowPair.forEach { tile ->
                            Surface(
                                modifier = Modifier
                                    .weight(1f)
                                    .clip(RoundedCornerShape(12.dp))
                                    .clickable { onNavigate(tile.targetClass) },
                                shape = RoundedCornerShape(12.dp),
                                color = colors.cardBgElevated,
                                border = BorderStroke(1.dp, colors.cardBorder)
                            ) {
                                Row(
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 10.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(9.dp)
                                ) {
                                    Box(
                                        modifier = Modifier
                                            .size(32.dp)
                                            .clip(CircleShape)
                                            .background(tile.tint.copy(alpha = 0.15f)),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        Icon(
                                            imageVector = tile.icon,
                                            contentDescription = tile.title,
                                            tint = tile.tint,
                                            modifier = Modifier.size(17.dp)
                                        )
                                    }
                                    Column(modifier = Modifier.weight(1f)) {
                                        Text(
                                            text = tile.title,
                                            color = colors.textPrimary,
                                            fontWeight = FontWeight.Bold,
                                            fontSize = 12.sp,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                        Text(
                                            text = tile.subtitle,
                                            color = tile.tint,
                                            fontWeight = FontWeight.SemiBold,
                                            fontSize = 9.5.sp,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
