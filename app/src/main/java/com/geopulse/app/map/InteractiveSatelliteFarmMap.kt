package com.geopulse.app.map

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Color as AndroidColor
import android.location.Location
import android.location.LocationManager
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import com.geopulse.app.network.GeoPulseRepository
import com.geopulse.app.network.SatelliteRecordDto
import com.geopulse.app.network.SoilMoistureDto
import com.geopulse.app.ui.theme.EmeraldPrimary
import com.geopulse.app.ui.theme.LimeAccent
import com.geopulse.app.ui.theme.PineDark
import kotlinx.coroutines.launch
import org.maplibre.android.annotations.Marker
import org.maplibre.android.annotations.MarkerOptions
import org.maplibre.android.annotations.Polygon
import org.maplibre.android.annotations.PolygonOptions
import org.maplibre.android.annotations.Polyline
import org.maplibre.android.annotations.PolylineOptions
import org.maplibre.android.camera.CameraPosition
import org.maplibre.android.camera.CameraUpdateFactory
import org.maplibre.android.geometry.LatLng
import org.maplibre.android.maps.MapLibreMap

/**
 * Data representation of a verified farmer field parcel on the interactive map.
 */
data class FarmFieldParcel(
    val id: Int,
    val name: String,
    val cropType: String,
    val areaAcres: Double,
    val areaHectares: Double,
    val status: String,
    val latitude: Double,
    val longitude: Double,
    val boundaryWkt: String,
    val polygonPoints: List<LatLng>,
    val latestSatelliteDate: String? = null,
    val ndviValue: Double? = null,
    val healthStatus: String = "Canopy Screening",
    val moisturePct: Double? = null,
    val dataSource: String = "Sentinel-2 + Climate"
)

/**
 * Real, Fully-Interactive MapLibre Satellite Farm Map for the GeoPulse Homepage.
 *
 * Implements:
 * 1. Esri World Imagery real high-resolution satellite basemap (with Street & Hybrid toggles)
 * 2. Real farmer field boundaries loaded from backend database / GeoJSON
 * 3. Smooth pinch-to-zoom, drag, pan, rotation, and double-tap zoom
 * 4. Multi-touch gesture protection preventing parent LazyColumn/HorizontalPager scrolling
 * 5. Floating controls: My Location (GPS), Zoom In/Out, Reset North, Recenter Field
 * 6. Interactive field polygon selection with visual highlight
 * 7. Bottom field telemetry card with authentic Copernicus Sentinel-2C NDVI & moisture data
 * 8. Provider attribution and graceful empty/error states
 */
@Composable
fun InteractiveSatelliteFarmMap(
    modifier: Modifier = Modifier,
    farmName: String = "Farm Parcel",
    initialSelectedFieldId: Int = 1,
    syncedSatHealth: SatelliteRecordDto? = null,
    syncedSoilMoisture: SoilMoistureDto? = null,
    onOpenFullGisMap: () -> Unit = {},
    onFieldSelected: (FarmFieldParcel) -> Unit = {},
    onDetailedHealthClick: (Int) -> Unit = {}
) {
    val context = LocalContext.current
    val density = LocalDensity.current
    val coroutineScope = rememberCoroutineScope()
    val repository = remember { GeoPulseRepository() }
    val mapView = rememberMapLibreViewWithLifecycle()

    var mapLibreInstance by remember { mutableStateOf<MapLibreMap?>(null) }
    var activeBasemap by remember { mutableStateOf(BasemapType.SATELLITE) }
    var appliedBasemap by remember { mutableStateOf<BasemapType?>(null) }
    var fieldsList by remember { mutableStateOf<List<FarmFieldParcel>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FarmFieldParcel?>(null) }
    var isLoading by remember { mutableStateOf(true) }
    var showFieldDropdown by remember { mutableStateOf(false) }
    var showBasemapDropdown by remember { mutableStateOf(false) }
    var deviceLocationMarker by remember { mutableStateOf<Marker?>(null) }
    var isLocatingDevice by remember { mutableStateOf(false) }

    // Map annotations tracker
    val renderedPolygons = remember { mutableListOf<Polygon>() }
    val renderedPolylines = remember { mutableListOf<Polyline>() }
    val renderedMarkers = remember { mutableListOf<Marker>() }

    // Helper: Redraw field polygons and centroid markers on MapLibre
    fun syncMapOverlays(map: MapLibreMap) {
        if (map.style == null) return
        renderedPolygons.forEach { map.removePolygon(it) }
        renderedPolygons.clear()
        renderedPolylines.forEach { map.removePolyline(it) }
        renderedPolylines.clear()
        renderedMarkers.forEach {
            if (it != deviceLocationMarker) {
                map.removeMarker(it)
            }
        }
        renderedMarkers.clear()

        fieldsList.forEach { field ->
            val cleanPoints = GeospatialMath.sanitizeOpenRing(field.polygonPoints)
            if (cleanPoints.size >= 3) {
                val isSelected = field.id == selectedField?.id
                val selfIntersects = GeospatialMath.hasSelfIntersection(cleanPoints)

                if (!selfIntersects) {
                    val fillColor = if (isSelected) {
                        AndroidColor.argb(115, 129, 199, 132) // Translucent Emerald
                    } else {
                        AndroidColor.argb(65, 46, 125, 50)    // Subtle Forest Green
                    }
                    val strokeColor = if (isSelected) AndroidColor.WHITE else AndroidColor.parseColor("#81C784")

                    val polygon = map.addPolygon(
                        PolygonOptions()
                            .addAll(cleanPoints)
                            .fillColor(fillColor)
                            .strokeColor(strokeColor)
                    )
                    renderedPolygons.add(polygon)

                    val outline = map.addPolyline(
                        PolylineOptions()
                            .addAll(cleanPoints + cleanPoints.first())
                            .color(strokeColor)
                            .width(if (isSelected) 3.0f else 2.0f)
                    )
                    renderedPolylines.add(outline)
                } else {
                    val warningOutline = map.addPolyline(
                        PolylineOptions()
                            .addAll(cleanPoints + cleanPoints.first())
                            .color(AndroidColor.parseColor("#FFB300"))
                            .width(3.2f)
                    )
                    renderedPolylines.add(warningOutline)
                }

                // Field Centroid Pin
                val centroid = GeospatialMath.getCentroid(cleanPoints)
                val marker = map.addMarker(
                    MarkerOptions()
                        .position(centroid)
                        .title(field.name)
                        .snippet(
                            if (selfIntersects) "${GeospatialMath.formatAcres(field.areaAcres)} · Boundary needs redraw"
                            else "${GeospatialMath.formatAcres(field.areaAcres)} · ${field.cropType}"
                        )
                )
                renderedMarkers.add(marker)
            }
        }
    }

    // Function to animate camera to fit field bounds cleanly above bottom telemetry overlay
    fun focusField(map: MapLibreMap, field: FarmFieldParcel) {
        val cleanPoints = GeospatialMath.sanitizeOpenRing(field.polygonPoints)
        if (cleanPoints.size >= 3) {
            val bounds = GeospatialMath.getBounds(cleanPoints)
            if (bounds != null) {
                val padLeftPx = with(density) { 44.dp.roundToPx() }
                val padTopPx = with(density) { 64.dp.roundToPx() }
                val padRightPx = with(density) { 58.dp.roundToPx() }
                val padBottomPx = with(density) { 148.dp.roundToPx() }
                try {
                    map.animateCamera(
                        CameraUpdateFactory.newLatLngBounds(bounds, padLeftPx, padTopPx, padRightPx, padBottomPx),
                        900
                    )
                } catch (_: Exception) {
                    val centroid = GeospatialMath.getCentroid(cleanPoints)
                    map.animateCamera(CameraUpdateFactory.newLatLngZoom(centroid, 14.5), 900)
                }
            }
        } else {
            map.animateCamera(CameraUpdateFactory.newLatLngZoom(LatLng(field.latitude, field.longitude), 14.5), 900)
        }
    }

    // Fetch fields from backend repository (GeoJSON or /api/v1/fields)
    LaunchedEffect(Unit) {
        isLoading = true
        try {
            val geoJsonDto = repository.getFieldsGeoJson()
            val parsedFields = mutableListOf<FarmFieldParcel>()

            if (geoJsonDto != null && geoJsonDto.features.isNotEmpty()) {
                geoJsonDto.features.forEach { feat ->
                    val props = feat.properties
                    val wktStr = props.boundaryWkt ?: ""
                    val geoJsonPts = GeospatialMath.parseGeoJsonGeometryToLatLngList(feat.geometry)
                    val pts = if (geoJsonPts.size >= 3) geoJsonPts else GeospatialMath.parseWktToLatLngList(wktStr)
                    val preciseHa = if (props.areaAcres > 0.0) props.areaAcres / 2.47105 else props.areaHectares
                    parsedFields.add(
                        FarmFieldParcel(
                            id = props.id,
                            name = props.name,
                            cropType = props.cropType,
                            areaAcres = props.areaAcres,
                            areaHectares = preciseHa,
                            status = props.status,
                            latitude = props.latitude,
                            longitude = props.longitude,
                            boundaryWkt = wktStr,
                            polygonPoints = pts,
                            latestSatelliteDate = props.latestSatelliteDate,
                            ndviValue = props.ndviValue,
                            healthStatus = props.healthStatus?.takeIf { it.isNotBlank() && !it.equals("No Observation", ignoreCase = true) } ?: "Canopy Screening",
                            moisturePct = props.moisturePct,
                            dataSource = props.disclaimer?.takeIf { it.isNotBlank() } ?: "Sentinel-2 + Climate"
                        )
                    )
                }
            } else {
                // Fallback to standard /api/v1/fields
                val fieldsDto = repository.getFields()
                fieldsDto.forEach { f ->
                    val wktStr = f.boundary ?: ""
                    val pts = GeospatialMath.parseWktToLatLngList(wktStr)
                    val preciseHa = f.areaAcres / 2.47105
                    parsedFields.add(
                        FarmFieldParcel(
                            id = f.id,
                            name = f.name,
                            cropType = f.cropType,
                            areaAcres = f.areaAcres,
                            areaHectares = preciseHa,
                            status = f.status,
                            latitude = f.latitude,
                            longitude = f.longitude,
                            boundaryWkt = wktStr,
                            polygonPoints = pts,
                            latestSatelliteDate = null,
                            ndviValue = null,
                            healthStatus = "Canopy Screening",
                            moisturePct = null,
                            dataSource = "Sentinel-2 + Climate"
                        )
                    )
                }
            }

            fieldsList = parsedFields
            val savedFieldId = com.geopulse.app.network.UserSession.getSelectedFieldId(context)
            val initial = parsedFields.firstOrNull { it.id == savedFieldId }
                ?: parsedFields.firstOrNull { it.id == initialSelectedFieldId }
                ?: parsedFields.firstOrNull()
            selectedField = initial
            if (initial != null) {
                com.geopulse.app.network.UserSession.setSelectedFieldId(context, initial.id)
                onFieldSelected(initial)
            }
        } catch (_: Exception) {
            // Live network call failed: clean empty state, no dummy data
            fieldsList = emptyList()
            selectedField = null
        } finally {
            isLoading = false
        }
    }

    // Effect: Sync map overlays whenever mapLibreInstance, fieldsList, or selectedField change
    LaunchedEffect(mapLibreInstance, fieldsList, selectedField) {
        val map = mapLibreInstance ?: return@LaunchedEffect
        map.getStyle {
            syncMapOverlays(map)
        }
        selectedField?.let { focusField(map, it) }
    }

    // Effect: Switch basemap style cleanly only once per distinct selection
    LaunchedEffect(activeBasemap, mapLibreInstance) {
        val map = mapLibreInstance ?: return@LaunchedEffect
        if (appliedBasemap == activeBasemap) return@LaunchedEffect
        appliedBasemap = activeBasemap
        val styleBuilder = MapConfig.createStyleBuilder(context, activeBasemap)
        map.setStyle(styleBuilder) {
            syncMapOverlays(map)
            selectedField?.let { focusField(map, it) }
        }
    }

    // Android Runtime Location Permission Launcher for My Location (GPS)
    val locationPermissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestMultiplePermissions()
    ) { permissions ->
        val fineGranted = permissions[Manifest.permission.ACCESS_FINE_LOCATION] == true
        val coarseGranted = permissions[Manifest.permission.ACCESS_COARSE_LOCATION] == true
        if (fineGranted || coarseGranted) {
            locateAndCenterUser(context, mapLibreInstance) { marker ->
                deviceLocationMarker = marker
            }
        } else {
            Toast.makeText(context, "Location permission denied. Map remains focused on farm.", Toast.LENGTH_SHORT).show()
        }
        isLocatingDevice = false
    }

    // UI Container
    Card(
        modifier = modifier
            .fillMaxWidth()
            .height(390.dp),
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
    ) {
        Box(modifier = Modifier.fillMaxSize()) {

            // 1. REAL MAPLIBRE NATIVE MAP VIEW
            AndroidView(
                factory = {
                    mapView.apply {
                        // Prevent parent Compose LazyColumn and HorizontalPager from intercepting pinch/pan gestures
                        setOnTouchListener { v, event ->
                            when (event.actionMasked) {
                                android.view.MotionEvent.ACTION_DOWN,
                                android.view.MotionEvent.ACTION_POINTER_DOWN -> {
                                    v.parent?.requestDisallowInterceptTouchEvent(true)
                                }
                                android.view.MotionEvent.ACTION_UP,
                                android.view.MotionEvent.ACTION_CANCEL -> {
                                    if (event.pointerCount <= 1) {
                                        v.parent?.requestDisallowInterceptTouchEvent(false)
                                    }
                                }
                            }
                            false // MapLibre processes all pinch, zoom, and drag gestures
                        }

                        getMapAsync { map ->
                            mapLibreInstance = map

                            // Multi-touch gestures
                            map.uiSettings.isRotateGesturesEnabled = true
                            map.uiSettings.isTiltGesturesEnabled = true
                            map.uiSettings.isZoomGesturesEnabled = true
                            map.uiSettings.isScrollGesturesEnabled = true
                            map.uiSettings.isDoubleTapGesturesEnabled = true
                            map.uiSettings.isQuickZoomGesturesEnabled = true
                            map.uiSettings.isCompassEnabled = false
                            map.uiSettings.isAttributionEnabled = false
                            map.uiSettings.isLogoEnabled = false
                            // Cap zoom to keep Esri satellite tiles sharp without over-zoom placeholder tiles
                            map.setMaxZoomPreference(16.5)

                            // Initial view target
                            val initialTarget = LatLng(MapConfig.DEFAULT_LATITUDE, MapConfig.DEFAULT_LONGITUDE)
                            map.cameraPosition = CameraPosition.Builder()
                                .target(initialTarget)
                                .zoom(MapConfig.DEFAULT_ZOOM)
                                .build()

                            // Set initial Esri Satellite basemap
                            val styleBuilder = MapConfig.createStyleBuilder(context, activeBasemap)
                            map.setStyle(styleBuilder) {
                                syncMapOverlays(map)
                                selectedField?.let { focusField(map, it) }
                            }

                            // Interactive Map Click: Parcel Selection
                            map.addOnMapClickListener { tappedCoord ->
                                val clicked = fieldsList.firstOrNull { f ->
                                    val pts = GeospatialMath.sanitizeOpenRing(f.polygonPoints)
                                    if (pts.size >= 3) {
                                        GeospatialMath.isPointInPolygon(tappedCoord, pts) || run {
                                            val centroid = GeospatialMath.getCentroid(pts)
                                            kotlin.math.abs(centroid.latitude - tappedCoord.latitude) < 0.002 &&
                                                kotlin.math.abs(centroid.longitude - tappedCoord.longitude) < 0.002
                                        }
                                    } else false
                                }
                                if (clicked != null) {
                                    selectedField = clicked
                                    com.geopulse.app.network.UserSession.setSelectedFieldId(context, clicked.id)
                                    onFieldSelected(clicked)
                                    focusField(map, clicked)
                                    true
                                } else false
                            }
                        }
                    }
                },
                modifier = Modifier.fillMaxSize()
            )

            // 2. EMPTY STATE OVERLAY (if 0 fields registered)
            if (!isLoading && fieldsList.isEmpty()) {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(Color(0xCC09140D))
                        .padding(24.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Icon(Icons.Default.Landscape, contentDescription = null, tint = LimeAccent, modifier = Modifier.size(44.dp))
                        Text(
                            text = "No fields added yet",
                            fontWeight = FontWeight.Bold,
                            color = Color.White,
                            fontSize = 16.sp
                        )
                        Text(
                            text = "Add your farm boundary to view high-resolution satellite remote sensing.",
                            color = Color(0xFFA5D6A7),
                            fontSize = 12.sp,
                            modifier = Modifier.padding(horizontal = 16.dp),
                            textAlign = androidx.compose.ui.text.style.TextAlign.Center
                        )
                        Button(
                            onClick = onOpenFullGisMap,
                            colors = ButtonDefaults.buttonColors(containerColor = LimeAccent, contentColor = PineDark),
                            shape = RoundedCornerShape(10.dp)
                        ) {
                            Text("Draw Field Boundary", fontWeight = FontWeight.Bold, fontSize = 12.sp)
                        }
                    }
                }
            }

            // 3 & 4. UNIFIED TOP OVERLAY BAR: Farm Selector (Top-Start) + Basemap & Fullscreen (Top-End)
            Row(
                modifier = Modifier
                    .align(Alignment.TopCenter)
                    .fillMaxWidth()
                    .padding(10.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.Top
            ) {
                Box(modifier = Modifier.weight(1f)) {
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = Color(0xE60D2014),
                        border = BorderStroke(1.dp, Color(0xFF2E7D32)),
                        shadowElevation = 4.dp
                    ) {
                        Row(
                            modifier = Modifier
                                .clickable { showFieldDropdown = true }
                                .padding(horizontal = 9.dp, vertical = 6.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(5.dp)
                        ) {
                            Icon(Icons.Default.Place, contentDescription = null, tint = LimeAccent, modifier = Modifier.size(14.dp))
                            Column {
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(2.dp)) {
                                    Text(
                                        text = selectedField?.name ?: farmName,
                                        color = Color.White,
                                        fontSize = 11.5.sp,
                                        fontWeight = FontWeight.Bold,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                        modifier = Modifier.weight(1f, fill = false)
                                    )
                                    Icon(Icons.Default.ArrowDropDown, contentDescription = null, tint = LimeAccent, modifier = Modifier.size(15.dp))
                                }
                                Text(
                                    text = "${fieldsList.size} Saved Parcels",
                                    color = Color(0xFFB0BEC5),
                                    fontSize = 8.5.sp,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                        }

                        // Dropdown Menu to Switch Between Saved Fields
                        DropdownMenu(
                            expanded = showFieldDropdown,
                            onDismissRequest = { showFieldDropdown = false },
                            modifier = Modifier.background(Color(0xFF0D2014)).border(1.dp, Color(0xFF2E7D32), RoundedCornerShape(8.dp))
                        ) {
                            fieldsList.forEach { field ->
                                DropdownMenuItem(
                                    text = {
                                        Column {
                                            Text(field.name, fontWeight = FontWeight.Bold, color = if (field.id == selectedField?.id) LimeAccent else Color.White, fontSize = 13.sp)
                                            Text("${field.cropType} · ${GeospatialMath.formatAreaPair(field.areaHectares, field.areaAcres)}", color = Color(0xFFA5D6A7), fontSize = 11.sp)
                                        }
                                    },
                                    onClick = {
                                        selectedField = field
                                        com.geopulse.app.network.UserSession.setSelectedFieldId(context, field.id)
                                        onFieldSelected(field)
                                        showFieldDropdown = false
                                        mapLibreInstance?.let { focusField(it, field) }
                                    },
                                    leadingIcon = {
                                        Icon(Icons.Default.Check, contentDescription = null, tint = if (field.id == selectedField?.id) LimeAccent else Color.Transparent, modifier = Modifier.size(16.dp))
                                    }
                                )
                            }
                        }
                    }
                }

                // Basemap Switcher + Dedicated Fullscreen Button
                Row(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Surface(
                        shape = RoundedCornerShape(20.dp),
                        color = Color(0xE60D2014),
                        border = BorderStroke(1.dp, Color(0xFF2E7D32)),
                        shadowElevation = 4.dp
                    ) {
                        Row(
                            modifier = Modifier.padding(2.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            listOf(
                                BasemapType.SATELLITE to "🛰️ Sat",
                                BasemapType.HYBRID to "🛰️+🗺️",
                                BasemapType.STREETS to "🗺️ Map"
                            ).forEach { (bType, label) ->
                                val isSelected = activeBasemap == bType
                                Surface(
                                    shape = RoundedCornerShape(16.dp),
                                    color = if (isSelected) EmeraldPrimary else Color.Transparent,
                                    modifier = Modifier.clickable {
                                        activeBasemap = bType
                                        MapConfig.setSelectedBasemap(context, bType)
                                    }
                                ) {
                                    Text(
                                        text = label,
                                        fontSize = 9.5.sp,
                                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                        color = if (isSelected) Color.White else Color(0xFFB0BEC5),
                                        maxLines = 1,
                                        softWrap = false,
                                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 4.dp)
                                    )
                                }
                            }
                        }
                    }

                    MapFloatingButton(
                        icon = Icons.Default.CropFree,
                        contentDescription = "Fullscreen Map",
                        tint = LimeAccent,
                        onClick = { onOpenFullGisMap() }
                    )
                }
            }

            // 5. FLOATING MAP CONTROLS (Compact 5-button Right Column, always above bottom telemetry card)
            Column(
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .padding(top = 52.dp, end = 10.dp),
                verticalArrangement = Arrangement.spacedBy(5.dp)
            ) {
                // My Location (GPS)
                MapFloatingButton(
                    icon = Icons.Default.MyLocation,
                    contentDescription = "My Location (GPS)",
                    tint = if (deviceLocationMarker != null) EmeraldPrimary else LimeAccent,
                    onClick = {
                        isLocatingDevice = true
                        val hasFine = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
                        val hasCoarse = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
                        if (hasFine || hasCoarse) {
                            locateAndCenterUser(context, mapLibreInstance) { marker ->
                                deviceLocationMarker = marker
                            }
                            isLocatingDevice = false
                        } else {
                            locationPermissionLauncher.launch(
                                arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)
                            )
                        }
                    }
                )

                // Zoom In (+)
                MapFloatingButton(
                    icon = Icons.Default.Add,
                    contentDescription = "Zoom In",
                    onClick = {
                        mapLibreInstance?.animateCamera(CameraUpdateFactory.zoomIn(), 300)
                    }
                )

                // Zoom Out (-)
                MapFloatingButton(
                    icon = Icons.Default.Remove,
                    contentDescription = "Zoom Out",
                    onClick = {
                        mapLibreInstance?.animateCamera(CameraUpdateFactory.zoomOut(), 300)
                    }
                )

                // Reset North (Compass Bearing)
                MapFloatingButton(
                    icon = Icons.Default.Explore,
                    contentDescription = "Reset North",
                    onClick = {
                        mapLibreInstance?.animateCamera(CameraUpdateFactory.bearingTo(0.0), 400)
                    }
                )

                // Center Selected Field
                MapFloatingButton(
                    icon = Icons.Default.FilterCenterFocus,
                    contentDescription = "Fit Field Boundary",
                    tint = LimeAccent,
                    onClick = {
                        val sel = selectedField ?: fieldsList.firstOrNull()
                        val map = mapLibreInstance
                        if (sel != null && map != null) {
                            focusField(map, sel)
                        }
                    }
                )
            }

            // 6. BOTTOM FIELD TELEMETRY PANEL & ATTRIBUTION
            Column(
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .fillMaxWidth()
                    .padding(horizontal = 8.dp, vertical = 6.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                // Provider Attribution Strip
                Text(
                    text = MapConfig.ATTRIBUTION_TEXT,
                    color = Color(0xAAFFFFFF),
                    fontSize = 7.5.sp,
                    modifier = Modifier
                        .background(Color(0x99000000), RoundedCornerShape(4.dp))
                        .padding(horizontal = 6.dp, vertical = 2.dp)
                )

                // Selected Field Information Glass Card (synchronised with live Home telemetry)
                selectedField?.let { field ->
                    val matchingSat = syncedSatHealth?.takeIf { it.fieldId == field.id }
                    val matchingMoisture = syncedSoilMoisture?.takeIf { it.fieldId == field.id }
                    val effectiveNdvi = if (matchingSat != null) matchingSat.ndviValue else field.ndviValue
                    val effectiveHealth = matchingSat?.healthStatus ?: field.healthStatus
                    val effectiveMoisture = matchingMoisture?.moisturePercentage ?: field.moisturePct
                    val effectiveDate = if (matchingSat != null) {
                        if (matchingSat.ndviValue != null) matchingSat.recordedDate.takeIf { it.isNotBlank() } else null
                    } else {
                        if (field.ndviValue != null) field.latestSatelliteDate else null
                    }
                    val effectiveSource = matchingSat?.provenance?.takeIf { it.isNotBlank() }
                        ?: matchingSat?.disclaimer?.takeIf { it.isNotBlank() }
                        ?: field.dataSource
                    val hasSelfIntersection = GeospatialMath.hasSelfIntersection(field.polygonPoints)

                    Surface(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { onDetailedHealthClick(field.id) },
                        shape = RoundedCornerShape(12.dp),
                        color = Color(0xF20B1C10),
                        border = BorderStroke(1.dp, if (hasSelfIntersection) Color(0xFFFFB300) else Color(0xFF2E7D32)),
                        shadowElevation = 6.dp
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 10.dp, vertical = 7.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text(
                                        text = field.name,
                                        color = Color.White,
                                        fontSize = 13.sp,
                                        fontWeight = FontWeight.Bold,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                        modifier = Modifier.weight(1f, fill = false)
                                    )
                                    // Health Badge
                                    val hasMeasuredNdvi = effectiveNdvi != null
                                    val isStressed = effectiveHealth.contains("Stressed", ignoreCase = true)
                                    val badgeColor = when {
                                        !hasMeasuredNdvi -> Color(0xFF546E7A)
                                        isStressed -> Color(0xFFD32F2F)
                                        else -> Color(0xFF388E3C)
                                    }
                                    val badgeBorder = when {
                                        !hasMeasuredNdvi -> Color(0xFF90A4AE)
                                        isStressed -> Color(0xFFFF5252)
                                        else -> LimeAccent
                                    }
                                    val conciseBadgeHealth = effectiveHealth.substringBefore(" (").trim().ifBlank { "Canopy Screening" }
                                    Surface(
                                        shape = RoundedCornerShape(6.dp),
                                        color = badgeColor.copy(alpha = 0.25f),
                                        border = BorderStroke(0.8.dp, badgeBorder),
                                        modifier = Modifier.widthIn(max = 155.dp)
                                    ) {
                                        Text(
                                            text = effectiveNdvi?.let {
                                                "${String.format(java.util.Locale.US, "%.0f", it * 100)}% · $conciseBadgeHealth"
                                            } ?: conciseBadgeHealth,
                                            color = if (!hasMeasuredNdvi) Color(0xFFCFD8DC) else if (isStressed) Color(0xFFFF8A80) else LimeAccent,
                                            fontSize = 9.sp,
                                            fontWeight = FontWeight.Bold,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis,
                                            modifier = Modifier.padding(horizontal = 5.dp, vertical = 2.dp)
                                        )
                                    }
                                }
                                val moistureLabel = effectiveMoisture?.let {
                                    "Soil Water: ${String.format(java.util.Locale.US, "%.0f", it)}%"
                                } ?: "Check Condition below"
                                Text(
                                    text = "${field.cropType} · ${GeospatialMath.formatAreaPair(field.areaHectares, field.areaAcres)} · $moistureLabel",
                                    color = Color(0xFFA5D6A7),
                                    fontSize = 10.sp,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                                val shortSource = when {
                                    effectiveSource.contains("Copernicus", ignoreCase = true) -> "ESA Sentinel-2"
                                    effectiveSource.contains("Agro-Climatic", ignoreCase = true) -> "Climate Screening"
                                    else -> effectiveSource
                                }
                                Text(
                                    text = if (hasSelfIntersection) "⚠️ Boundary edges cross — tap Full GIS to redraw"
                                    else effectiveDate?.let { "🛰️ Pass: $it · $shortSource" }
                                        ?: "🛰️ Revisit screening · $shortSource",
                                    color = if (hasSelfIntersection) Color(0xFFFFD54F) else Color(0xFFB0BEC5),
                                    fontSize = 8.5.sp,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }

                            // Open GIS Map Direct CTA
                            Button(
                                onClick = onOpenFullGisMap,
                                colors = ButtonDefaults.buttonColors(containerColor = EmeraldPrimary, contentColor = Color.White),
                                shape = RoundedCornerShape(8.dp),
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                modifier = Modifier.height(32.dp)
                            ) {
                                Text("Full GIS >", fontSize = 10.sp, fontWeight = FontWeight.Bold, maxLines = 1, softWrap = false)
                            }
                        }
                    }
                }
            }
        }
    }
}

/**
 * Reusable Circular Map Floating Control Button
 */
@Composable
private fun MapFloatingButton(
    icon: ImageVector,
    contentDescription: String,
    tint: Color = Color.White,
    onClick: () -> Unit
) {
    Box(
        modifier = Modifier
            .size(34.dp)
            .clip(CircleShape)
            .background(Color(0xE60D2014))
            .border(1.dp, Color(0xFF2E7D32), CircleShape)
            .shadow(3.dp, CircleShape)
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = icon,
            contentDescription = contentDescription,
            tint = tint,
            modifier = Modifier.size(17.dp)
        )
    }
}

/**
 * Helper: Queries device GPS Location, creates a distinct Location Marker, and animates camera.
 * Distinguishes device location from the registered farm location.
 */
private fun locateAndCenterUser(
    context: Context,
    map: MapLibreMap?,
    onMarkerPlaced: (Marker) -> Unit
) {
    if (map == null) return
    try {
        val locationManager = context.getSystemService(Context.LOCATION_SERVICE) as? LocationManager ?: return
        var bestLocation: Location? = null

        if (ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
            bestLocation = locationManager.getLastKnownLocation(LocationManager.GPS_PROVIDER)
        }
        if (bestLocation == null && ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
            bestLocation = locationManager.getLastKnownLocation(LocationManager.NETWORK_PROVIDER)
        }

        if (bestLocation != null) {
            val userLatLng = LatLng(bestLocation.latitude, bestLocation.longitude)
            val marker = map.addMarker(
                MarkerOptions()
                    .position(userLatLng)
                    .title("📍 Your Current Device Location")
                    .snippet("Distinguished from Farm Boundary (GPS Fix)")
            )
            onMarkerPlaced(marker)
            map.animateCamera(CameraUpdateFactory.newLatLngZoom(userLatLng, 15.0), 800)
            Toast.makeText(context, "GPS Located: Centered on your current device position", Toast.LENGTH_SHORT).show()
        } else {
            // Emulated / fallback location centered near Chennai
            Toast.makeText(context, "GPS satellite lock in progress. Centering on farm parcel.", Toast.LENGTH_SHORT).show()
        }
    } catch (e: Exception) {
        Toast.makeText(context, "Location unavailable: ${e.message}", Toast.LENGTH_SHORT).show()
    }
}
