package com.geopulse.app



import android.content.Intent

import android.net.Uri
import androidx.core.content.FileProvider
import com.google.gson.GsonBuilder
import java.io.File
import java.util.Locale

import androidx.compose.ui.platform.LocalContext

import androidx.activity.ComponentActivity

import androidx.compose.animation.AnimatedVisibility

import androidx.compose.animation.core.Animatable

import androidx.compose.animation.core.FastOutSlowInEasing

import androidx.compose.animation.core.tween

import androidx.compose.animation.fadeIn

import androidx.compose.animation.fadeOut

import androidx.compose.animation.expandVertically

import androidx.compose.animation.shrinkVertically

import androidx.compose.animation.slideInVertically

import com.geopulse.app.notifications.NotificationRepository

import androidx.compose.foundation.BorderStroke

import androidx.compose.foundation.background

import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState

import androidx.compose.foundation.gestures.awaitEachGesture

import androidx.compose.foundation.gestures.awaitFirstDown

import androidx.compose.foundation.layout.*

import androidx.compose.foundation.lazy.LazyColumn

import androidx.compose.foundation.pager.PagerState

import androidx.compose.foundation.shape.CircleShape

import androidx.compose.foundation.shape.RoundedCornerShape

import androidx.compose.material.icons.Icons

import androidx.compose.material.icons.automirrored.filled.ArrowBack

import androidx.compose.material.icons.automirrored.filled.Send

import androidx.compose.material.icons.automirrored.filled.TrendingUp

import androidx.compose.material.icons.filled.*

import androidx.compose.material3.*

import androidx.compose.runtime.*

import androidx.compose.ui.Alignment

import androidx.compose.ui.Modifier

import androidx.compose.ui.draw.clip

import androidx.compose.ui.graphics.Brush

import androidx.compose.ui.graphics.Color

import androidx.compose.ui.graphics.vector.ImageVector

import androidx.compose.ui.input.pointer.pointerInput

import androidx.compose.ui.input.pointer.util.VelocityTracker

import androidx.compose.ui.platform.LocalDensity

import androidx.compose.ui.text.font.FontWeight

import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow

import androidx.compose.ui.unit.Dp

import androidx.compose.ui.unit.dp

import androidx.compose.ui.unit.sp

import com.geopulse.app.map.MapConfig

import com.geopulse.app.map.BasemapType

import com.geopulse.app.network.*

import com.geopulse.app.ui.theme.*

import kotlinx.coroutines.CoroutineScope

import kotlinx.coroutines.Job

import kotlinx.coroutines.launch

import kotlin.math.roundToInt



// Unified Professional Design Tokens
val DarkBackground = Color(0xFF101510)       // Deep forest green #101510
val DarkSurface = Color(0xFF182418)
val DarkSurfaceElevated = Color(0xFF203020)
val CardBorderColor = Color(0xFF283A28)

val ForestDark = Color(0xFF141F14)
val EmeraldPrimary = Color(0xFF2E7D32)       // Primary agricultural green #2E7D32
val LeafGreen = Color(0xFF2E7D32)
val LimeAccent = Color(0xFF4CAF50)
val GoldAccent = Color(0xFFFFB300)
val RedAccent = Color(0xFFD32F2F)
val CyanAccent = Color(0xFF0288D1)
val PineDark = Color(0xFF101510)

val TextLight = Color(0xFFFFFFFF)
val TextMuted = Color(0xFF9EAFA0)



val GradientHeroStart = Color(0xFF0D2818)

val GradientHeroMid = Color(0xFF1B4D3E)

val GradientHeroEnd = Color(0xFF09160E)



val CardGradientStart = Color(0xFF152E20)

val CardGradientEnd = Color(0xFF0E1F16)



// Compatibility Aliases

val AccentGreen = LimeAccent

val GradientGreenStart = GradientHeroStart

val GradientGreenEnd = GradientHeroMid



/**

 * High-performance glass surface modifier.

 */

@Composable
fun Modifier.glassSurface(
    cornerRadius: Dp = 16.dp,
    backgroundColor: Color = MaterialTheme.colorScheme.surface,
    borderColor: Color = MaterialTheme.colorScheme.outline
): Modifier {
    val isDark = com.geopulse.app.ui.theme.ThemePreferences.isDarkTheme
    val sheenBrush = Brush.verticalGradient(
        colors = listOf(
            if (isDark) Color(0x1866BB6A) else Color(0x0D2E7D32),
            backgroundColor
        )
    )
    return this
        .clip(RoundedCornerShape(cornerRadius))
        .background(backgroundColor)
        .background(sheenBrush)
        .border(BorderStroke(1.dp, borderColor), RoundedCornerShape(cornerRadius))
}



@Composable
fun GeoTopBar(
    title: String,
    subtitle: String? = null,
    onBackClick: (() -> Unit)? = null,
    onActionClick: (() -> Unit)? = null,
    actionIcon: ImageVector = Icons.Default.Notifications
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.background,
        shadowElevation = 2.dp
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(
                        start = if (onBackClick != null) 4.dp else 16.dp,
                        end = if (onActionClick != null) 4.dp else 16.dp,
                        top = 10.dp,
                        bottom = 10.dp
                    ),
                verticalAlignment = Alignment.CenterVertically
            ) {
                if (onBackClick != null) {
                    IconButton(onClick = onBackClick) {
                        Icon(
                            Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = com.geopulse.app.util.GeoLanguageManager.t("Back", "பின்செல்"),
                            tint = MaterialTheme.colorScheme.onBackground
                        )
                    }
                }

                Column(
                    modifier = Modifier
                        .weight(1f)
                        .padding(horizontal = 4.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    Text(
                        text = title,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onBackground,
                        fontSize = 17.sp,
                        lineHeight = 22.sp
                    )
                    if (!subtitle.isNullOrBlank()) {
                        Text(
                            text = subtitle,
                            fontSize = 12.sp,
                            lineHeight = 16.sp,
                            color = MaterialTheme.colorScheme.onBackground.copy(alpha = 0.68f)
                        )
                    }
                }

                if (onActionClick != null) {
                    IconButton(onClick = onActionClick) {
                        Icon(
                            actionIcon,
                            contentDescription = com.geopulse.app.util.GeoLanguageManager.t("Action", "செயல்"),
                            tint = MaterialTheme.colorScheme.onBackground
                        )
                    }
                }
            }
            HorizontalDivider(
                thickness = 1.dp,
                color = MaterialTheme.colorScheme.outline.copy(alpha = 0.35f)
            )
        }
    }
}

@Composable
fun MetricChip(label: String, value: String, modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(12.dp),
        color = MaterialTheme.colorScheme.surfaceVariant,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
    ) {
        Column(modifier = Modifier.padding(horizontal = 8.dp, vertical = 10.dp)) {
            Text(
                text = label,
                fontSize = 10.sp,
                lineHeight = 13.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2
            )
            Spacer(modifier = Modifier.height(3.dp))
            val fontSize = when {
                value.length >= 13 -> 9.5.sp
                value.length >= 11 -> 10.5.sp
                value.length > 8 -> 11.5.sp
                else -> 13.sp
            }
            Text(
                text = value,
                fontSize = fontSize,
                lineHeight = 14.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onSurface,
                maxLines = 2
            )
        }
    }
}



/**

 * Compatibility bridge for legacy Screen 8, 9, 10 callers.

 * Forwards directly to Screen7Activity with the corresponding TARGET_TAB.

 */

@Composable

fun GeoBottomBar(currentScreen: Int, activity: ComponentActivity) {

    val targetTab = when (currentScreen) {

        8 -> 1

        9 -> 2

        10 -> 3

        else -> 0

    }

    LaunchedEffect(currentScreen) {

        val intent = Intent(activity, Screen7Activity::class.java).apply {

            putExtra("TARGET_TAB", targetTab)

            flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP

        }

        activity.startActivity(intent)

        activity.finish()

    }

}



/**

 * Calculates the destination page index from gesture dynamics:

 * - Dragging left (totalDragPx < 0) advances towards next pages.

 * - Dragging right (totalDragPx > 0) advances towards previous pages.

 * - Deliberate fast flick (|velocityX| > flickThreshold) advances in flick direction.

 * - Settles smoothly to nearest destination if drag meets distance threshold (> 35% item width).

 * - Bounds strictly clamped to [minPage, maxPage]; zero wrap-around.

 */

fun calculateDragTargetPage(

    startPage: Int,

    totalDragPx: Float,

    itemWidthPx: Float,

    velocityX: Float,

    flickThreshold: Float = 450f,

    minPage: Int = 0,

    maxPage: Int = 3

): Int {

    return when {

        velocityX < -flickThreshold -> (startPage + 1).coerceAtMost(maxPage)

        velocityX > flickThreshold -> (startPage - 1).coerceAtLeast(minPage)

        else -> {

            val deltaPages = -totalDragPx / itemWidthPx

            (startPage + deltaPages).roundToInt().coerceIn(minPage, maxPage)

        }

    }

}



/**

 * Responsive Draggable & Tappable Bottom Navigation Dock.

 * - The entire dock is a horizontal drag surface allowing physical scrubbing between destinations.

 * - Also supports direct tap-to-select: tapping an icon animates immediately to that destination.

 * - Responsive: Constrained to a max width of 500dp and centered on tablets, full width on phones.

 * - While dragging, the indicator tracks the finger continuously in real-time.

 * - Screen content transitions in real-time sync with the pointer.

 * - Release settles smoothly with tween (280ms) and handles velocity flicks (> 450 px/s).

 */

@Composable

fun DraggableBottomDock(

    pagerState: PagerState,

    coroutineScope: CoroutineScope

) {

    val totalTabs = 4

    val isTamil = com.geopulse.app.util.GeoLanguageManager.isTamil
    val tabs = remember(isTamil) {
        if (isTamil) listOf("மேலோட்டம்", "வரைபடம்", "பணிகள்", "அமைப்புகள்")
        else listOf("Home", "Fields", "Activity", "Profile")
    }

    val icons = remember {

        listOf(

            Icons.Default.Eco,

            Icons.Default.Landscape,

            Icons.Default.Assessment,

            Icons.Default.Person

        )

    }



    // Continuous fractional indicator position in range [0f, 3f]

    val indicatorFraction = remember { Animatable(pagerState.currentPage.toFloat()) }

    var isDragging by remember { mutableStateOf(false) }



    // Sync indicator position with pager when not actively dragging

    LaunchedEffect(pagerState.currentPage, pagerState.currentPageOffsetFraction) {

        if (!isDragging) {

            val target = (pagerState.currentPage + pagerState.currentPageOffsetFraction).coerceIn(0f, 3f)

            indicatorFraction.snapTo(target)

        }

    }



    BoxWithConstraints(
        modifier = Modifier
            .fillMaxWidth()
            .navigationBarsPadding()
            .padding(horizontal = 10.dp, vertical = 10.dp),
        contentAlignment = Alignment.Center
    ) {
        val density = LocalDensity.current
        val maxDockWidth = 500.dp
        val dockWidth = if (maxWidth > maxDockWidth) maxDockWidth else maxWidth
        val isCompactDock = dockWidth < 360.dp
        val itemWidth = dockWidth / totalTabs
        val itemWidthPx = with(density) { itemWidth.toPx() }

        Surface(
            modifier = Modifier
                .width(dockWidth)
                .height(64.dp)

                .pointerInput(pagerState) {

                    val velocityTracker = VelocityTracker()

                    var dragJob: Job? = null



                    awaitEachGesture {

                        val down = awaitFirstDown(requireUnconsumed = false)

                        velocityTracker.resetTracking()

                        velocityTracker.addPosition(down.uptimeMillis, down.position)



                        var totalDragPx = 0f

                        var dragStarted = false

                        val startPage = pagerState.currentPage.toFloat()



                        while (true) {

                            val event = awaitPointerEvent()

                            val change = event.changes.firstOrNull { it.id == down.id } ?: break



                            if (!change.pressed) {

                                // Pointer Up

                                if (!dragStarted) {

                                    // Tapped on tab without dragging: navigate immediately to tapped destination

                                    val tappedIndex = (down.position.x / itemWidthPx).toInt().coerceIn(0, totalTabs - 1)

                                    coroutineScope.launch {

                                        launch {

                                            indicatorFraction.animateTo(

                                                targetValue = tappedIndex.toFloat(),

                                                animationSpec = tween(durationMillis = 280, easing = FastOutSlowInEasing)

                                            )

                                        }

                                        launch {

                                            pagerState.animateScrollToPage(

                                                page = tappedIndex,

                                                animationSpec = tween(durationMillis = 280, easing = FastOutSlowInEasing)

                                            )

                                        }

                                    }

                                } else {

                                    // Drag gesture ended: calculate target page using distance & flick velocity

                                    val velocityX = velocityTracker.calculateVelocity().x

                                    val targetPage = calculateDragTargetPage(

                                        startPage = startPage.toInt(),

                                        totalDragPx = totalDragPx,

                                        itemWidthPx = itemWidthPx,

                                        velocityX = velocityX

                                    )



                                    dragJob?.cancel()

                                    coroutineScope.launch {

                                        launch {

                                            indicatorFraction.animateTo(

                                                targetValue = targetPage.toFloat(),

                                                animationSpec = tween(durationMillis = 280, easing = FastOutSlowInEasing)

                                            )

                                        }

                                        launch {

                                            pagerState.animateScrollToPage(

                                                page = targetPage,

                                                animationSpec = tween(durationMillis = 280, easing = FastOutSlowInEasing)

                                            )

                                        }

                                        isDragging = false

                                    }

                                }

                                break

                            }



                            val deltaX = change.position.x - change.previousPosition.x

                            totalDragPx += deltaX

                            velocityTracker.addPosition(change.uptimeMillis, change.position)



                            if (!dragStarted && kotlin.math.abs(totalDragPx) > 10f) {

                                dragStarted = true

                                isDragging = true

                            }



                            if (dragStarted) {

                                change.consume()

                                val targetFraction = (startPage - (totalDragPx / itemWidthPx)).coerceIn(0f, 3f)



                                dragJob?.cancel()

                                dragJob = coroutineScope.launch {

                                    indicatorFraction.snapTo(targetFraction)

                                    val page = targetFraction.roundToInt().coerceIn(0, 3)

                                    val pageOffset = (targetFraction - page).coerceIn(-0.5f, 0.5f)

                                    pagerState.scrollToPage(page, pageOffset)

                                }

                            }

                        }

                    }

                },

            shape = RoundedCornerShape(31.dp),
            color = if (ThemePreferences.isDarkTheme) Color(0xFA101510) else MaterialTheme.colorScheme.surface,
            shadowElevation = 4.dp,
            border = BorderStroke(1.dp, if (ThemePreferences.isDarkTheme) Color(0xFF283A28) else MaterialTheme.colorScheme.outline)

        ) {

            Box(modifier = Modifier.fillMaxSize()) {

                // Sliding indicator pill following finger continuously

                val pillWidth = itemWidth - 8.dp

                val indicatorOffsetDp = (itemWidth * indicatorFraction.value) + 4.dp



                Box(

                    modifier = Modifier

                        .offset(x = indicatorOffsetDp)

                        .padding(vertical = 6.dp)

                        .width(pillWidth)

                        .fillMaxHeight()

                        .clip(RoundedCornerShape(25.dp))

                        .background(

                            Brush.linearGradient(

                                listOf(EmeraldPrimary, LeafGreen)

                            )

                        )

                        .border(1.dp, LimeAccent.copy(alpha = 0.5f), RoundedCornerShape(25.dp))

                )



                // 4 Interactive Destination Slots

                Row(

                    modifier = Modifier

                        .fillMaxSize()

                        .padding(horizontal = 4.dp),

                    horizontalArrangement = Arrangement.SpaceAround,

                    verticalAlignment = Alignment.CenterVertically

                ) {

                    tabs.forEachIndexed { index, label ->

                        val isCurrent = (indicatorFraction.value.roundToInt() == index)

                        val unselectedTint = if (ThemePreferences.isDarkTheme) Color(0xFF9EAFA0) else MaterialTheme.colorScheme.onSurfaceVariant

                        val textColor = if (isCurrent) Color.White else unselectedTint

                        val iconTint = if (isCurrent) Color.White else unselectedTint



                        Box(
                            modifier = Modifier
                                .weight(1f)
                                .fillMaxHeight()
                                .padding(horizontal = 2.dp),
                            contentAlignment = Alignment.Center
                        ) {
                            Column(
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.Center
                            ) {
                                Icon(
                                    imageVector = icons[index],
                                    contentDescription = label,
                                    tint = iconTint,
                                    modifier = Modifier.size(20.dp)
                                )
                                Spacer(modifier = Modifier.height(2.dp))
                                val labelFontSize = when {
                                    isTamil && isCompactDock -> 8.5.sp
                                    isTamil -> 9.5.sp
                                    isCompactDock -> 10.sp
                                    else -> 10.5.sp
                                }
                                Text(
                                    text = label,
                                    fontSize = labelFontSize,
                                    fontWeight = if (isCurrent) FontWeight.Bold else FontWeight.Medium,
                                    color = textColor,
                                    maxLines = 1,
                                    softWrap = false,
                                    overflow = TextOverflow.Ellipsis,
                                    textAlign = TextAlign.Center
                                )
                            }
                        }

                    }

                }

            }

        }

    }

}



// -------------------------------------------------------------------------

// 20 Practical Satellite & Layperson Farming Modules (Screens 11 through 30)

// -------------------------------------------------------------------------

@Composable
fun ExpandableScientificDetails(
    title: String? = null,
    content: @Composable () -> Unit
) {
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
    val resolvedTitle = title ?: if (isTa) {
        "இந்தப் பரிந்துரை ஏன்? / அறிவியல் விவரம்"
    } else {
        "How was this advice calculated?"
    }
    var expanded by remember { mutableStateOf(false) }

    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.3f))
    ) {
        Column(modifier = Modifier.padding(12.dp)) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { expanded = !expanded }
                    .padding(vertical = 2.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    modifier = Modifier.weight(1f)
                ) {
                    Icon(
                        imageVector = Icons.Default.Science,
                        contentDescription = null,
                        tint = LimeAccent,
                        modifier = Modifier.size(16.dp)
                    )
                    Text(
                        text = resolvedTitle,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = LimeAccent
                    )
                }
                Icon(
                    imageVector = if (expanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                    contentDescription = if (expanded) "Collapse" else "Expand",
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.size(18.dp)
                )
            }

            AnimatedVisibility(
                visible = expanded,
                enter = fadeIn() + expandVertically(),
                exit = fadeOut() + shrinkVertically()
            ) {
                Column(modifier = Modifier.padding(top = 8.dp)) {
                    HorizontalDivider(
                        color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f),
                        modifier = Modifier.padding(bottom = 8.dp)
                    )
                    content()
                }
            }
        }
    }
}



@Composable
fun EmptyFieldStateCard(
    title: String,
    message: String,
    actionLabel: String = "Register First Field",
    onActionClick: () -> Unit
) {
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
    val displayTitle = if (isTa && (title.contains("No Field", true) || title.contains("No registered", true))) "வயல்கள் எதுவும் பதிவு செய்யப்படவில்லை" else title
    val displayMessage = if (isTa && message.contains("No registered", true))
        "பதிவுசெய்த விவசாய நிலங்கள் எதுவும் இல்லை. செயற்கைக்கோள் பயிர் நலம் மற்றும் பாசன ஆலோசனைகளைப் பெற உங்கள் வயல் எல்லையை வரைபடத்தில் வரைக."
    else message
    val displayAction = if (isTa && actionLabel == "Register First Field") "முதல் வயலை பதிவு செய்" else actionLabel

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .glassSurface(cornerRadius = 16.dp),
        colors = CardDefaults.cardColors(containerColor = Color.Transparent)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Surface(
                shape = CircleShape,
                color = LimeAccent.copy(alpha = 0.15f),
                border = BorderStroke(1.dp, LimeAccent.copy(alpha = 0.3f)),
                modifier = Modifier.size(52.dp)
            ) {
                Box(contentAlignment = Alignment.Center) {
                    Icon(
                        imageVector = Icons.Default.Place,
                        contentDescription = "No Field",
                        tint = LimeAccent,
                        modifier = Modifier.size(26.dp)
                    )
                }
            }

            Text(
                text = displayTitle,
                fontWeight = FontWeight.Bold,
                fontSize = 16.sp,
                color = MaterialTheme.colorScheme.onSurface,
                textAlign = TextAlign.Center
            )

            Text(
                text = displayMessage,
                fontSize = 12.5.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
                lineHeight = 18.sp
            )

            Button(
                onClick = onActionClick,
                colors = ButtonDefaults.buttonColors(containerColor = LeafGreen, contentColor = Color.White),
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.height(48.dp),
                contentPadding = PaddingValues(horizontal = 20.dp, vertical = 10.dp)
            ) {
                Icon(
                    imageVector = Icons.Default.Add,
                    contentDescription = null,
                    tint = Color.White,
                    modifier = Modifier.size(18.dp)
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = displayAction,
                    fontWeight = FontWeight.Bold,
                    fontSize = 14.sp,
                    color = Color.White
                )
            }
        }
    }
}

@Composable
fun FieldSelectorHeader(
    fields: List<FieldDto>,
    selectedField: FieldDto,
    onFieldSelected: (FieldDto) -> Unit
) {
    var expanded by remember { mutableStateOf(false) }

    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(10.dp),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.7f),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.weight(1f)
            ) {
                Icon(
                    imageVector = Icons.Default.Place,
                    contentDescription = "Active Field",
                    tint = LimeAccent,
                    modifier = Modifier.size(16.dp)
                )
                Spacer(modifier = Modifier.width(8.dp))
                Column {
                    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
                    val cropName = when (selectedField.cropType.lowercase()) {
                        "paddy (rice)", "rice", "paddy" -> if (isTa) "நெல்" else selectedField.cropType
                        "cotton" -> if (isTa) "பருத்தி" else selectedField.cropType
                        "maize (corn)", "maize", "corn" -> if (isTa) "மக்காச்சோளம்" else selectedField.cropType
                        "groundnut" -> if (isTa) "நிலக்கடலை" else selectedField.cropType
                        "sugarcane" -> if (isTa) "கரும்பு" else selectedField.cropType
                        else -> selectedField.cropType
                    }
                    Text(
                        text = if (isTa) "செயலில் உள்ள வயல்: ${selectedField.name}" else "Active Field: ${selectedField.name}",
                        fontWeight = FontWeight.Bold,
                        fontSize = 12.5.sp,
                        color = MaterialTheme.colorScheme.onSurface
                    )
                    val ha = com.geopulse.app.map.GeospatialMath.formatHectares(selectedField.areaAcres / 2.47105)
                    Text(
                        text = "$ha · $cropName",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            if (fields.size > 1) {
                Box {
                    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
                    Surface(
                        shape = RoundedCornerShape(6.dp),
                        color = EmeraldPrimary.copy(alpha = 0.2f),
                        border = BorderStroke(1.dp, EmeraldPrimary.copy(alpha = 0.4f)),
                        modifier = Modifier.clickable { expanded = true }
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = if (isTa) "மாற்று ▾" else "Switch ▾",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = LimeAccent
                            )
                        }
                    }

                    DropdownMenu(
                        expanded = expanded,
                        onDismissRequest = { expanded = false },
                        modifier = Modifier
                            .background(Color(0xFF0D2014))
                            .border(1.dp, Color(0xFF2E7D32), RoundedCornerShape(8.dp))
                    ) {
                        fields.forEach { field ->
                            DropdownMenuItem(
                                text = {
                                    Column {
                                        Text(
                                            field.name,
                                            fontWeight = FontWeight.Bold,
                                            color = if (field.id == selectedField.id) LimeAccent else Color.White,
                                            fontSize = 13.sp
                                        )
                                        val fHa = com.geopulse.app.map.GeospatialMath.formatHectares(field.areaAcres / 2.47105)
                                        Text(
                                            "$fHa · ${field.cropType}",
                                            color = Color(0xFFA5D6A7),
                                            fontSize = 11.sp
                                        )
                                    }
                                },
                                onClick = {
                                    expanded = false
                                    onFieldSelected(field)
                                },
                                leadingIcon = {
                                    Icon(
                                        Icons.Default.Check,
                                        contentDescription = null,
                                        tint = if (field.id == selectedField.id) LimeAccent else Color.Transparent,
                                        modifier = Modifier.size(16.dp)
                                    )
                                }
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun VegetationHealthModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var satRecord by remember { mutableStateOf<SatelliteRecordDto?>(null) }
    var isLoadingFields by remember { mutableStateOf(true) }
    var isLoadingTelemetry by remember { mutableStateOf(false) }
    var isError by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (e: Exception) {
            isError = true
        } finally {
            isLoadingFields = false
        }
    }

    LaunchedEffect(selectedField?.id) {
        val field = selectedField
        if (field != null) {
            isLoadingTelemetry = true
            try {
                satRecord = repo.getSatelliteHealth(field.id)
            } catch (e: Exception) {
                isError = true
            } finally {
                isLoadingTelemetry = false
            }
        } else {
            satRecord = null
        }
    }

    if (isLoadingFields) {
        Card(
            modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(modifier = Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
            }
        }
    } else if (fields.isEmpty() || selectedField == null) {
        EmptyFieldStateCard(
            title = "Crop Health Check",
            message = "No farm fields added yet. Draw your field border on the map to start tracking crop health.",
            onActionClick = {
                context.startActivity(Intent(context, Screen7Activity::class.java))
            }
        )
    } else {
        val activeField = selectedField!!
        val record = satRecord
        val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
        val satUi = remember(record, isTa) {
            com.geopulse.app.util.SecondaryScreenHelper.evaluateSatelliteVigorUi(
                ndviValue = record?.ndviValue,
                dataType = record?.dataType,
                recordedDate = record?.recordedDate,
                laymanAdvice = record?.laymanAdvice,
                disclaimer = record?.disclaimer,
                isTamil = isTa
            )
        }
        val hasMeasuredNdvi = satUi.hasMeasuredNdvi

        Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
            Column(modifier = Modifier.padding(18.dp)) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = activeField,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )

                Spacer(modifier = Modifier.height(14.dp))

                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                        Text(if (isTa) "பயிர் நலம் மற்றும் வளர்ச்சி நிலை" else "Crop Health & Vigor", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
                        Text(if (isTa) "கோப்பர்நிகஸ் சென்டினல்-2 (10மீ ஆப்டிகல் பட்டைகள்)" else "Copernicus Sentinel-2 (MSI 10m Optical Bands)", fontSize = 11.5.sp, color = MaterialTheme.colorScheme.primary, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    }
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = MaterialTheme.colorScheme.primaryContainer,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                    ) {
                        val badgeLabel = when {
                            isLoadingTelemetry -> if (isTa) "இணைக்கிறது" else "SYNCING"
                            hasMeasuredNdvi -> if (isTa) "அளவிடப்பட்ட பார்வை" else "MEASURED PASS"
                            record?.dataType.equals("HISTORICAL_ARCHIVE", ignoreCase = true) -> if (isTa) "கடந்த பார்வை" else "HISTORICAL PASS"
                            else -> if (isTa) "பயிர் நிலை மதிப்பீடு" else "CANOPY SCREENING"
                        }
                        Text(
                            text = badgeLabel,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.primary,
                            maxLines = 1,
                            softWrap = false,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                        )
                    }
                }

                Spacer(modifier = Modifier.height(8.dp))
                Text(
                    text = if (isTa) "கண்காணிப்பு தேதி: ${satUi.observationDateDisplay} (சென்டினல்-2 செயற்கைக்கோள் சுழற்சி பார்வை; நேரடி ஒளிபரப்பு அல்ல)"
                           else "Observation Date: ${satUi.observationDateDisplay} (Periodic Sentinel-2 orbital revisit; not a continuous live feed)",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                Spacer(modifier = Modifier.height(14.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = if (isTa) "பயிர் பசுமை குறியீடு (NDVI)" else "Canopy Greenness Level",
                        color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.8f),
                        fontSize = 13.sp,
                        modifier = Modifier.weight(1f).padding(end = 8.dp)
                    )
                    if (hasMeasuredNdvi && satUi.vigorPercent != null) {
                        val statusColor = when {
                            satUi.vigorFraction >= 0.70f -> LimeAccent
                            satUi.vigorFraction >= 0.40f -> GoldAccent
                            else -> RedAccent
                        }
                        Text(
                            text = "${satUi.vigorPercent}% · ${satUi.statusText}",
                            fontWeight = FontWeight.Bold,
                            color = statusColor,
                            fontSize = 13.5.sp
                        )
                    } else {
                        Text(
                            text = if (isTa) "வானிலை & வளர்ச்சி மதிப்பீடு" else "Canopy Stress Screening",
                            fontWeight = FontWeight.Bold,
                            color = GoldAccent,
                            fontSize = 13.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(8.dp))
                // Non-interactive canopy vigor meter (measured telemetry cannot be manually altered)
                val barColor = when {
                    !hasMeasuredNdvi -> MaterialTheme.colorScheme.outline
                    satUi.vigorFraction >= 0.70f -> LimeAccent
                    satUi.vigorFraction >= 0.40f -> GoldAccent
                    else -> RedAccent
                }
                LinearProgressIndicator(
                    progress = { satUi.vigorFraction },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(10.dp)
                        .clip(RoundedCornerShape(6.dp)),
                    color = barColor,
                    trackColor = MaterialTheme.colorScheme.surfaceVariant
                )

                Spacer(modifier = Modifier.height(12.dp))
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(if (isTa) "உழவர் பரிந்துரை" else "Farmer Recommendation", fontWeight = FontWeight.Bold, fontSize = 13.sp, color = LimeAccent)
                        Spacer(modifier = Modifier.height(2.dp))
                        Text(
                            text = satUi.adviceText,
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurface,
                            lineHeight = 17.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(10.dp))
                // Satellite Freshness & Observation Notice (Never described as live feed)
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp),
                    color = MaterialTheme.colorScheme.surface.copy(alpha = 0.5f),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.3f))
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 10.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(Icons.Default.Info, contentDescription = "Observation Notice", tint = GoldAccent, modifier = Modifier.size(16.dp))
                        Spacer(modifier = Modifier.width(6.dp))
                        Text(
                            text = satUi.freshnessNotice,
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.75f)
                        )
                    }
                }

                Spacer(modifier = Modifier.height(12.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    MetricChip(if (isTa) "பயிர் வளர்ச்சி" else "Canopy Vigor", satUi.ndviChipValue, Modifier.weight(1f))
                    MetricChip(if (isTa) "கண்காணிப்பு" else "Observation", satUi.observationDateDisplay, Modifier.weight(1f))
                    MetricChip(
                        if (isTa) "நிலை" else "Data Mode",
                        if (hasMeasuredNdvi) (if (isTa) "செயற்கைக்கோள்" else "Sentinel-2") else (if (isTa) "மதிப்பீடு" else "Screening"),
                        Modifier.weight(1f)
                    )
                }
            }
        }
    }
}

@Composable
fun SoilMoistureModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var soilMoistureData by remember { mutableStateOf<SoilMoistureDto?>(null) }
    var selectedDepth by remember { mutableStateOf("0-15 cm (Topsoil)") }
    var isLoadingFields by remember { mutableStateOf(true) }
    var isLoadingTelemetry by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (_: Exception) {
        } finally {
            isLoadingFields = false
        }
    }

    LaunchedEffect(selectedField?.id) {
        val field = selectedField
        if (field != null) {
            isLoadingTelemetry = true
            try {
                soilMoistureData = repo.getSatelliteMoisture(field.id)
            } catch (_: Exception) {
            } finally {
                isLoadingTelemetry = false
            }
        } else {
            soilMoistureData = null
        }
    }

    if (isLoadingFields) {
        Card(
            modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(modifier = Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
            }
        }
    } else if (fields.isEmpty() || selectedField == null) {
        EmptyFieldStateCard(
            title = "Crop Water Status & Soil Moisture",
            message = "No registered agricultural fields found. Draw or trace your parcel boundary on the GIS Map to assess topsoil moisture and root-zone water balance.",
            onActionClick = {
                context.startActivity(Intent(context, Screen7Activity::class.java))
            }
        )
    } else {
        val activeField = selectedField!!
        val sm = soilMoistureData
        // Surface all resolved moisture tiers (live probe -> farmer note -> FAO-56 -> NDMI proxy -> regional soil heuristic)
        val moistureVal = sm?.moisturePercentage
        val isLowConfHeuristic = (sm?.fallbackLevel ?: 1) >= 4
        val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil

        Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
            Column(modifier = Modifier.padding(18.dp)) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = activeField,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )

                Spacer(modifier = Modifier.height(14.dp))

                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                        Text(if (isTa) "பயிர் நீர் நிலை மற்றும் மண் ஈரப்பதம்" else "Crop Water Status & Soil Moisture", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
                        Text(if (isTa) "இலைப்பரப்பு NDMI & மண் நீர் சமநிலை மதிப்பீடு" else "Canopy Moisture Proxy & Soil Balance Estimate", fontSize = 11.5.sp, color = CyanAccent, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    }
                    val badgeIsDeficit = moistureVal != null && moistureVal < 40.0
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = if (badgeIsDeficit) RedAccent.copy(alpha = 0.15f) else MaterialTheme.colorScheme.primaryContainer,
                        border = BorderStroke(1.dp, if (badgeIsDeficit) RedAccent.copy(alpha = 0.5f) else MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                    ) {
                        val badgeText = when {
                            isLoadingTelemetry -> if (isTa) "இணைக்கிறது" else "SYNCING"
                            moistureVal == null -> if (isTa) "மண் மதிப்பீடு" else "ESTIMATING"
                            isLowConfHeuristic -> if (isTa) "மாதிரி மதிப்பீடு" else "EST. PROVISIONAL"
                            moistureVal < 40.0 -> if (isTa) "பற்றாக்குறை" else "DEFICIT"
                            else -> if (isTa) "போதுமானது" else "ADEQUATE"
                        }
                        Text(
                            text = badgeText,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = if (badgeIsDeficit) RedAccent else MaterialTheme.colorScheme.primary,
                            maxLines = 1,
                            softWrap = false,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                        )
                    }
                }

                val obsDate = sm?.recordedAt?.take(10)?.takeIf { it.isNotBlank() } ?: (if (isTa) "இன்று (NWP)" else "Today (NWP)")
                val dataSourceLabel = sm?.dataSource?.takeIf { it.isNotBlank() } ?: "Open-Meteo NWP Root-Zone Model"
                val infoBadge = sm?.informationType?.takeIf { it.isNotBlank() }?.let { " · $it (${sm.confidence ?: "EST"})" } ?: ""
                Spacer(modifier = Modifier.height(8.dp))
                Text(
                    text = if (isTa) "மாதிரி ஆதாரம்: $dataSourceLabel ($obsDate)$infoBadge" else "Model Source: $dataSourceLabel ($obsDate)$infoBadge",
                    fontSize = 12.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                Spacer(modifier = Modifier.height(14.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    val depths = if (isTa) listOf("0-15 செமீ (மேல்மண்)", "15-40 செமீ (வேர்ப்பகுதி)") else listOf("0-15 cm (Topsoil)", "15-40 cm (Root Zone)")
                    depths.forEach { depth ->
                        FilterChip(
                            selected = selectedDepth == depth || (isTa && depth.startsWith("0-15") && selectedDepth.startsWith("0-15")),
                            onClick = { selectedDepth = depth },
                            label = { Text(depth, fontSize = 12.sp) }
                        )
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))
                // Consolidated Farmer Action Guide
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(modifier = Modifier.padding(14.dp)) {
                        Text(if (isTa) "உழவர் பரிந்துரை" else "Farmer Recommendation", fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = LimeAccent)
                        Spacer(modifier = Modifier.height(4.dp))
                        val localizedAdvice = when {
                            isLoadingTelemetry -> if (isTa) "மண் ஈரப்பதம் புதுப்பிக்கப்படுகிறது..." else "Synchronizing modelled root-zone soil moisture..."
                            moistureVal == null -> if (isTa) "வானிலை தொடர்பு இல்லாவிட்டாலும், பயிர் & மண் வகை அடிப்படையில்: விதைப்பிற்கு முன் 10 செமீ ஆழத்தில் மண்ணை நேரில் பரிசோதித்து பின்னரே பம்பு ஓட்டவும்." else "Field check active while syncing: feel topsoil 10 cm deep by hand for your ${activeField.cropType} parcel before starting irrigation."
                            moistureVal >= 50.0 -> if (isTa) "மதிப்பிடப்பட்ட வேர் மண்டல ஈரப்பதம் ${moistureVal.toInt()}% (${if (isLowConfHeuristic) "மண் வகை மதிப்பீடு — சென்சார் அல்ல" else "போதுமான அளவு"}). உடனடி பாசனம் தேவையில்லை; வரப்பைச் சரிபார்க்கவும்." else (sm?.wateringAdvice?.takeIf { it.isNotBlank() } ?: "Estimated root-zone moisture is ${moistureVal.toInt()}% (Optimal — modelled estimate, not a field sensor). No immediate irrigation required.")
                            moistureVal >= 30.0 -> if (isTa) "மதிப்பிடப்பட்ட ஈரப்பதம் ${moistureVal.toInt()}% (மிதமானது). அடுத்த 48 மணி நேரத்தில் பாசனம் திட்டமிடவும்." else (sm?.wateringAdvice?.takeIf { it.isNotBlank() } ?: "Estimated soil moisture is ${moistureVal.toInt()}% (Moderate — not a physical sensor). Plan irrigation within 48 hours.")
                            else -> if (isTa) "மதிப்பிடப்பட்ட ஈரப்பதம் ${moistureVal.toInt()}% (குறைவு). நாளை காலை 8:30 மணிக்குள் பாசனம் செய்யவும்." else (sm?.wateringAdvice?.takeIf { it.isNotBlank() } ?: "Estimated root-zone moisture is ${moistureVal.toInt()}% (Deficit). Schedule early morning irrigation.")
                        }
                        Text(
                            text = localizedAdvice,
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurface,
                            lineHeight = 17.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(10.dp))
                // Expandable Scientific & Physical Details
                ExpandableScientificDetails {
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(
                            text = if (isTa) "• வேர் மண்டல ஈரப்பதம் Open-Meteo எண் கணித மாதிரி மற்றும் நில மண் வகை (USDA AWC) மூலம் கணக்கிடப்படுகிறது."
                                   else "• Root-zone Available Water Capacity (AWC%) is modelled from Open-Meteo NWP land-surface physics and field soil hydraulics.",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.8f),
                            lineHeight = 15.sp
                        )
                        Text(
                            text = if (isTa) "• நேரடி SAR C-band ரேடார் (EOS-04) ஊடுருவல் 0-5 செமீ மேல் அடுக்குக்கு மட்டுமே உரியது; அளவுத்திருத்தப்பட்ட பின்னரே நேரடி செயற்கைக்கோள் அளவீடாகக் காட்டப்படும்."
                                   else "• Direct C-band SAR penetration (EOS-04/Sentinel-1) is limited to 0–5 cm skin layer; uncalibrated SAR soil moisture is never fabricated as field measurement.",
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.8f),
                            lineHeight = 15.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(12.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    val statusChipVal = when {
                        moistureVal == null -> if (isTa) "சரிபார்க்கவும்" else "Field Check"
                        isLowConfHeuristic -> if (isTa) "மாதிரி மதிப்பீடு" else "Estimated"
                        moistureVal >= 50.0 -> if (isTa) "போதுமானது" else "Optimal"
                        moistureVal >= 30.0 -> if (isTa) "மிதமானது" else "Moderate"
                        else -> if (isTa) "குறைவு" else "Deficit"
                    }
                    val moistureChipVal = moistureVal?.let { "~${it.toInt()}%" } ?: (if (isTa) "வயல் ஆய்வு" else "Manual Check")
                    MetricChip(if (isTa) "மண் நிலை" else "Water Status", statusChipVal, Modifier.weight(1f))
                    MetricChip(if (isTa) "மண் மதிப்பீடு" else "NWP Model", moistureChipVal, Modifier.weight(1f))
                    MetricChip(if (isTa) "புதுப்பிப்பு" else "Model Date", obsDate, Modifier.weight(1f))
                }
            }
        }
    }
}

@Composable
fun IrrigationTimingModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var irrigationData by remember { mutableStateOf<IrrigationDto?>(null) }
    var isLoadingFields by remember { mutableStateOf(true) }
    var isLoadingTelemetry by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (_: Exception) {
        } finally {
            isLoadingFields = false
        }
    }

    LaunchedEffect(selectedField?.id) {
        val field = selectedField
        if (field != null) {
            isLoadingTelemetry = true
            try {
                irrigationData = repo.getIrrigationRecommendation(field.id)
            } catch (_: Exception) {
            } finally {
                isLoadingTelemetry = false
            }
        } else {
            irrigationData = null
        }
    }

    if (isLoadingFields) {
        Card(
            modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(modifier = Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
            }
        }
    } else if (fields.isEmpty() || selectedField == null) {
        EmptyFieldStateCard(
            title = "Safe Watering & Evaporation Guide",
            message = "No registered agricultural fields found. Register your field boundary to calculate FAO-56 crop evapotranspiration water balance and precise irrigation volume in Litres.",
            onActionClick = {
                context.startActivity(Intent(context, Screen7Activity::class.java))
            }
        )
    } else {
        val activeField = selectedField!!
        val data = irrigationData
        val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil

        Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
            Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = activeField,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )

                val irrAreaHa = data?.fieldAreaHa?.takeIf { it > 0.0 } ?: (activeField.areaAcres / 2.47105)
                val irrUi = remember(data, irrAreaHa, isTa) {
                    com.geopulse.app.util.SecondaryScreenHelper.evaluateIrrigationUi(
                        recommendation = data?.irrigationRecommendation,
                        recommendationTa = data?.irrigationRecommendationTa,
                        recommendedDepthMm = data?.recommendedDepthMm,
                        totalWaterVolumeLitres = data?.totalWaterVolumeLitres,
                        fieldAreaHa = irrAreaHa,
                        dailyCropWaterDemandMm = data?.dailyCropWaterDemandMm,
                        currentMoisturePct = data?.currentMoisturePct,
                        isTamil = isTa
                    )
                }

                Column(
                    modifier = Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Column(modifier = Modifier.fillMaxWidth()) {
                        Text(if (isTa) "பாசன நேரம் மற்றும் நீர் விரய வழிகாட்டி" else "Safe Watering & Evaporation Guide", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
                        Text(if (isTa) "பயிர் நீர் சமநிலை மதிப்பீடு" else "Crop Water Balance Assessment", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (data != null) {
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (irrUi.badgePositive) EmeraldPrimary.copy(alpha = 0.25f) else RedAccent.copy(alpha = 0.25f)
                        ) {
                            Text(
                                irrUi.badgeLabel,
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
                                color = if (irrUi.badgePositive) LimeAccent else RedAccent,
                                fontWeight = FontWeight.Bold,
                                fontSize = 11.sp,
                                maxLines = 1,
                                softWrap = false,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                }

                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        if (isLoadingTelemetry && data == null) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                CircularProgressIndicator(modifier = Modifier.size(16.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.primary)
                                Text(
                                    if (isTa) "FAO-56 பாசன சமநிலை கணக்கிடப்படுகிறது..." else "Calculating FAO-56 water balance...",
                                    fontSize = 12.5.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        } else if (data == null) {
                            Text(
                                if (isTa) "தற்காலிக பாசன சோதனை வழிகாட்டி" else "Provisional Field Watering Check",
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.5.sp,
                                color = GoldAccent
                            )
                            Text(
                                if (isTa) "${activeField.cropType} வயலில் 10 செமீ ஆழத்தில் மண் உருண்டை பிடித்து ஈரப்பதம் சரிபார்க்கவும்; மண் உதிர்ந்தால் மட்டும் காலை பாசனம் செய்யவும்."
                                else "Syncing live ET0 water balance. Meanwhile check 10 cm topsoil by hand for ${activeField.cropType}: irrigate early morning only if soil crumbles dry.",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurface,
                                lineHeight = 17.sp
                            )
                        } else {
                            val timingVal = if (isTa && !data.recommendedTimingTa.isNullOrBlank()) data.recommendedTimingTa else data.recommendedTiming
                            Text(
                                text = if (isTa) "உகந்த நேரம்: $timingVal" else "Best Window: $timingVal",
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.5.sp,
                                color = LimeAccent
                            )
                            val explanationVal = if (isTa && !data.actionExplanationTa.isNullOrBlank()) data.actionExplanationTa else data.actionExplanation
                            Text(
                                text = explanationVal,
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurface,
                                lineHeight = 17.sp
                            )
                        }
                    }
                }

                // Depth in mm & Exact Volume in LITRES (guarded cleanly for adequacy and valid field area)
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = if (isTa) "பரிந்துரைக்கப்படும்\nஆழம்" else "Recommended Depth",
                                    fontSize = 11.sp,
                                    lineHeight = 14.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Spacer(modifier = Modifier.height(2.dp))
                                Text(
                                    irrUi.displayDepthMm?.let { "$it mm" } ?: (if (isTa) "சோதனைக்கு பின்" else "Field check"),
                                    fontSize = 15.5.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onSurface
                                )
                            }
                            Column(modifier = Modifier.weight(1.4f)) {
                                Text(
                                    text = if (isTa) "மொத்த நீர் அளவு" else "Total Water Volume",
                                    fontSize = 11.sp,
                                    lineHeight = 14.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Spacer(modifier = Modifier.height(2.dp))
                                Text(
                                    when {
                                        irrUi.displayVolumeLitres == null -> if (isTa) "வயல் அளவு தேவை" else "Confirm area/check"
                                        isTa -> "${String.format(java.util.Locale.US, "%,d", irrUi.displayVolumeLitres)} லிட்டர்"
                                        else -> "${String.format(java.util.Locale.US, "%,d", irrUi.displayVolumeLitres)} Litres"
                                    },
                                    fontSize = 15.5.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = LimeAccent
                                )
                            }
                        }

                        Text(
                            text = irrUi.areaCaption,
                            fontSize = 10.5.sp,
                            lineHeight = 14.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.85f)
                        )
                    }
                }

                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    MetricChip(if (isTa) "பயிர் தேவை" else "Crop Demand", irrUi.cropDemandDisplay, Modifier.weight(1f))
                    MetricChip(if (isTa) "மண் ஈரப்பதம்" else "Soil Moisture", irrUi.soilMoistureDisplay, Modifier.weight(1f))
                    MetricChip(if (isTa) "கணக்கீடு" else "Calculation", if (isTa) "நீர் சமநிலை" else "Water Balance", Modifier.weight(1f))
                }

                // Expandable Scientific Calculation Details
                ExpandableScientificDetails {
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(
                            text = irrUi.formulaNote,
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.8f),
                            lineHeight = 15.sp
                        )
                        Text(
                            text = irrUi.methodologyNote,
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.8f),
                            lineHeight = 15.sp
                        )
                    }
                }
            }
        }
    }
}



@Composable
fun WeatherSprayingModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var weather by remember { mutableStateOf<com.geopulse.app.network.WeatherDto?>(null) }
    var sprayWindow by remember { mutableStateOf<com.geopulse.app.network.SprayWindowDto?>(null) }
    var weatherHistory by remember { mutableStateOf<com.geopulse.app.network.WeatherHistoryDto?>(null) }
    var isLoadingFields by remember { mutableStateOf(true) }
    var isLoadingTelemetry by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (_: Exception) {
        } finally {
            isLoadingFields = false
        }
    }

    LaunchedEffect(selectedField?.id) {
        val field = selectedField
        isLoadingTelemetry = true
        try {
            weather = repo.getCurrentWeather(fieldId = field?.id)
            sprayWindow = repo.getSprayWindow(fieldId = field?.id)
            weatherHistory = field?.id?.let { repo.getWeatherHistory(it, 7) }
        } catch (_: Exception) {
        } finally {
            isLoadingTelemetry = false
        }
    }

    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
        Column(modifier = Modifier.padding(18.dp)) {
            if (fields.isNotEmpty() && selectedField != null) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = selectedField!!,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )
                Spacer(modifier = Modifier.height(14.dp))
            }

            Text(if (isTa) "வானிலை மற்றும் பாதுகாப்பான தெளிப்பு வழிகாட்டி" else "Weather & Safe Spraying Forecast", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
            Spacer(modifier = Modifier.height(4.dp))
            Text(if (isTa) "பாதுகாப்பான மருந்து தெளிப்பிற்கான மழை மற்றும் காற்றின் வேக முன்னறிவிப்பு." else "Hourly rainfall and wind speed forecast for safe crop spraying.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(modifier = Modifier.height(14.dp))

            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                color = MaterialTheme.colorScheme.surfaceVariant,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
            ) {
                Column(modifier = Modifier.padding(12.dp)) {
                    val isSafe = sprayWindow?.isSafeNow ?: weather?.spraySafe ?: false
                    val statusText = if (isLoadingTelemetry) {
                        if (isTa) "வானிலை தரவுகள் ஆய்வு செய்யப்படுகின்றன..." else "Checking Weather..."
                    } else if (weather != null || sprayWindow != null) {
                        if (isSafe) {
                            if (isTa) "இன்றைய நிலை: தெளிக்க உகந்த நேரம்" else "Today's Spray Status: Safe to Spray"
                        } else {
                            if (isTa) "இன்றைய நிலை: தெளிக்க பரிந்துரைக்கப்படவில்லை" else "Today's Spray Status: Spraying Not Recommended"
                        }
                    } else {
                        if (isTa) "தெளிப்பு பாதுகாப்பு எச்சரிக்கை (ஆஃப்லைன்)" else "Spray Safety Hold (Offline Wind Check)"
                    }
                    val statusColor = if (isSafe) LimeAccent else if (weather == null && sprayWindow == null) MaterialTheme.colorScheme.onSurfaceVariant else RedAccent

                    Text(statusText, fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = statusColor)
                    Spacer(modifier = Modifier.height(4.dp))
                    val adviceText = if (isLoadingTelemetry) {
                        if (isTa) "வானிலை மையத்தின் சமீபத்திய தரவு பெறப்படுகிறது..." else "Fetching latest automated weather station data..."
                    } else {
                        val backendTa = sprayWindow?.verdictTa ?: weather?.sprayAdviceTa
                        if (isTa && !backendTa.isNullOrBlank()) backendTa
                        else sprayWindow?.verdict ?: weather?.sprayAdvice ?: (if (isTa) "வானிலை தரவை பெற முடியவில்லை. இணைய இணைப்பை சரிபார்க்கவும்." else "Live meteorological data could not be retrieved. Please verify internet connection.")
                    }
                    Text(
                        adviceText,
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurface,
                        lineHeight = 17.sp
                    )

                    val conditionName = if (isTa) (weather?.conditionTextTa ?: weather?.conditionText) else weather?.conditionText
                    if (!conditionName.isNullOrBlank()) {
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(
                            text = if (isTa) "வானிலை சூழல்: $conditionName" else "Condition: $conditionName",
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(14.dp))

            val temp = weather?.temperatureC
            val apparentTemp = weather?.apparentTemperatureC
            val wind = weather?.windSpeedKmh ?: sprayWindow?.currentWindKmh
            val gusts = weather?.windGustsKmh ?: sprayWindow?.currentWindGustsKmh

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                val tempStr = if (temp != null) {
                    if (apparentTemp != null) "${temp.toInt()}°C (${apparentTemp.toInt()}°)" else "${temp.toInt()}°C"
                } else "--"
                MetricChip(if (isTa) "வெப்பநிலை (உணர்வு)" else "Temp (Feels like)", tempStr, Modifier.weight(1f))

                val windStr = if (wind != null) {
                    if (gusts != null && gusts > wind) {
                        val gustLabel = if (isTa) "காற்றுவீச்சு" else "Gusts"
                        "${wind.toInt()} km/h ($gustLabel ${gusts.toInt()})"
                    } else "${wind.toInt()} km/h"
                } else "--"
                MetricChip(if (isTa) "காற்று & காற்றுவீச்சு" else "Wind & Gusts", windStr, Modifier.weight(1f))
            }

            Spacer(modifier = Modifier.height(8.dp))

            val precip = weather?.precipitationMm
            val humidity = weather?.humidityPercent ?: sprayWindow?.currentHumidityPct
            val cloud = weather?.cloudCoverPct

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                val rainStr = if (precip != null) "${precip.toInt()} mm" else "--"
                MetricChip(if (isTa) "மழைப்பொழிவு" else "Precipitation", rainStr, Modifier.weight(1f))

                val humStr = if (humidity != null) "${humidity.toInt()}%" else "--"
                MetricChip(if (isTa) "ஈரப்பதம்" else "Humidity", humStr, Modifier.weight(1f))

                val cloudStr = if (cloud != null) "${cloud.toInt()}%" else "--"
                MetricChip(if (isTa) "மேகமூட்டம்" else "Cloud Cover", cloudStr, Modifier.weight(1f))
            }

            val hourly = weather?.hourlyForecast.orEmpty()
            if (hourly.isNotEmpty()) {
                Spacer(modifier = Modifier.height(14.dp))
                Text(
                    if (isTa) "அடுத்த 24 மணிநேரம்" else "Next 24 Hours",
                    fontWeight = FontWeight.Bold,
                    fontSize = 13.5.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(6.dp))
                Row(
                    modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    hourly.forEach { h ->
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = MaterialTheme.colorScheme.surfaceVariant,
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
                        ) {
                            Column(modifier = Modifier.padding(horizontal = 8.dp, vertical = 6.dp)) {
                                Text(
                                    h.time.substringAfter("T", h.time).take(5),
                                    fontSize = 10.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Text(
                                    h.temperatureC?.let { "${it.toInt()}°C" } ?: "--",
                                    fontSize = 12.5.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onSurface
                                )
                                Text(
                                    h.precipitationProbabilityPct?.let { "${it.toInt()}%" } ?: "--",
                                    fontSize = 9.5.sp,
                                    color = MaterialTheme.colorScheme.primary
                                )
                            }
                        }
                    }
                }
            }

            val daily = weather?.dailyForecast.orEmpty()
            if (daily.isNotEmpty()) {
                Spacer(modifier = Modifier.height(14.dp))
                Text(
                    if (isTa) "7-நாள் முன்னறிவிப்பு" else "7-Day Forecast",
                    fontWeight = FontWeight.Bold,
                    fontSize = 13.5.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(6.dp))
                daily.forEach { d ->
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            d.date.takeLast(5),
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.weight(0.9f)
                        )
                        Text(
                            if (isTa) (d.conditionTextTa ?: d.conditionText ?: "--") else (d.conditionText ?: "--"),
                            fontSize = 10.5.sp,
                            color = MaterialTheme.colorScheme.onSurface,
                            modifier = Modifier.weight(1.8f),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            "${d.tempMinC?.toInt() ?: "--"}° / ${d.tempMaxC?.toInt() ?: "--"}°",
                            fontSize = 10.5.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.weight(1.1f)
                        )
                        Text(
                            d.precipitationSumMm?.let { "${String.format(java.util.Locale.US, "%.1f", it)} mm" } ?: "--",
                            fontSize = 10.sp,
                            color = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.weight(0.7f)
                        )
                    }
                }
            }

            val historyDays = weatherHistory?.daily.orEmpty()
            if (historyDays.isNotEmpty()) {
                Spacer(modifier = Modifier.height(14.dp))
                Text(
                    if (isTa) "கடந்த 7 நாட்கள் (ERA5)" else "Past 7 Days (ERA5)",
                    fontWeight = FontWeight.Bold,
                    fontSize = 13.5.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    weatherHistory?.dataProvenance
                        ?: "ERA5 / ERA5-Land reanalysis; not an in-situ weather station measurement.",
                    fontSize = 9.5.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f),
                    lineHeight = 13.sp
                )
                Spacer(modifier = Modifier.height(6.dp))
                historyDays.forEach { d ->
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            d.date.takeLast(5),
                            fontSize = 11.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.weight(0.9f)
                        )
                        Text(
                            if (isTa) (d.conditionTextTa ?: d.conditionText ?: "--") else (d.conditionText ?: "--"),
                            fontSize = 10.5.sp,
                            color = MaterialTheme.colorScheme.onSurface,
                            modifier = Modifier.weight(1.8f),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            "${d.tempMinC?.toInt() ?: "--"}° / ${d.tempMaxC?.toInt() ?: "--"}°",
                            fontSize = 10.5.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.weight(1.1f)
                        )
                        Text(
                            d.precipitationSumMm?.let { "${String.format(java.util.Locale.US, "%.1f", it)} mm" } ?: "--",
                            fontSize = 10.sp,
                            color = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.weight(0.7f)
                        )
                    }
                }
            }

            val freshness = weather?.dataFreshnessLabel
            if (!freshness.isNullOrBlank()) {
                Spacer(modifier = Modifier.height(10.dp))
                Text(
                    text = if (isTa) "தகவல் புதுப்பிப்பு: $freshness" else "Data Freshness: $freshness",
                    fontSize = 10.5.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f)
                )
            }
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = if (isTa) "அறிவியல் குறிப்பு: Open-Meteo/ECMWF உயர்-துல்லிய எண் கணித முன்னறிவிப்பு மாதிரி (10-நாள்). களப்பணி ஆய்வுக்கருவி அல்ல."
                       else "Scientific Note: Open-Meteo/ECMWF numerical weather prediction model forecast (10-day). Not in-situ ground sensor.",
                fontSize = 9.5.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.65f),
                lineHeight = 13.sp
            )
        }
    }
}



@Composable

fun PestAdvisoryModule() {

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {

        Column(modifier = Modifier.padding(18.dp)) {

            Text("Pest & Disease Advisory Guide", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)

            Spacer(modifier = Modifier.height(4.dp))

            Text("General scouting and integrated pest management guidance. Not a field-specific risk measurement.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

            Spacer(modifier = Modifier.height(14.dp))



            Surface(

                modifier = Modifier.fillMaxWidth(),

                shape = RoundedCornerShape(12.dp),

                color = MaterialTheme.colorScheme.surfaceVariant,

                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))

            ) {

                Column(modifier = Modifier.padding(12.dp)) {

                    Text("Field scouting guidance (not a measured pest risk)", fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = GoldAccent)

                    Spacer(modifier = Modifier.height(4.dp))

                    Text(

                        "Inspect under-leaf canopy for pinholes, lesions, or insect frass. If pest pressure is confirmed, follow your local agricultural extension (KVK / TNAU) recommendation. Organic option: neem oil 5 ml per litre in early morning; avoid spraying during rain or high wind.",

                        fontSize = 12.sp,

                        color = MaterialTheme.colorScheme.onSurface,

                        lineHeight = 17.sp

                    )

                }

            }



            Spacer(modifier = Modifier.height(14.dp))

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {

                MetricChip("Source", "TNAU / ICAR", Modifier.weight(1f))

                MetricChip("Action", "Field scouting", Modifier.weight(1f))

                MetricChip("Spray check", "Weather tab", Modifier.weight(1f))

            }

        }

    }

}



@Composable
fun YieldEstimatorModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var intel by remember { mutableStateOf<FieldIntelligenceDto?>(null) }
    var satRecord by remember { mutableStateOf<SatelliteRecordDto?>(null) }
    var sowingDto by remember { mutableStateOf<SowingDto?>(null) }
    var yieldEst by remember { mutableStateOf<YieldEstimateDto?>(null) }
    var isLoadingFields by remember { mutableStateOf(true) }
    var isLoadingData by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (_: Exception) {
        } finally {
            isLoadingFields = false
        }
    }

    LaunchedEffect(selectedField?.id) {
        val field = selectedField
        if (field != null) {
            isLoadingData = true
            try {
                intel = repo.getFieldIntelligence(field.id)
                satRecord = repo.getSatelliteHealth(field.id)
                sowingDto = repo.getSowingRecommendation(field.id)
                yieldEst = repo.getYieldEstimate(field.id)
            } catch (_: Exception) {
            } finally {
                isLoadingData = false
            }
        } else {
            intel = null
            satRecord = null
            sowingDto = null
            yieldEst = null
        }
    }

    if (isLoadingFields) {
        Card(
            modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(modifier = Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
            }
        }
    } else if (fields.isEmpty() || selectedField == null) {
        EmptyFieldStateCard(
            title = if (isTa) "அறுவடை & விளைச்சல் மதிப்பீடு" else "Seasonal Harvest & Yield Outlook",
            message = if (isTa)
                "பதிவுசெய்த விவசாய நிலங்கள் எதுவும் இல்லை. விளைச்சல் மதிப்பீட்டைப் பார்க்க உங்கள் வயலை வரைபடத்தில் பதிவு செய்க."
            else
                "No registered agricultural fields found. Register a field on the GIS Map to view phenology progress and TNAU/ICAR yield benchmarks.",
            onActionClick = { context.startActivity(Intent(context, Screen7Activity::class.java)) }
        )
    } else {
        val activeField = selectedField!!
        val growthMod = intel?.modules?.cropGrowthStage
        val growthMetrics = growthMod?.metrics
        val daysToHarvest = (growthMetrics?.get("estimated_days_to_harvest") as? Number)?.toInt()
        val progressPct = (growthMetrics?.get("season_progress_pct") as? Number)?.toInt()
        val daysAfterSowing = (growthMetrics?.get("days_after_sowing") as? Number)?.toInt()
        val sowingDate = (growthMetrics?.get("sowing_date") as? String) ?: activeField.sowingDate
        val stageText = growthMod?.bilingual?.get(if (isTa) "ta" else "en")?.get("stage")?.toString()
            ?: growthMod?.bilingual?.get("en")?.get("summary")?.toString()
            ?: growthMod?.classification
        val yieldUi = com.geopulse.app.util.SecondaryScreenHelper.evaluateYieldEstimate(
            cropType = activeField.cropType,
            areaAcres = activeField.areaAcres,
            sowingDate = sowingDate,
            ndviValue = satRecord?.ndviValue,
            expectedYieldRange = sowingDto?.expectedYieldRange,
            stageLabel = stageText,
            daysToHarvest = daysToHarvest,
            progressPct = progressPct,
            isTamil = isTa,
            daysAfterSowing = daysAfterSowing
        )

        Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
            Column(modifier = Modifier.padding(18.dp)) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = activeField,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )
                Spacer(modifier = Modifier.height(14.dp))
                Text(
                    if (isTa) "அறுவடை & விளைச்சல் முன்னறிவிப்பு" else "Seasonal Harvest & Yield Outlook",
                    fontWeight = FontWeight.Bold,
                    fontSize = 16.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    if (isTa) "TNAU/ICAR பயிர் அளவுகோல் & வெப்ப வளர்ச்சி (GDD) மாதிரி (மதிப்பீடு மட்டும்)"
                    else "ESTIMATED MODEL BENCHMARK · TNAU/ICAR & thermal-time (GDD) tracking",
                    fontSize = 12.5.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(modifier = Modifier.height(14.dp))

                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(
                            text = yieldUi.headline,
                            fontWeight = FontWeight.Bold,
                            fontSize = 13.5.sp,
                            color = if (yieldUi.missingInputs.isNotEmpty()) GoldAccent else LimeAccent
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = if (isLoadingData) {
                                if (isTa) "செயற்கைக்கோள் & வளர்ச்சித் தரவு ஏற்றப்படுகிறது..." else "Syncing satellite and GDD phenology model..."
                            } else {
                                buildString {
                                    append(yieldUi.detailText)
                                    yieldEst?.let { yDto ->
                                        if (yDto.farmerMessage.isNotBlank()) {
                                            append("\n\n${yDto.farmerMessage} (${yDto.confidenceLevel})")
                                        }
                                    }
                                }
                            },
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurface,
                            lineHeight = 17.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    MetricChip(
                        if (isTa) "பரப்பளவு" else "Field Area",
                        com.geopulse.app.map.GeospatialMath.formatAcres(activeField.areaAcres),
                        Modifier.weight(1f)
                    )
                    MetricChip(
                        if (isTa) "வளர்ச்சி" else "Progress",
                        yieldUi.progressDisplay,
                        Modifier.weight(1f)
                    )
                    MetricChip(
                        if (isTa) "அறுவடைக்கு" else "Harvest In",
                        yieldUi.harvestInDisplay,
                        Modifier.weight(1f)
                    )
                }
            }
        }
    }
}



@Composable
fun FieldBoundaryModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil

    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var isLoadingFields by remember { mutableStateOf(true) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (_: Exception) {
        } finally {
            isLoadingFields = false
        }
    }

    if (isLoadingFields) {
        Card(
            modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(modifier = Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
            }
        }
    } else if (fields.isEmpty() || selectedField == null) {
        EmptyFieldStateCard(
            title = if (isTa) "வயல் எல்லை & பரப்பளவு" else "Verified Land Parcel & GPS Perimeter",
            message = if (isTa) "பதிவுசெய்யப்பட்ட வயல் எல்லைகள் எதுவும் இல்லை. பரப்பளவு மற்றும் சுற்றளவைக் கணக்கிட வரைபடத்தில் வயல் எல்லையை வரையவும்."
                     else "No registered agricultural fields found. Draw your parcel boundary in the Fields tab to calculate GPS perimeter and verified area.",
            onActionClick = {
                context.startActivity(Intent(context, Screen7Activity::class.java))
            }
        )
    } else {
        val activeField = selectedField!!
        val summary = remember(fields, activeField.id) {
            com.geopulse.app.map.FieldBoundarySummarizer.summarize(fields, activeField.id)
        }
        val haWithUnit = com.geopulse.app.map.GeospatialMath.formatHectares(summary.areaHectares)
        val acWithUnit = com.geopulse.app.map.GeospatialMath.formatAcres(summary.areaAcres)
        val haText = haWithUnit.removeSuffix(" ha")
        val acText = acWithUnit.removeSuffix(" ac")
        val perimeterText = if (summary.hasPolygonBoundary) {
            String.format(java.util.Locale.US, "%,.0f", summary.perimeterMeters)
        } else {
            null
        }

        Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
            Column(modifier = Modifier.padding(18.dp)) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = activeField,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )

                Spacer(modifier = Modifier.height(14.dp))

                Text(
                    text = if (isTa) "சரிபார்க்கப்பட்ட நில எல்லை & பரப்பளவு" else "Verified Land Parcel & GPS Perimeter",
                    fontWeight = FontWeight.Bold,
                    fontSize = 16.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = if (isTa) "பயிர்: ${activeField.cropType} · நிலை: ${activeField.status}" else "Crop: ${activeField.cropType} · Status: ${activeField.status}",
                    fontSize = 12.5.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(modifier = Modifier.height(14.dp))

                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(
                            text = if (isTa) "${activeField.name}: $haText ஹெக்டேர் ($acText ஏக்கர்)" else "${activeField.name}: $haText Hectares ($acText Acres)",
                            fontWeight = FontWeight.Bold,
                            fontSize = 13.5.sp,
                            color = LimeAccent
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        val detailsText = if (perimeterText != null) {
                            if (isTa) "சுற்றளவு: $perimeterText மீட்டர் · ${summary.vertexCount} GPS எல்லைப் புள்ளிகள் பதிவு செய்யப்பட்டுள்ளன. மையம்: ${String.format(java.util.Locale.US, "%.4f, %.4f", activeField.latitude, activeField.longitude)}."
                            else "Perimeter: $perimeterText meters · ${summary.vertexCount} GPS boundary vertices verified in GeoPulse database. Centroid: ${String.format(java.util.Locale.US, "%.4f, %.4f", activeField.latitude, activeField.longitude)}."
                        } else {
                            if (isTa) "மையப் புள்ளி மட்டும் பதிவு செய்யப்பட்டுள்ளது (${String.format(java.util.Locale.US, "%.4f, %.4f", activeField.latitude, activeField.longitude)}). சுற்றளவைப் பெற வயல் எல்லைப் பலகோணத்தை வரையவும்."
                            else "No polygon boundary saved yet (centroid: ${String.format(java.util.Locale.US, "%.4f, %.4f", activeField.latitude, activeField.longitude)}). Trace parcel vertices in the Fields tab to compute perimeter."
                        }
                        Text(
                            text = detailsText,
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurface,
                            lineHeight = 17.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    MetricChip(if (isTa) "ஹெக்டேர்" else "Hectares", "$haText ha", Modifier.weight(1f))
                    MetricChip(if (isTa) "ஏக்கர்" else "Acres", "$acText ac", Modifier.weight(1f))
                    val boundaryChip = if (summary.hasPolygonBoundary) {
                        "${summary.vertexCount} pts"
                    } else {
                        if (isTa) "புள்ளி மட்டும்" else "Centroid"
                    }
                    MetricChip(if (isTa) "எல்லை" else "Boundary", boundaryChip, Modifier.weight(1f))
                }
            }
        }
    }
}



@Composable
fun CropCalendarModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var sowingData by remember { mutableStateOf<SowingDto?>(null) }
    var isLoadingFields by remember { mutableStateOf(true) }
    var isLoadingTelemetry by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (_: Exception) {
        } finally {
            isLoadingFields = false
        }
    }

    LaunchedEffect(selectedField?.id) {
        val field = selectedField
        if (field != null) {
            isLoadingTelemetry = true
            try {
                sowingData = repo.getSowingRecommendation(field.id)
            } catch (_: Exception) {
            } finally {
                isLoadingTelemetry = false
            }
        } else {
            sowingData = null
        }
    }

    if (isLoadingFields) {
        Card(
            modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(modifier = Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
            }
        }
    } else if (fields.isEmpty() || selectedField == null) {
        EmptyFieldStateCard(
            title = "Crop Sowing Calendar & Variety Guide",
            message = "No registered agricultural fields found. Register your field boundary and acreage to receive ICAR/TNAU seed variety and sowing window recommendations.",
            onActionClick = {
                context.startActivity(Intent(context, Screen7Activity::class.java))
            }
        )
    } else {
        val activeField = selectedField!!
        val data = sowingData

        Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
            Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = activeField,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )

                Text("Crop Sowing Calendar & Variety Guide", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
                Text("Verified regional seeds and sowing windows from ICAR/TNAU Package of Practices.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                if (isLoadingTelemetry && data == null) {
                    Box(modifier = Modifier.fillMaxWidth().padding(20.dp), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(modifier = Modifier.size(22.dp), color = MaterialTheme.colorScheme.primary)
                    }
                } else if (data == null) {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                    ) {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("Regional Seed Preparation Guide (${activeField.cropType})", fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = GoldAccent)
                            Text("Syncing live variety catalog for ${activeField.cropType}. Prepare fine tilth, verify seed germination (>80%), and check local KVK-recommended variety before sowing.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurface)
                        }
                    }
                } else {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                    ) {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(
                                text = "Recommended Variety (${data.cropName}): ${data.recommendedVariety}",
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.5.sp,
                                color = LimeAccent
                            )
                            Text(
                                text = "Sowing Window: ${data.recommendedSowingWindow}",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurface,
                                lineHeight = 17.sp
                            )
                            Text(
                                text = "Soil Preparation: ${data.soilPreparationSteps}",
                                fontSize = 11.5.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }

                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                    ) {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text("Recommended Seed Rate", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text("${data.seedRatePerHaKg} kg/ha", fontSize = 15.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurface)
                                }
                                Column(modifier = Modifier.weight(1.5f)) {
                                    Text("Total Seed Required", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text(
                                        "${data.totalSeedRequiredKg} kg (${data.approxBagsNeeded})",
                                        fontSize = 15.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = LimeAccent
                                    )
                                }
                            }

                            Text(
                                text = "Planting Geometry: ${data.plantingGeometry} · Depth: ${data.sowingDepth}",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        val formattedYield = if (data.expectedYieldRange.contains("Q", ignoreCase = true)) data.expectedYieldRange else "${data.expectedYieldRange} Q/ac"
                        val formattedDuration = if (data.duration.contains("D", ignoreCase = true)) data.duration else "${data.duration} Days"
                        MetricChip("Model Benchmark", formattedYield, Modifier.weight(1f))
                        MetricChip("Duration", formattedDuration, Modifier.weight(1f))
                        MetricChip("Water Need", data.totalWaterRequirement, Modifier.weight(1f))
                    }
                }
            }
        }
    }
}



@Composable
fun FieldOperationModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var moistureData by remember { mutableStateOf<SoilMoistureDto?>(null) }
    var sprayWindow by remember { mutableStateOf<SprayWindowDto?>(null) }
    var isLoadingFields by remember { mutableStateOf(true) }
    var isLoadingOps by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (_: Exception) {
        } finally {
            isLoadingFields = false
        }
    }

    LaunchedEffect(selectedField?.id) {
        val field = selectedField
        if (field != null) {
            isLoadingOps = true
            try {
                moistureData = repo.getSatelliteMoisture(field.id)
                sprayWindow = repo.getSprayWindow(field.id)
            } catch (_: Exception) {
            } finally {
                isLoadingOps = false
            }
        } else {
            moistureData = null
            sprayWindow = null
        }
    }

    if (isLoadingFields) {
        Card(
            modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(modifier = Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
            }
        }
    } else if (fields.isEmpty() || selectedField == null) {
        EmptyFieldStateCard(
            title = if (isTa) "இயந்திரம் & வயல் பணி நேரம்" else "Machinery Timing & Soil Workability",
            message = if (isTa)
                "பதிவுசெய்த விவசாய நிலங்கள் எதுவும் இல்லை. உழவு மற்றும் இயந்திர நேர ஆலோசனைகளைப் பெற வயலைப் பதிவு செய்க."
            else
                "No registered fields found. Register your field on the GIS Map to calculate live soil workability and spraying/machinery windows.",
            onActionClick = { context.startActivity(Intent(context, Screen7Activity::class.java)) }
        )
    } else {
        val activeField = selectedField!!
        val opsUi = com.geopulse.app.util.SecondaryScreenHelper.evaluateFieldWorkability(
            cropType = activeField.cropType,
            moisturePct = moistureData?.moisturePercentage,
            isSafeNow = sprayWindow?.isSafeNow,
            windKmh = sprayWindow?.currentWindKmh,
            weatherVerdict = sprayWindow?.let { if (isTa) it.verdictTa ?: it.verdict else it.verdict },
            isTamil = isTa
        )

        Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
            Column(modifier = Modifier.padding(18.dp)) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = activeField,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )
                Spacer(modifier = Modifier.height(14.dp))
                Text(
                    if (isTa) "இயந்திரம் & மண் பணி நேரம்" else "Optimal Machinery Timing & Soil Workability",
                    fontWeight = FontWeight.Bold,
                    fontSize = 16.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    if (isTa) "மண் ஈரப்பதம் & வானிலை அடிப்படையில் உழவு, களை எடுத்தல் திட்டமிடல்." else "Schedule tilling, weeding, and tractor work from live soil moisture & weather.",
                    fontSize = 12.5.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(modifier = Modifier.height(14.dp))

                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(
                            text = if (isLoadingOps) (if (isTa) "மண் மற்றும் வானிலை சரிபார்க்கப்படுகிறது..." else "Checking live soil moisture and weather...") else opsUi.statusHeadline,
                            fontWeight = FontWeight.Bold,
                            fontSize = 13.5.sp,
                            color = when (opsUi.statusTier) {
                                "UNAVAILABLE" -> MaterialTheme.colorScheme.onSurfaceVariant
                                "CAUTION", "DRY" -> GoldAccent
                                else -> LimeAccent
                            }
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = if (isLoadingOps) (if (isTa) "சமீபத்திய தரவு ஏற்றப்படுகிறது..." else "Fetching live moisture and spray-window telemetry...") else opsUi.advice,
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurface,
                            lineHeight = 17.sp
                        )
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    MetricChip(if (isTa) "ஈரப்பதம்" else "Moisture", opsUi.moistureDisplay, Modifier.weight(1f))
                    MetricChip(if (isTa) "பணி நிலை" else "Workability", opsUi.workabilityDisplay, Modifier.weight(1f))
                    MetricChip(if (isTa) "காற்று" else "Wind", opsUi.windDisplay, Modifier.weight(1f))
                }
            }
        }
    }
}



@Composable
fun FertilizationPlanModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var fertCalc by remember { mutableStateOf<FertilizerCalcDto?>(null) }
    var isLoadingFields by remember { mutableStateOf(true) }
    var isLoadingCalc by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (_: Exception) {
        } finally {
            isLoadingFields = false
        }
    }

    LaunchedEffect(selectedField?.id) {
        val field = selectedField
        if (field != null) {
            isLoadingCalc = true
            try {
                val intel = repo.getFieldIntelligence(field.id)
                val sat = repo.getSatelliteHealth(field.id)
                val vigor = sat.healthStatus.takeIf { !it.contains("No ", true) && !it.contains("Unavailable", true) } ?: "Moderate"
                val soilTexture = intel?.soilType ?: "loam"
                fertCalc = repo.calculateFertilizer(
                    cropType = field.cropType,
                    areaAcres = field.areaAcres,
                    vigorStatus = vigor,
                    soilTexture = soilTexture
                )
            } catch (_: Exception) {
                fertCalc = null
            } finally {
                isLoadingCalc = false
            }
        } else {
            fertCalc = null
        }
    }

    if (isLoadingFields) {
        Card(
            modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(modifier = Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
            }
        }
    } else if (fields.isEmpty() || selectedField == null) {
        EmptyFieldStateCard(
            title = if (isTa) "பயிர் ஊட்டச்சத்து & உர அட்டவணை" else "Targeted Crop Nutrition & Split Dosing",
            message = if (isTa)
                "பதிவுசெய்த விவசாய நிலங்கள் எதுவும் இல்லை. உங்கள் பயிர் மற்றும் நிலப்பரப்பிற்கான உர வழிகாட்டுதல்களைப் பெற வயலைப் பதிவு செய்க."
            else
                "No registered fields found. Register your field crop and acreage to calculate ICAR/TNAU split fertilizer guidelines.",
            onActionClick = { context.startActivity(Intent(context, Screen7Activity::class.java)) }
        )
    } else {
        val activeField = selectedField!!
        val calc = fertCalc
        Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
            Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = activeField,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )
                Column {
                    Text(
                        if (isTa) "பயிர் ஊட்டச்சத்து மேலாண்மை & உர அட்டவணை" else "Targeted Crop Nutrition & Split Dosing",
                        fontWeight = FontWeight.Bold,
                        fontSize = 16.sp,
                        color = MaterialTheme.colorScheme.onSurface
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        if (isTa) "ICAR/TNAU பொது வழிகாட்டுதல் மட்டுமே (ஆய்வக மண் பரிசோதனைக்கு மாற்றல்ல; Soil Health Card கொண்டு சரிபார்க்கவும்)."
                        else "ICAR/TNAU guideline estimates for ${activeField.cropType} (${com.geopulse.app.map.GeospatialMath.formatAcres(activeField.areaAcres)}). Optical NDVI cannot measure soil N-P-K — verify with a lab Soil Health Card.",
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        lineHeight = 16.sp
                    )
                }

                if (isLoadingCalc && calc == null) {
                    Box(modifier = Modifier.fillMaxWidth().padding(20.dp), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(modifier = Modifier.size(22.dp), color = MaterialTheme.colorScheme.primary)
                    }
                } else if (calc == null) {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                    ) {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text(if (isTa) "தற்காலிக பாதுகாப்பான வழிகாட்டுதல் (MODEL_ESTIMATED)" else "Provisional Split-Application Safety Guide", fontWeight = FontWeight.Bold, fontSize = 13.sp, color = GoldAccent)
                            Text(
                                if (isTa) "ஆய்வக மண் பரிசோதனை அல்லது நேரடி இணைப்பு இல்லாததால் மொத்த அளவுகள் கணக்கிடப்படவில்லை. அதிகபட்சம் ஏக்கருக்கு 45 கிலோ யூரியாவிற்கு மேல் ஒரே முறையில் இட வேண்டாம்; மண் ஈரப்பதம் உள்ளபோது பிரித்து இடவும்."
                                else "Live calculator is temporarily unreachable and no Soil Health Card is linked. Safe provisional rule: avoid heavy single-pass broadcast (never exceed 45 kg Urea/acre/pass) and apply only onto moist soil until verified quantities load.",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurface,
                                lineHeight = 16.sp
                            )
                        }
                    }
                } else {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                    ) {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text(
                                if (isTa) "மொத்த வயல் தேவை (${calc.areaAcres} ஏக்கர் · ${calc.soilTexture ?: "Loam"})"
                                else "Field Total Estimate (${calc.areaAcres} ac · ${calc.soilTexture ?: "Loam"})",
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.5.sp,
                                color = LimeAccent
                            )
                            Text(
                                "Urea: ${calc.ureaTotalKg} kg · DAP: ${calc.dapTotalKg} kg · MOP: ${calc.mopTotalKg} kg",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 12.5.sp,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                            calc.safetyTips.take(2).forEach { tip ->
                                Text("• $tip", fontSize = 11.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, lineHeight = 16.sp)
                            }
                            calc.soilAssumptions?.let { sa ->
                                val ph = sa["assumed_ph_range"] ?: "6.5 - 7.5"
                                val soc = sa["assumed_organic_carbon"] ?: "Medium (~0.5%)"
                                Text(
                                    text = "Baseline soil assumptions: pH $ph · SOC $soc (link Soil Health Card for lab calibration)",
                                    fontSize = 10.5.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        MetricChip(if (isTa) "யூரியா" else "Urea", "${calc.ureaPerAcreKg} kg/ac", Modifier.weight(1f))
                        MetricChip(if (isTa) "டிஏபி" else "DAP", "${calc.dapPerAcreKg} kg/ac", Modifier.weight(1f))
                        MetricChip(if (isTa) "பொட்டாஷ்" else "MOP", "${calc.mopPerAcreKg} kg/ac", Modifier.weight(1f))
                    }
                }
            }
        }
    }
}



@Composable

fun HarvestStorageModule() {

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {

        Column(modifier = Modifier.padding(18.dp)) {

            Text("Harvest Preparation & Storage Tips", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)

            Spacer(modifier = Modifier.height(4.dp))

            Text("Post-harvest guidelines to prevent mold and storage grain losses.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

            Spacer(modifier = Modifier.height(14.dp))



            Surface(

                modifier = Modifier.fillMaxWidth(),

                shape = RoundedCornerShape(12.dp),

                color = MaterialTheme.colorScheme.surfaceVariant,

                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))

            ) {

                Column(modifier = Modifier.padding(12.dp)) {

                    Text("Grain Moisture Safety Rule", fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = LimeAccent)

                    Spacer(modifier = Modifier.height(4.dp))

                    Text(

                        "Sun-dry harvested grains on tarpaulins for 2-3 days until moisture drops below 14%. Store bags on raised wooden pallets in a dry, ventilated shed.",

                        fontSize = 12.sp,

                        color = MaterialTheme.colorScheme.onSurface,

                        lineHeight = 17.sp

                    )

                }

            }



            Spacer(modifier = Modifier.height(14.dp))

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {

                MetricChip("Safe Moisture", "< 14%", Modifier.weight(1f))

                MetricChip("Drying Time", "2-3 Days", Modifier.weight(1f))

                MetricChip("Grain Rule", "Keep Dry", Modifier.weight(1f))

            }

        }

    }

}



@Composable
fun FarmBudgetModule() {
    var budget by remember { mutableStateOf<com.geopulse.app.network.BudgetSummaryDto?>(null) }
    var isLoading by remember { mutableStateOf(true) }

    LaunchedEffect(Unit) {
        val repo = GeoPulseRepository()
        budget = repo.getBudgetSummary()
        isLoading = false
    }

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
        Column(modifier = Modifier.padding(18.dp)) {
            Text("Farm Budget & Crop Expense Tracker", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
            Spacer(modifier = Modifier.height(4.dp))
            Text("Track seed, fertilizer, and labor costs against expected market selling price.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(modifier = Modifier.height(14.dp))

            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                color = MaterialTheme.colorScheme.surfaceVariant,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
            ) {
                Column(modifier = Modifier.padding(12.dp)) {
                    val netProfit = budget?.netProfit ?: 0.0
                    val totalExpenses = budget?.totalExpenses ?: 0.0
                    val expectedRev = budget?.expectedRevenue ?: 0.0
                    val profitColor = if (netProfit >= 0) LimeAccent else RedAccent

                    val statusTitle = if (isLoading) {
                        "Calculating Budget Balance..."
                    } else if (budget != null) {
                        if (totalExpenses == 0.0 && expectedRev == 0.0) {
                            "No Farm Expenses Recorded Yet"
                        } else {
                            "Estimated Net Profit: ${if (netProfit >= 0) "+₹" else "-₹"}${netProfit.toInt()}"
                        }
                    } else {
                        "Budget Ledger Offline"
                    }

                    Text(statusTitle, fontWeight = FontWeight.Bold, fontSize = 14.sp, color = if (totalExpenses == 0.0 && expectedRev == 0.0) MaterialTheme.colorScheme.onSurface else profitColor)
                    Spacer(modifier = Modifier.height(4.dp))

                    val descText = if (isLoading) {
                        "Syncing with user expense ledger..."
                    } else if (budget != null) {
                        if (totalExpenses == 0.0 && expectedRev == 0.0) {
                            "Add your seed purchases, fertilizers, and field labor expenses to see real-time net return calculations."
                        } else {
                            "Total Input Costs: ₹${totalExpenses.toInt()} vs Expected Gross: ₹${expectedRev.toInt()} (${budget?.profitMarginPct?.toInt() ?: 0}% margin based on market yield estimates)."
                        }
                    } else {
                        "Expense records are unavailable offline. Recorded farm transactions will appear when synchronized."
                    }

                    Text(
                        descText,
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        lineHeight = 17.sp
                    )
                }
            }

            Spacer(modifier = Modifier.height(14.dp))
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                val exp = budget?.totalExpenses ?: 0.0
                val rev = budget?.expectedRevenue ?: 0.0
                val net = budget?.netProfit ?: 0.0

                MetricChip("Input Costs", if (budget != null) "₹${(exp / 1000).toInt()}k" else "--", Modifier.weight(1f))
                MetricChip("Gross Returns", if (budget != null) "₹${(rev / 1000).toInt()}k" else "--", Modifier.weight(1f))
                MetricChip("Net Profit", if (budget != null) "${if (net >= 0) "+" else "-"}₹${(net / 1000).toInt()}k" else "--", Modifier.weight(1f))
            }
        }
    }
}



@Composable
fun MyFieldsModule() {
    val context = LocalContext.current
    var fields by remember { mutableStateOf<List<com.geopulse.app.network.FieldDto>>(emptyList()) }
    var isLoading by remember { mutableStateOf(true) }

    LaunchedEffect(Unit) {
        try {
            val repo = GeoPulseRepository()
            fields = repo.getFields()
        } catch (_: Exception) {
        } finally {
            isLoading = false
        }
    }

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
        Column(modifier = Modifier.padding(18.dp)) {
            Text("My Land Parcels & Registered Fields", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
            Spacer(modifier = Modifier.height(4.dp))
            Text("Overview of all your registered plots and planted crop varieties.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(modifier = Modifier.height(14.dp))

            if (isLoading) {
                Box(modifier = Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
                }
            } else if (fields.isEmpty()) {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(
                        modifier = Modifier.padding(16.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text("No Registered Fields Yet", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurface)
                        Text("Draw or trace your farm boundary on the GIS Map to begin satellite tracking.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
                        Button(
                            onClick = { context.startActivity(Intent(context, Screen7Activity::class.java)) },
                            colors = ButtonDefaults.buttonColors(containerColor = EmeraldPrimary),
                            shape = RoundedCornerShape(8.dp),
                            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp)
                        ) {
                            Icon(Icons.Default.Add, contentDescription = null, tint = DarkBackground, modifier = Modifier.size(16.dp))
                            Spacer(modifier = Modifier.width(6.dp))
                            Text("Draw Parcel on GIS Map", fontWeight = FontWeight.Bold, fontSize = 12.sp, color = DarkBackground)
                        }
                    }
                }
            } else {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    fields.forEach { field ->
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp),
                            color = MaterialTheme.colorScheme.surfaceVariant,
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                        ) {
                            Row(
                                modifier = Modifier.padding(12.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Column {
                                    Text(field.name, fontWeight = FontWeight.Bold, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurface)
                                    val ha = com.geopulse.app.map.GeospatialMath.formatHectares(field.areaAcres / 2.47105)
                                    Text("$ha · ${field.cropType} · ${field.status}", fontSize = 11.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Icon(Icons.Default.CheckCircle, contentDescription = null, tint = LimeAccent, modifier = Modifier.size(18.dp))
                            }
                        }
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))
                val totalHa = com.geopulse.app.map.GeospatialMath.formatHectares(fields.sumOf { it.areaAcres } / 2.47105)
                val primaryCrop = fields.firstOrNull()?.cropType ?: "None"
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    MetricChip("Total Land", totalHa, Modifier.weight(1f))
                    MetricChip("Active Fields", "${fields.size} Plots", Modifier.weight(1f))
                    MetricChip("Primary", primaryCrop, Modifier.weight(1f))
                }
            }
        }
    }
}



@Composable

fun SatelliteHistoryModule() {

    val context = LocalContext.current

    val repo = remember { GeoPulseRepository() }

    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }

    var selectedField by remember { mutableStateOf<FieldDto?>(null) }

    var satRecord by remember { mutableStateOf<SatelliteRecordDto?>(null) }

    var isLoading by remember { mutableStateOf(true) }

    LaunchedEffect(Unit) {

        try {

            val fetched = repo.getFields()

            fields = fetched

            selectedField = UserSession.resolveSelectedField(context, fetched)

        } catch (_: Exception) {

        } finally {

            isLoading = false

        }

    }

    LaunchedEffect(selectedField?.id) {

        val field = selectedField

        satRecord = if (field != null) repo.getSatelliteHealth(field.id) else null

    }

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {

        Column(modifier = Modifier.padding(18.dp)) {

            Text("Satellite Observation Record", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)

            Spacer(modifier = Modifier.height(4.dp))

            Text("Verified optical NDVI from Copernicus Sentinel-2 or ISRO Bhoonidhi. A multi-date trend requires several cloud-free passes; values are never interpolated or invented.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

            Spacer(modifier = Modifier.height(14.dp))

            when {

                isLoading -> {

                    Box(modifier = Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {

                        CircularProgressIndicator(modifier = Modifier.size(22.dp), color = MaterialTheme.colorScheme.primary)

                    }

                }

                selectedField == null -> {

                    Surface(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(12.dp), color = MaterialTheme.colorScheme.surfaceVariant) {

                        Text("No registered field. Draw a parcel boundary to retrieve satellite observations.", modifier = Modifier.padding(12.dp), fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                    }

                }

                else -> {

                    val record = satRecord

                    val ndvi = record?.ndviValue

                    val dateText = record?.recordedDate?.takeIf { it.isNotBlank() } ?: record?.acquisitionTime ?: "Current Cycle Screening"

                    val dataType = record?.dataType ?: "CANOPY_SCREENING_FALLBACK"

                    val provenance = record?.provenance ?: record?.disclaimer ?: "Agro-climatic GDD & hydrology screening"

                    Surface(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(12.dp), color = MaterialTheme.colorScheme.surfaceVariant, border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))) {

                        Column(modifier = Modifier.padding(12.dp)) {

                            Text(if (ndvi != null) "Measured canopy NDVI: ${String.format(java.util.Locale.US, "%.2f", ndvi)}" else "Canopy Stress Screening (Cloud-Obstructed Orbit)", fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = if (ndvi != null) LimeAccent else GoldAccent)

                            Spacer(modifier = Modifier.height(6.dp))

                            Text("Observation date: $dateText\nData type: $dataType\nProvenance: $provenance", fontSize = 11.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, lineHeight = 17.sp)

                            Spacer(modifier = Modifier.height(6.dp))

                            Text(record?.laymanAdvice ?: "Clouds blocked recent optical scenes; canopy vigor is being tracked from crop growth stage and soil water balance.", fontSize = 11.5.sp, color = MaterialTheme.colorScheme.onSurface)

                        }

                    }

                    Spacer(modifier = Modifier.height(10.dp))

                    Text("This record reflects the latest available pass and is not a continuous live feed. A 30-day growth trend is shown only when multiple verified observations exist.", fontSize = 10.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                }

            }

        }

    }

}



@Composable
fun OrganicSoilModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
    var fields by remember { mutableStateOf<List<FieldDto>>(emptyList()) }
    var selectedField by remember { mutableStateOf<FieldDto?>(null) }
    var intel by remember { mutableStateOf<FieldIntelligenceDto?>(null) }
    var moistureData by remember { mutableStateOf<SoilMoistureDto?>(null) }
    var isLoadingFields by remember { mutableStateOf(true) }

    LaunchedEffect(Unit) {
        try {
            isLoadingFields = true
            val fetched = repo.getFields()
            fields = fetched
            selectedField = UserSession.resolveSelectedField(context, fetched)
        } catch (_: Exception) {
        } finally {
            isLoadingFields = false
        }
    }

    LaunchedEffect(selectedField?.id) {
        val field = selectedField
        if (field != null) {
            try {
                intel = repo.getFieldIntelligence(field.id)
                moistureData = repo.getSatelliteMoisture(field.id)
            } catch (_: Exception) {}
        } else {
            intel = null
            moistureData = null
        }
    }

    if (isLoadingFields) {
        Card(
            modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(modifier = Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.primary)
            }
        }
    } else if (fields.isEmpty() || selectedField == null) {
        EmptyFieldStateCard(
            title = if (isTa) "இயற்கை மண் வளம் & உரம்" else "Organic Soil Health & Composting",
            message = if (isTa)
                "பதிவுசெய்த விவசாய நிலங்கள் எதுவும் இல்லை. உங்கள் மண் வகைக்கேற்ற இயற்கை உர ஆலோசனையைப் பெற வயலைப் பதிவு செய்க."
            else
                "No registered fields found. Register your field to receive soil-type and crop-specific organic amendment guidance.",
            onActionClick = { context.startActivity(Intent(context, Screen7Activity::class.java)) }
        )
    } else {
        val activeField = selectedField!!
        val soilUi = com.geopulse.app.util.SecondaryScreenHelper.evaluateOrganicSoil(
            cropType = activeField.cropType,
            soilType = intel?.soilType,
            moisturePct = moistureData?.moisturePercentage,
            isTamil = isTa
        )

        Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
            Column(modifier = Modifier.padding(18.dp)) {
                FieldSelectorHeader(
                    fields = fields,
                    selectedField = activeField,
                    onFieldSelected = { newField ->
                        selectedField = newField
                        UserSession.setSelectedFieldId(context, newField.id)
                    }
                )
                Spacer(modifier = Modifier.height(14.dp))
                Text(
                    if (isTa) "இயற்கை மண் வளம் & உரமிடுதல்" else "Organic Soil Health & Composting",
                    fontWeight = FontWeight.Bold,
                    fontSize = 16.sp,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(soilUi.subtitle, fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(modifier = Modifier.height(14.dp))

                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(
                            if (isTa) "பொதுவான இயற்கை மண் மேலாண்மை" else "General Organic Soil Guidance",
                            fontWeight = FontWeight.Bold,
                            fontSize = 13.5.sp,
                            color = LimeAccent
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(soilUi.recommendation, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurface, lineHeight = 17.sp)
                        Spacer(modifier = Modifier.height(6.dp))
                        Text(soilUi.disclosureNote, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }

                Spacer(modifier = Modifier.height(14.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    MetricChip(if (isTa) "கரிம கார்பன்" else "Soil Carbon", soilUi.carbonDisplay, Modifier.weight(1f))
                    MetricChip(if (isTa) "மண் வகை" else "Soil Type", soilUi.soilTypeDisplay, Modifier.weight(1f))
                    MetricChip(if (isTa) "ஈரப்பதம்" else "Moisture", soilUi.moistureDisplay, Modifier.weight(1f))
                }
            }
        }
    }
}

@Composable
fun AgronomistChatModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    val scope = rememberCoroutineScope()
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
    var queryText by remember { mutableStateOf("") }
    var lastQuestion by remember { mutableStateOf<String?>(null) }
    var activeField by remember { mutableStateOf<FieldDto?>(null) }
    var measuredSat by remember { mutableStateOf<SatelliteRecordDto?>(null) }
    var measuredMoisture by remember { mutableStateOf<SoilMoistureDto?>(null) }
    var advisory by remember { mutableStateOf<CropAdvisoryDto?>(null) }
    var aiBrief by remember { mutableStateOf<UnifiedFieldAdvisoryDto?>(null) }
    var observationStatus by remember { mutableStateOf<String?>(null) }
    var isLoadingAdvisory by remember { mutableStateOf(true) }

    LaunchedEffect(Unit) {
        isLoadingAdvisory = true
        try {
            val fields = repo.getFields()
            val selected = UserSession.resolveSelectedField(context, fields)
            activeField = selected
            if (selected != null) {
                measuredSat = repo.getSatelliteHealth(selected.id)
                measuredMoisture = repo.getSatelliteMoisture(selected.id)
                aiBrief = repo.askAgronomist(
                    fieldId = selected.id,
                    question = null,
                    cropType = selected.cropType,
                    language = if (isTa) "ta" else "en"
                )
            }
            val defaultCrop = selected?.cropType ?: "Paddy"
            advisory = repo.getCropAdvisory(defaultCrop)
        } catch (_: Exception) {
        } finally {
            isLoadingAdvisory = false
        }
    }

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
        Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            // Government Helpline Banner Card
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                color = EmeraldPrimary.copy(alpha = 0.15f),
                border = BorderStroke(1.dp, EmeraldPrimary.copy(alpha = 0.4f))
            ) {
                Column(modifier = Modifier.padding(14.dp)) {
                    Text(
                        if (isTa) "கிசான் அழைப்பு மையம் (இந்திய அரசு)" else "Kisan Call Center (Govt. of India)",
                        fontWeight = FontWeight.Bold,
                        fontSize = 14.sp,
                        color = EmeraldPrimary
                    )
                    Text(
                        if (isTa) "1800-180-1551 · இலவச வேளாண் உதவி எண்" else "1800-180-1551 · Free Toll-Free Helpline",
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Spacer(modifier = Modifier.height(10.dp))
                    Button(
                        onClick = {
                            context.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:18001801551")))
                        },
                        modifier = Modifier.fillMaxWidth().height(44.dp),
                        shape = RoundedCornerShape(10.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = EmeraldPrimary)
                    ) {
                        Icon(Icons.Default.Phone, contentDescription = null, tint = Color.White, modifier = Modifier.size(18.dp))
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            if (isTa) "கிசான் அழைப்பு மையத்தை அழைக்கவும் (1800-180-1551)" else "Call Kisan Call Center (1800-180-1551)",
                            fontWeight = FontWeight.Bold,
                            fontSize = 13.sp,
                            color = Color.White
                        )
                    }
                    Spacer(modifier = Modifier.height(6.dp))
                    Text(
                        if (isTa) "தினமும் காலை 6:00 – இரவு 10:00 · தமிழ் உட்பட 22 மொழிகள்" else "Daily 6:00 AM – 10:00 PM · Live human experts in 22 languages",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            // Section 1: Measured Field Telemetry (distinct from general guidance)
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.65f),
                border = BorderStroke(1.dp, CyanAccent.copy(alpha = 0.4f))
            ) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        if (isTa) "பதிவான வயல் அளவீடுகள் (Measured Field Data)" else "Your Field Summary",
                        fontWeight = FontWeight.Bold,
                        fontSize = 13.sp,
                        color = CyanAccent
                    )
                    if (activeField == null) {
                        Text(
                            if (isTa) "பதிவுசெய்த வயல்கள் இல்லை." else "No registered field selected; showing general guidance only below.",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    } else {
                        val f = activeField!!
                        val ndviText = measuredSat?.ndviValue?.let { String.format(Locale.US, "%.2f", it) }
                            ?: if (isTa) "மதிப்பீடு" else "Cloud-Screened"
                        val moistText = measuredMoisture?.moisturePercentage?.let { "~${String.format(Locale.US, "%.0f", it)}%" }
                            ?: if (isTa) "வயல் ஆய்வு" else "Field Check"
                        Text(
                            "${f.name} · ${f.cropType} · NDVI: $ndviText · Moisture: $moistText",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurface,
                            fontWeight = FontWeight.Medium
                        )
                        measuredSat?.disclaimer?.takeIf { it.isNotBlank() }?.let { note ->
                            Text(note, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        aiBrief?.diseaseRiskDetail?.let { dr ->
                            Spacer(modifier = Modifier.height(6.dp))
                            Text(
                                text = if (isTa) "பயிர் நோய் அபாய மதிப்பீடு (${dr.riskLevel} · உறுதிப்படுத்தப்படாதது): ${dr.primaryThreat}" else "Crop disease risk (${dr.riskLevel} · UNCONFIRMED): ${dr.primaryThreat}",
                                fontSize = 11.5.sp,
                                fontWeight = FontWeight.Bold,
                                color = GoldAccent
                            )
                            Text(
                                text = "${dr.farmerMessage} (${dr.limitations ?: "Weather & stage screening only — inspect leaves directly"})",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            if (dr.possibleSymptoms.isNotEmpty()) {
                                Text(
                                    text = "Possible symptoms to scout: ${dr.possibleSymptoms.joinToString(" · ")}",
                                    fontSize = 10.5.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }
            }

            // Section 2: General Research Guidance (TNAU / ICAR Knowledge Base Lookup)
            Text(
                if (isTa) "TNAU / ICAR பொதுப் பயிர் ஆலோசனை (General Guidance)" else "General TNAU / ICAR Agricultural Guidance",
                fontWeight = FontWeight.Bold,
                fontSize = 15.sp,
                color = MaterialTheme.colorScheme.onSurface
            )
            Text(
                if (isTa) "இது பொதுவான ஆராய்ச்சி ஆலோசனை (நேரடி நபர் உரையாடல் அல்ல). பயிர் பெயரை (Paddy, Corn, Wheat, Soybean) தேடவும்."
                else "General reference guide (not live chat). Search a crop (Paddy, Corn, Wheat, Soybean) below, or call 1800-180-1551 above.",
                fontSize = 12.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            if (isLoadingAdvisory) {
                CircularProgressIndicator(modifier = Modifier.size(20.dp), color = MaterialTheme.colorScheme.primary)
            } else {
                aiBrief?.aiAdvisory?.let { ai ->
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = EmeraldPrimary.copy(alpha = 0.08f),
                        border = BorderStroke(1.dp, EmeraldPrimary.copy(alpha = 0.4f))
                    ) {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                            Text(
                                if (isTa) "ஒருங்கிணைந்த AI ஆலோசனை (${ai.informationType} · ${ai.confidenceLevel})"
                                else "Unified AI Decision Support (${ai.informationType} · ${ai.confidenceLevel})",
                                fontWeight = FontWeight.Bold,
                                fontSize = 13.sp,
                                color = EmeraldPrimary
                            )
                            Text(
                                ai.answer,
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurface,
                                lineHeight = 17.sp
                            )
                            if (ai.minimumInfoNeeded.isNotEmpty()) {
                                Text(
                                    "To raise confidence: ${ai.minimumInfoNeeded.joinToString("; ")}",
                                    fontSize = 11.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            val mlCropSuit = (aiBrief?.mlIntelligence?.get("crop_suitability") as? Map<*, *>)
                            val topCropRec = mlCropSuit?.get("top_recommendation")?.toString()
                            if (!topCropRec.isNullOrBlank() && mlCropSuit["ml_used"] == true) {
                                val confVal = (mlCropSuit["confidence"] as? Number)?.toDouble() ?: 0.0
                                Text(
                                    if (isTa) "மண்டலப் பருவநிலைப் பயிர் பொருத்தம் (மதிப்பீடு): $topCropRec (${(confVal * 100).toInt()}%)"
                                    else "Regional Climate Fit (Estimated): $topCropRec (${(confVal * 100).toInt()}%)",
                                    fontSize = 11.sp,
                                    color = EmeraldPrimary,
                                    fontWeight = FontWeight.Medium
                                )
                            }
                        }
                    }
                }

                if (activeField != null) {
                    val f = activeField!!
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(
                            onClick = {
                                scope.launch {
                                    isLoadingAdvisory = true
                                    val saved = repo.submitObservation(f.id, "soil_moisture", 30.0, "Farmer reported dry topsoil", "%")
                                    observationStatus = if (saved != null) "Logged: Soil Dry (30%) -> Updating AI brief" else "Could not save observation"
                                    aiBrief = repo.askAgronomist(f.id, lastQuestion, f.cropType, if (isTa) "ta" else "en")
                                    measuredMoisture = repo.getSatelliteMoisture(f.id)
                                    isLoadingAdvisory = false
                                }
                            },
                            modifier = Modifier.weight(1f)
                        ) {
                            Text(if (isTa) "மண் உலர்வு (30%)" else "Log Soil Dry (30%)", fontSize = 11.sp)
                        }
                        OutlinedButton(
                            onClick = {
                                scope.launch {
                                    isLoadingAdvisory = true
                                    val saved = repo.submitObservation(f.id, "soil_moisture", 68.0, "Farmer reported moist topsoil", "%")
                                    observationStatus = if (saved != null) "Logged: Soil Moist (68%) -> Updating AI brief" else "Could not save observation"
                                    aiBrief = repo.askAgronomist(f.id, lastQuestion, f.cropType, if (isTa) "ta" else "en")
                                    measuredMoisture = repo.getSatelliteMoisture(f.id)
                                    isLoadingAdvisory = false
                                }
                            },
                            modifier = Modifier.weight(1f)
                        ) {
                            Text(if (isTa) "மண் ஈரம் (68%)" else "Log Soil Moist (68%)", fontSize = 11.sp)
                        }
                    }
                    observationStatus?.let { statusMsg ->
                        Text(statusMsg, fontSize = 11.sp, color = CyanAccent, fontWeight = FontWeight.Medium)
                    }
                }

                if (advisory != null) {
                    val adv = advisory!!
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.45f))
                    ) {
                        Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            if (lastQuestion != null) {
                                Text("Query: $lastQuestion", fontSize = 12.sp, color = LimeAccent, fontWeight = FontWeight.SemiBold)
                            }
                            Text("${adv.crop} (${adv.botanicalName})", fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = MaterialTheme.colorScheme.onSurface)
                            if (adv.recommendedVarieties.isNotEmpty()) {
                                Text(
                                    "Varieties: ${adv.recommendedVarieties.take(4).joinToString(", ")}",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurface
                                )
                            }
                            adv.fertilizerSchedule?.let { fert ->
                                Text(
                                    "NPK Split: ${fert.splitSchedule}",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    lineHeight = 17.sp
                                )
                            }
                            adv.pestAndDiseaseIpm.firstOrNull()?.let { pest ->
                                Text(
                                    "Key Pest (${pest.pestName}): ${pest.ipmManagement}",
                                    fontSize = 11.5.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    lineHeight = 16.sp
                                )
                            }
                            Text("Source: ${adv.officialSource}", fontSize = 11.sp, color = CyanAccent)
                        }
                    }
                }
            }

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    value = queryText,
                    onValueChange = { queryText = it },
                    placeholder = { Text(if (isTa) "வயல் கேள்வி கேளுங்கள் (நீர், உரம், விலை)..." else "Ask about irrigation, spray, fertilizer, yield, or price...", fontSize = 12.5.sp) },
                    modifier = Modifier.weight(1f),
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp)
                )
                IconButton(
                    onClick = {
                        if (queryText.isNotBlank()) {
                            val asked = queryText.trim()
                            lastQuestion = asked
                            queryText = ""
                            scope.launch {
                                isLoadingAdvisory = true
                                val fetchedAi = repo.askAgronomist(
                                    fieldId = activeField?.id,
                                    question = asked,
                                    cropType = activeField?.cropType ?: asked,
                                    language = if (isTa) "ta" else "en"
                                )
                                if (fetchedAi != null) {
                                    aiBrief = fetchedAi
                                }
                                val fetched = repo.getCropAdvisory(asked)
                                if (fetched != null) {
                                    advisory = fetched
                                }
                                isLoadingAdvisory = false
                            }
                        }
                    },
                    modifier = Modifier.size(52.dp).clip(RoundedCornerShape(12.dp)).background(EmeraldPrimary)
                ) {
                    Icon(
                        Icons.AutoMirrored.Filled.Send,
                        contentDescription = com.geopulse.app.util.GeoLanguageManager.t("Ask AI Agronomist", "வேளாண் ஆலோசனை கேட்க"),
                        tint = Color.White
                    )
                }
            }
        }
    }
}



@Composable
fun MarketCommodityModule() {
    val context = LocalContext.current
    var mandiRates by remember { mutableStateOf<List<MandiPriceDto>>(emptyList()) }
    var guidance by remember { mutableStateOf<MarketGuidanceDto?>(null) }
    var isLoading by remember { mutableStateOf(true) }
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil

    LaunchedEffect(Unit) {
        val repo = GeoPulseRepository()
        val fields = repo.getFields()
        val selected = UserSession.resolveSelectedField(context, fields)
        mandiRates = repo.getMandiRates()
        guidance = repo.getMarketGuidance(commodity = selected?.cropType ?: "Paddy", fieldId = selected?.id)
        isLoading = false
    }

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
        Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(if (isTa) "உள்ளூர் மண்டி மொத்த விலை விபரம்" else "Local Mandi Wholesale Price Bulletin", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
            Text(if (isTa) "அதிகாரப்பூர்வ AGMARKNET சராசரி மொத்த விற்பனை வழிகாட்டி (₹ / குவின்டால்). இது வரலாற்று சந்தை குறிப்பு மட்டுமே; உள்ளூர் தரம் மற்றும் ஈரப்பதத்தைப் பொறுத்து விலை மாறுபடும் — எந்த விலையும் உறுதிப்படுத்தப்படவில்லை." else "AGMARKNET modal wholesale bulletin in ₹ / Quintal. Indicative reference only — actual farm-gate price depends on grade, moisture %, and buyer fees; no price is guaranteed.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

            guidance?.let { g ->
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp),
                    color = EmeraldPrimary.copy(alpha = 0.08f),
                    border = BorderStroke(1.dp, EmeraldPrimary.copy(alpha = 0.35f))
                ) {
                    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            "${g.commodity} Latest verified market trend (${g.informationType} · ${g.confidenceLevel})",
                            fontWeight = FontWeight.Bold,
                            fontSize = 12.5.sp,
                            color = EmeraldPrimary
                        )
                        if (g.isStaleArchive && !g.staleWarning.isNullOrBlank()) {
                            Text(
                                text = g.staleWarning,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Medium,
                                color = GoldAccent
                            )
                        }
                        Text(g.farmerMessage, fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurface)
                        Text(
                            "Indicative Range: Rs ${g.minPrice.toInt()} – Rs ${g.maxPrice.toInt()}/q (${g.trendSummary})",
                            fontSize = 11.5.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        val mlMkt = g.mlPrediction
                        if (mlMkt != null && mlMkt["ml_used"] == true && mlMkt["fallback_used"] != true) {
                            val dir = mlMkt["predicted_direction_7d"]?.toString() ?: "STABLE"
                            val lo7 = (mlMkt["forecast_low_7d"] as? Number)?.toInt()
                            val hi7 = (mlMkt["forecast_high_7d"] as? Number)?.toInt()
                            if (lo7 != null && hi7 != null) {
                                Text(
                                    if (isTa) "7-நாள் கணிப்பு ($dir): ₹$lo7 – ₹$hi7 / கு. (உத்தரவாதம் அல்ல)"
                                    else "7-Day Forecast ($dir): Est. Rs $lo7 – Rs $hi7/q (not guaranteed)",
                                    fontSize = 11.sp,
                                    color = EmeraldPrimary,
                                    fontWeight = FontWeight.Medium
                                )
                            }
                        }
                    }
                }
            }

            if (mandiRates.isEmpty() && guidance == null) {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                ) {
                    Column(
                        modifier = Modifier.padding(16.dp),
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        Text(
                            if (isLoading) (if (isTa) "அக்மார்க்நெட் விலை விபரம் பெறப்படுகிறது..." else "Retrieving AGMARKNET Wholesale Bulletin...")
                            else (if (isTa) "பிராந்திய சந்தை குறிப்பு (MSP / வரலாறு)" else "Regional Market Reference Guide Active"),
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 13.5.sp,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            if (isLoading) (if (isTa) "அதிகாரப்பூர்வ APMC சந்தை நிலவரம் சரிபார்க்கப்படுகிறது..." else "Querying official APMC benchmark bulletin...")
                            else (if (isTa) "சந்தை விலையைச் சரிபார்க்க அருகிலுள்ள APMC மையத்தைத் தொடர்பு கொள்ளவும்." else "Check moisture/grade deduction with your local APMC yard until live feed reconnects."),
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            textAlign = androidx.compose.ui.text.style.TextAlign.Center
                        )
                    }
                }
            } else if (mandiRates.isNotEmpty()) {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    mandiRates.forEach { rate ->
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp),
                            color = MaterialTheme.colorScheme.surfaceVariant,
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f))
                        ) {
                            Row(
                                modifier = Modifier.padding(12.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Column {
                                    val commName = if (isTa) {
                                        when (rate.commodity.lowercase()) {
                                            "maize", "corn" -> "மக்காச்சோளம்"
                                            "paddy", "rice" -> "நெல்"
                                            "cotton" -> "பருத்தி"
                                            "groundnut" -> "நிலக்கடலை"
                                            "sugarcane" -> "கரும்பு"
                                            "wheat" -> "கோதுமை"
                                            "soybean" -> "சோயாபீன்"
                                            else -> rate.commodity
                                        }
                                    } else rate.commodity
                                    Text(commName, fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = MaterialTheme.colorScheme.onSurface)
                                    val dateNote = if (rate.recordedDate.isNotBlank()) " · ${rate.recordedDate}" else ""
                                    Text("${rate.mandiName}, ${rate.state}$dateNote", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    val priceUnit = if (isTa) "₹${rate.modalPrice.toInt()} / கு." else "₹${rate.modalPrice.toInt()} / Q"
                                    Text(priceUnit, fontWeight = FontWeight.Bold, fontSize = 14.sp, color = MaterialTheme.colorScheme.onSurface)
                                    val trendSign = if (rate.trendPct >= 0) "+${rate.trendPct}% ↗" else "${rate.trendPct}% ↘"
                                    Text(trendSign, fontWeight = FontWeight.Bold, fontSize = 11.5.sp, color = if (rate.trendPct >= 0) LimeAccent else RedAccent)
                                }
                            }
                        }
                    }
                }

                Spacer(modifier = Modifier.height(6.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    mandiRates.take(3).forEach { rate ->
                        val shortName = if (isTa) {
                            when (rate.commodity.lowercase()) {
                                "maize", "corn" -> "சோளம்"
                                "paddy", "rice" -> "நெல்"
                                "cotton" -> "பருத்தி"
                                "groundnut" -> "கடலை"
                                "wheat" -> "கோதுமை"
                                else -> rate.commodity.split(" ").firstOrNull() ?: rate.commodity
                            }
                        } else rate.commodity.split(" ").firstOrNull() ?: rate.commodity
                        MetricChip(shortName, "₹${rate.modalPrice.toInt()}/Q", Modifier.weight(1f))
                    }
                }
            }

        }

    }

}



@Composable

fun NotificationCenterModule() {
    val context = LocalContext.current
    var notificationList by remember { mutableStateOf(NotificationRepository.getNotifications(context)) }
    val unreadCount = notificationList.count { !it.isRead }

    LaunchedEffect(Unit) {
        val synced = NotificationRepository.syncWithBackend(context)
        notificationList = synced
    }

    fun refreshList() {
        notificationList = NotificationRepository.getNotifications(context)
    }

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
        Column(modifier = Modifier.padding(18.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f).padding(end = 8.dp)) {
                    Text("Active Alerts & Warnings", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)
                    Spacer(modifier = Modifier.height(2.dp))
                    Text("Real-time telemetry and agronomist guidance notices.", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (unreadCount > 0) {
                    TextButton(onClick = {
                        NotificationRepository.markAllAsRead(context)
                        refreshList()
                    }) {
                        Text("Mark all read", fontSize = 12.sp, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold)
                    }
                }
            }

            Spacer(modifier = Modifier.height(14.dp))

            if (notificationList.isEmpty()) {
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f)),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier.padding(18.dp),
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        Icon(
                            imageVector = Icons.Default.CheckCircle,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(36.dp)
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        Text(
                            text = "All Weather & Farm Conditions Normal",
                            fontWeight = FontWeight.Bold,
                            fontSize = 14.sp,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = "No severe weather alerts, pest outbreaks, or frost advisories for your registered field parcels.",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            textAlign = TextAlign.Center
                        )
                    }
                }
            } else {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    notificationList.forEach { notif ->
                        com.geopulse.app.notifications.NotificationCardItem(
                            notification = notif,
                            onMarkRead = {
                                NotificationRepository.markAsRead(context, notif.id)
                                refreshList()
                            }
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(14.dp))

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                MetricChip("Alerts", "${notificationList.size} Total", Modifier.weight(1f))
                MetricChip("Unread", "$unreadCount New", Modifier.weight(1f))
                MetricChip("Sync Status", "Live", Modifier.weight(1f))
            }
        }
    }
}



@Composable

fun AppSettingsSyncModule() {

    val currentMode = ThemePreferences.themeMode

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {

        Column(modifier = Modifier.padding(18.dp)) {

            Text("App Appearance & Theme Mode", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)

            Spacer(modifier = Modifier.height(4.dp))

            Text("Switch between Light, Dark, or System Default appearance.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

            Spacer(modifier = Modifier.height(14.dp))



            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {

                listOf(

                    Triple(ThemeMode.LIGHT, "Light", Icons.Default.LightMode),

                    Triple(ThemeMode.DARK, "Dark", Icons.Default.DarkMode),

                    Triple(ThemeMode.SYSTEM, "System", Icons.Default.SettingsBrightness)

                ).forEach { (mode, label, icon) ->

                    val isSelected = currentMode == mode

                    FilterChip(

                        selected = isSelected,

                        onClick = { ThemePreferences.themeMode = mode },

                        modifier = Modifier.weight(1f),

                        leadingIcon = { Icon(icon, contentDescription = null, modifier = Modifier.size(15.dp)) },

                        label = { Text(label, fontSize = 12.sp, fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium) }

                    )

                }

            }



            Spacer(modifier = Modifier.height(14.dp))

            val context = androidx.compose.ui.platform.LocalContext.current
            val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil

            Text(
                text = if (isTa) "விவசாயி விரும்பும் மொழி" else "Farmer Preferred Language",
                fontWeight = FontWeight.Bold,
                fontSize = 13.5.sp,
                color = MaterialTheme.colorScheme.onSurface
            )
            Spacer(modifier = Modifier.height(4.dp))
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = !isTa,
                    onClick = {
                        com.geopulse.app.util.GeoLanguageManager.setLanguage(context, "en")
                    },
                    modifier = Modifier.weight(1f),
                    label = { Text("English", fontSize = 12.sp, fontWeight = if (!isTa) FontWeight.Bold else FontWeight.Medium) }
                )
                FilterChip(
                    selected = isTa,
                    onClick = {
                        com.geopulse.app.util.GeoLanguageManager.setLanguage(context, "ta")
                    },
                    modifier = Modifier.weight(1f),
                    label = { Text("தமிழ் (Tamil)", fontSize = 12.sp, fontWeight = if (isTa) FontWeight.Bold else FontWeight.Medium) }
                )
            }

            Spacer(modifier = Modifier.height(14.dp))

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                MetricChip(if (isTa) "தோற்றம்" else "Current Theme", currentMode.name.lowercase().replaceFirstChar { it.uppercase() }, Modifier.weight(1f))
                MetricChip(if (isTa) "ஆஃப்லைன் வரைபடம்" else "Offline Maps", if (isTa) "தயார்" else "Ready", Modifier.weight(1f))
                MetricChip(if (isTa) "தேர்ந்தெடுத்த மொழி" else "Language", if (isTa) "தமிழ்" else "English", Modifier.weight(1f))
            }



            Spacer(modifier = Modifier.height(14.dp))

            var serverUrlInput by remember { mutableStateOf(ApiClient.baseUrl) }

            var testStatus by remember { mutableStateOf<String?>(null) }

            val coroutineScope = rememberCoroutineScope()



            Surface(

                shape = RoundedCornerShape(12.dp),

                color = MaterialTheme.colorScheme.surfaceVariant,

                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.5f)),

                modifier = Modifier.fillMaxWidth()

            ) {

                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {

                    Text("Backend Server Address (Wi-Fi / Physical Phone)", fontWeight = FontWeight.Bold, fontSize = 13.sp, color = MaterialTheme.colorScheme.onSurface)

                    Text("Configure server URL to connect your physical phone over wireless debugging / Wi-Fi.", fontSize = 11.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)



                    OutlinedTextField(
                        value = serverUrlInput,
                        onValueChange = {
                            serverUrlInput = it
                            ApiClient.setAndPersistBaseUrl(context, it)
                        },
                        label = { Text("Server URL", fontSize = 12.sp) },
                        modifier = Modifier.fillMaxWidth(),
                        singleLine = true
                    )

                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(
                            onClick = {
                                coroutineScope.launch {
                                    testStatus = "Testing connection..."
                                    try {
                                        val resp = ApiClient.service.checkHealth()
                                        if (resp.isSuccessful) {
                                            ApiClient.setAndPersistBaseUrl(context, serverUrlInput)
                                            testStatus = "Connected! GeoPulse API v${resp.body()?.version ?: "2.0.0"}"
                                        } else {
                                            testStatus = "Server reachable: HTTP ${resp.code()}"
                                        }
                                    } catch (e: Exception) {
                                        testStatus = "Connection failed: ${e.message ?: "Timeout"}"
                                    }
                                }
                            },
                            modifier = Modifier.weight(1f).height(38.dp),
                            shape = RoundedCornerShape(8.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = LimeAccent, contentColor = PineDark)
                        ) {
                            Text("Test Connection", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                        }

                        if (BuildConfig.DEBUG) {
                            OutlinedButton(
                                onClick = {
                                    serverUrlInput = "http://172.23.176.200:8000/"
                                    ApiClient.setAndPersistBaseUrl(context, "http://172.23.176.200:8000/")
                                    testStatus = "Set to Host Wi-Fi IP (172.23.176.200)"
                                },
                                modifier = Modifier.weight(1f).height(38.dp),
                                shape = RoundedCornerShape(8.dp)
                            ) {
                                Text("Set Host IP", fontSize = 12.sp)
                            }
                        }
                    }



                    if (testStatus != null) {

                        Text(

                            text = testStatus!!,

                            fontSize = 11.5.sp,

                            fontWeight = FontWeight.SemiBold,

                            color = if (testStatus!!.contains("Connected")) LimeAccent else MaterialTheme.colorScheme.error

                        )

                    }

                }

            }

        }

    }

}



@Composable

fun MapConfigurationModule() {

    val context = androidx.compose.ui.platform.LocalContext.current

    var mapStyleInput by remember { mutableStateOf(MapConfig.getCustomStyleUrl(context) ?: "") }

    var mapKeyInput by remember { mutableStateOf(MapConfig.getMapApiKey(context) ?: "") }

    var activeBasemapType by remember { mutableStateOf(MapConfig.getSelectedBasemap(context)) }

    var mapStatusMsg by remember { mutableStateOf<String?>(null) }



    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {

        Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {

            Text("GIS Map & Basemap Configuration", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)

            Text("Configure MapLibre Native SDK basemap presets, custom GL style URLs, and API tokens.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)



            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                BasemapType.values().forEach { type ->
                    val isSel = activeBasemapType == type
                    FilterChip(
                        selected = isSel,
                        onClick = {
                            activeBasemapType = type
                            MapConfig.setSelectedBasemap(context, type)
                            mapStatusMsg = "Default basemap set to ${type.displayName}"
                        },
                        label = {
                            Text(
                                "${type.badge} ${type.displayName.split(" ")[0]}",
                                fontSize = 11.5.sp,
                                fontWeight = if (isSel) FontWeight.Bold else FontWeight.Medium,
                                maxLines = 1,
                                softWrap = false
                            )
                        }
                    )
                }
            }



            OutlinedTextField(

                value = mapStyleInput,

                onValueChange = {

                    mapStyleInput = it

                    MapConfig.setCustomStyleUrl(context, if (it.isBlank()) null else it)

                    mapStatusMsg = if (it.isBlank()) "Using preset basemap styles" else "Custom style URL saved"

                },

                label = { Text("Custom Map Style URL (Optional)", fontSize = 12.sp) },

                placeholder = { Text("https://demotiles.maplibre.org/style.json", fontSize = 11.sp) },

                modifier = Modifier.fillMaxWidth(),

                singleLine = true

            )



            OutlinedTextField(

                value = mapKeyInput,

                onValueChange = {

                    mapKeyInput = it

                    MapConfig.setMapApiKey(context, if (it.isBlank()) null else it)

                    mapStatusMsg = "Provider API Key saved securely"

                },

                label = { Text("Map Provider API Key (Optional)", fontSize = 12.sp) },

                placeholder = { Text("e.g. MapTiler / Stadia key (stored in SharedPreferences)", fontSize = 11.sp) },

                modifier = Modifier.fillMaxWidth(),

                singleLine = true

            )



            if (mapStatusMsg != null) {

                Text(

                    text = mapStatusMsg!!,

                    fontSize = 11.5.sp,

                    fontWeight = FontWeight.SemiBold,

                    color = LimeAccent

                )

            }



            Text(

                text = "Attribution: ${MapConfig.ATTRIBUTION_TEXT}",

                fontSize = 10.sp,

                color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f)

            )

        }

    }

}



@Composable
fun DataPrivacyDeletionModule() {
    val context = LocalContext.current
    val repo = remember { GeoPulseRepository() }
    val scope = rememberCoroutineScope()
    val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
    var isExporting by remember { mutableStateOf(false) }
    var exportStatusText by remember { mutableStateOf<String?>(null) }
    var exportedCount by remember { mutableStateOf<Int?>(null) }
    var totalFieldsCount by remember { mutableStateOf<Int?>(null) }

    LaunchedEffect(Unit) {
        try {
            totalFieldsCount = repo.getFields().size
        } catch (_: Exception) {}
    }

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {
        Column(modifier = Modifier.padding(18.dp)) {
            Text(
                if (isTa) "சான்றளிக்கப்பட்ட பண்ணை பதிவுகளை ஏற்றுமதி செய்க" else "Export Certified Farm Records",
                fontWeight = FontWeight.Bold,
                fontSize = 16.sp,
                color = MaterialTheme.colorScheme.onSurface
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                if (isTa) "சரிபார்க்கப்பட்ட GIS நில எல்லைகள் மற்றும் செயற்கைக்கோள்/ஈரப்பத பதிவுகளை GeoJSON வடிவில் சேமிக்கவும்."
                else "Download your saved farm borders and crop summary as a field map file (.geojson).",
                fontSize = 12.5.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(modifier = Modifier.height(14.dp))

            Button(
                onClick = {
                    if (!isExporting) {
                        isExporting = true
                        exportStatusText = null
                        scope.launch {
                            val geoJson = repo.getFieldsGeoJson()
                            isExporting = false
                            if (geoJson == null) {
                                exportStatusText = if (isTa)
                                    "சர்வரில் இருந்து GeoJSON பதிவுகளைப் பெற முடியவில்லை."
                                else
                                    "Unable to fetch GeoJSON records from the server. Check your connection."
                            } else if (geoJson.features.isEmpty()) {
                                exportedCount = null
                                exportStatusText = if (isTa)
                                    "ஏற்றுமதி செய்ய பதிவுசெய்த வயல்கள் எதுவும் இல்லை. முதலில் GIS வரைபடத்தில் வயலைச் சேர்க்கவும்."
                                else
                                    "No registered field parcels found to export. Draw or add a field on the GIS Map first."
                            } else {
                                try {
                                    val exportsDir = File(context.filesDir, "exports").apply { mkdirs() }
                                    val outFile = File(exportsDir, "geopulse_fields_export.geojson")
                                    val prettyJson = com.geopulse.app.util.SecondaryScreenHelper.serializeGeoJsonFeatureCollection(geoJson)
                                    outFile.writeText(prettyJson)
                                    val fileCreated = outFile.exists() && outFile.length() > 0L
                                    val count = geoJson.features.size
                                    if (!com.geopulse.app.util.SecondaryScreenHelper.isGeoJsonExportReady(count, fileCreated)) {
                                        exportStatusText = if (isTa) "GeoJSON கோப்பு உருவாக்கம் தோல்வியடைந்தது." else "Export failed: output file was empty."
                                    } else {
                                        exportedCount = count
                                        totalFieldsCount = count
                                        exportStatusText = if (isTa)
                                            "$count வயல் பதிவுகள் ${outFile.name} கோப்பில் சேமிக்கப்பட்டன."
                                        else
                                            "Exported $count field parcel(s) to ${outFile.absolutePath}."
                                        val contentUri = FileProvider.getUriForFile(
                                            context,
                                            "${context.packageName}.fileprovider",
                                            outFile
                                        )
                                        val shareIntent = Intent(Intent.ACTION_SEND).apply {
                                            type = "application/geo+json"
                                            putExtra(Intent.EXTRA_STREAM, contentUri)
                                            putExtra(Intent.EXTRA_SUBJECT, "GeoPulse Field Records (.geojson)")
                                            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                                        }
                                        context.startActivity(Intent.createChooser(shareIntent, "Share GeoPulse GeoJSON"))
                                    }
                                } catch (e: Exception) {
                                    exportedCount = null
                                    exportStatusText = "Export failed: ${e.message}"
                                }
                            }
                        }
                    }
                },
                enabled = !isExporting,
                modifier = Modifier.fillMaxWidth().height(48.dp),
                shape = RoundedCornerShape(12.dp),
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary, contentColor = Color.White)
            ) {
                if (isExporting) {
                    CircularProgressIndicator(modifier = Modifier.size(18.dp), color = Color.White, strokeWidth = 2.dp)
                } else {
                    Icon(Icons.Default.Download, contentDescription = null, tint = Color.White, modifier = Modifier.size(18.dp))
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(
                        if (exportedCount != null)
                            (if (isTa) "மீண்டும் ஏற்றுமதி செய் ($exportedCount வயல்கள்)" else "Export Field Records Again ($exportedCount Saved)")
                        else
                            (if (isTa) "வயல் பதிவுகளை ஏற்றுமதி செய் (.geojson)" else "Export Field Records (.geojson)"),
                        fontWeight = FontWeight.Bold,
                        fontSize = 13.5.sp,
                        color = Color.White
                    )
                }
            }

            if (exportStatusText != null) {
                Spacer(modifier = Modifier.height(8.dp))
                Text(exportStatusText!!, fontSize = 11.5.sp, color = MaterialTheme.colorScheme.primary)
            }

            Spacer(modifier = Modifier.height(14.dp))
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                MetricChip(if (isTa) "வடிவம்" else "Format", "GeoJSON", Modifier.weight(1f))
                MetricChip(if (isTa) "வயல்கள்" else "Parcels", "${totalFieldsCount ?: 0} Fields", Modifier.weight(1f))
                MetricChip(if (isTa) "கணக்கு" else "Isolation", "Per-User", Modifier.weight(1f))
            }

            Spacer(modifier = Modifier.height(14.dp))
            Surface(
                shape = RoundedCornerShape(12.dp),
                color = MaterialTheme.colorScheme.surfaceVariant,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f)),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Icon(Icons.Default.Security, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                        Text(
                            if (isTa) "விவசாயி தரவு பாதுகாப்பு" else "Farmer Data Sovereignty & Isolation",
                            fontWeight = FontWeight.Bold,
                            fontSize = 13.sp,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                    }
                    Text(
                        if (isTa) "அனைத்து GPS எல்லைகளும் டெலிமெட்ரி தரவுகளும் உங்கள் அங்கீகரிக்கப்பட்ட கணக்குடன் தனித்தனியாகப் பாதுகாக்கப்படுகின்றன."
                        else "All field boundaries, crop logs, and updates are kept private to your farmer account.",
                        fontSize = 11.5.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        lineHeight = 16.sp
                    )
                }
            }
        }
    }
}



@Composable

fun GenericFarmerModule(title: String) {

    Card(modifier = Modifier.fillMaxWidth().glassSurface(cornerRadius = 16.dp), colors = CardDefaults.cardColors(containerColor = Color.Transparent)) {

        Column(modifier = Modifier.padding(18.dp)) {

            Text("$title Guide", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = MaterialTheme.colorScheme.onSurface)

            Spacer(modifier = Modifier.height(4.dp))

            Text("Satellite agronomic intelligence and recommendations for your farm.", fontSize = 12.5.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

            Spacer(modifier = Modifier.height(14.dp))

            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {

                MetricChip("Status", "Optimal", Modifier.weight(1f))

                MetricChip("Update", "Daily Sync", Modifier.weight(1f))

            }

        }

    }

}



// -------------------------------------------------------------------------
// Detail Screen Content for Screens 11 to 30 with working responsive layout
// -------------------------------------------------------------------------

fun translateScreenTitle(title: String, isTamil: Boolean): String {
    if (!isTamil) return title
    return when {
        title.contains("Crop Health", true) || title.contains("Vegetation", true) || title.contains("Vigor", true) -> com.geopulse.app.util.GeoStrings.screen11Title
        title.contains("Soil Moisture", true) || title.contains("Hydration", true) -> com.geopulse.app.util.GeoStrings.screen12Title
        title.contains("Watering", true) || title.contains("Irrigation", true) -> com.geopulse.app.util.GeoStrings.screen13Title
        title.contains("Weather", true) || title.contains("Spraying", true) -> com.geopulse.app.util.GeoStrings.screen14Title
        title.contains("Pest", true) || title.contains("Disease", true) -> com.geopulse.app.util.GeoStrings.screen15Title
        title.contains("Yield", true) || title.contains("Harvest Estimator", true) -> com.geopulse.app.util.GeoStrings.screen16Title
        title.contains("Boundary", true) || title.contains("Land Area", true) -> com.geopulse.app.util.GeoStrings.screen17Title
        title.contains("Calendar", true) || title.contains("Sowing", true) || title.contains("Phenology", true) -> com.geopulse.app.util.GeoStrings.screen18Title
        title.contains("Operations", true) || title.contains("Machinery", true) || title.contains("Plowing", true) -> com.geopulse.app.util.GeoStrings.screen19Title
        title.contains("Fertiliz", true) || title.contains("Nutrient", true) -> com.geopulse.app.util.GeoStrings.screen20Title
        title.contains("Storage", true) || title.contains("Logistics", true) -> com.geopulse.app.util.GeoStrings.screen21Title
        title.contains("Financial", true) || title.contains("Budget", true) || title.contains("Ledger", true) -> com.geopulse.app.util.GeoStrings.screen22Title
        title.contains("Multi-Farm", true) || title.contains("Parcels", true) -> com.geopulse.app.util.GeoStrings.screen23Title
        title.contains("History", true) || title.contains("Drone", true) -> com.geopulse.app.util.GeoStrings.screen24Title
        title.contains("Carbon", true) || title.contains("Organic", true) || title.contains("Composting", true) -> com.geopulse.app.util.GeoStrings.screen25Title
        title.contains("Agronomist", true) || title.contains("Helpline", true) -> com.geopulse.app.util.GeoStrings.screen26Title
        title.contains("Commodity", true) || title.contains("Mandi", true) || title.contains("Market", true) -> com.geopulse.app.util.GeoStrings.screen27Title
        title.contains("Warning", true) || title.contains("Severe", true) || title.contains("Extreme", true) -> com.geopulse.app.util.GeoStrings.screen28Title
        title.contains("Settings", true) || title.contains("Sync", true) -> com.geopulse.app.util.GeoStrings.screen29Title
        title.contains("Privacy", true) || title.contains("Deletion", true) || title.contains("Export", true) -> com.geopulse.app.util.GeoStrings.screen30Title
        else -> title
    }
}

fun translateScreenSubtitle(subtitle: String, isTamil: Boolean): String {
    if (!isTamil) return subtitle
    return when {
        subtitle.contains("Sentinel-2", true) && subtitle.contains("optical", true) -> com.geopulse.app.util.GeoStrings.screen11Subtitle
        subtitle.contains("FAO-56", true) || subtitle.contains("water balance", true) -> com.geopulse.app.util.GeoStrings.screen12Subtitle
        subtitle.contains("litres", true) || subtitle.contains("Crop water", true) -> com.geopulse.app.util.GeoStrings.screen13Subtitle
        subtitle.contains("wind drift", true) || subtitle.contains("Hyperlocal temperature", true) -> com.geopulse.app.util.GeoStrings.screen14Subtitle
        subtitle.contains("IPM", true) || subtitle.contains("symptom", true) -> com.geopulse.app.util.GeoStrings.screen15Subtitle
        subtitle.contains("biomass", true) || subtitle.contains("NDVI-based yield", true) -> com.geopulse.app.util.GeoStrings.screen16Subtitle
        subtitle.contains("polygon", true) || subtitle.contains("acre calculation", true) -> com.geopulse.app.util.GeoStrings.screen17Subtitle
        subtitle.contains("Days after sowing", true) || subtitle.contains("seed rate", true) -> com.geopulse.app.util.GeoStrings.screen18Subtitle
        subtitle.contains("Tractor", true) || subtitle.contains("labor management", true) -> com.geopulse.app.util.GeoStrings.screen19Subtitle
        subtitle.contains("Urea", true) || subtitle.contains("dosages", true) -> com.geopulse.app.util.GeoStrings.screen20Subtitle
        subtitle.contains("drying", true) || subtitle.contains("grain", true) -> com.geopulse.app.util.GeoStrings.screen21Subtitle
        subtitle.contains("expenses", true) || subtitle.contains("Input costs", true) -> com.geopulse.app.util.GeoStrings.screen22Subtitle
        subtitle.contains("multiple agricultural parcels", true) -> com.geopulse.app.util.GeoStrings.screen23Subtitle
        subtitle.contains("trends", true) || subtitle.contains("vegetation index", true) -> com.geopulse.app.util.GeoStrings.screen24Subtitle
        subtitle.contains("vermicompost", true) || subtitle.contains("organic matter", true) -> com.geopulse.app.util.GeoStrings.screen25Subtitle
        subtitle.contains("1800-180-1551", true) || subtitle.contains("Kisan", true) -> com.geopulse.app.util.GeoStrings.screen26Subtitle
        subtitle.contains("APMC", true) || subtitle.contains("benchmark", true) -> com.geopulse.app.util.GeoStrings.screen27Subtitle
        subtitle.contains("flood risk", true) || subtitle.contains("hazard", true) -> com.geopulse.app.util.GeoStrings.screen28Subtitle
        subtitle.contains("offline", true) || subtitle.contains("cache", true) -> com.geopulse.app.util.GeoStrings.screen29Subtitle
        subtitle.contains("GDPR", true) || subtitle.contains("privacy", true) || subtitle.contains("deletion", true) -> com.geopulse.app.util.GeoStrings.screen30Subtitle
        else -> subtitle
    }
}

fun translateActionText(text: String, isTamil: Boolean): String {
    if (!isTamil) return text
    return when {
        text.contains("Return to Farm Dashboard", true) -> "பண்ணை டாஷ்போர்டுக்கு திரும்புக"
        text.contains("View Related Advisory", true) -> "தொடர்புடைய ஆலோசனையைக் காண்க"
        text.contains("Open Interactive Map", true) -> "வரைபடத்தைத் திறக்கவும்"
        text.contains("View Historical Growth Trends", true) -> "வரலாற்று வளர்ச்சிப் போக்கைக் காண்க"
        text.contains("Check Soil Hydration Status", true) -> "மண் ஈரப்பத நிலையைச் சரிபார்க்கவும்"
        text.contains("Trace Field Boundary", true) -> "வயல் எல்லையை வரைக"
        text.contains("Calculate Fertilizer Dosage", true) -> "உர அளவை கணக்கிடுக"
        text.contains("View Market Mandi Prices", true) -> "மண்டி சந்தை விலையைக் காண்க"
        text.contains("Call Kisan Helpline", true) -> "விவசாயி உதவி எண்ணை அழைக்கவும்"
        text.contains("Review Extreme Weather Warnings", true) -> "தீவிர வானிலை எச்சரிக்கைகளைக் காண்க"
        text.contains("Export Parcel GIS Data", true) -> "நில வரைபட தரவை ஏற்றுமதி செய்"
        else -> text
    }
}

@Composable
fun GeoDetailScreenContent(
    title: String,
    subtitle: String,
    icon: ImageVector,
    activity: ComponentActivity,
    primaryActionClass: Class<*>? = null,
    primaryActionText: String? = null,
    secondaryActionClass: Class<*>? = null,
    secondaryActionText: String? = null,
    nextActivityClass: Class<*>? = null,
    nextButtonText: String = "View Related Advisory"
) {
    val isTamil = com.geopulse.app.util.GeoLanguageManager.isTamil
    val localizedTitle = translateScreenTitle(title, isTamil)
    val localizedSubtitle = translateScreenSubtitle(subtitle, isTamil)
    val effectivePrimaryClass = primaryActionClass ?: nextActivityClass
    val rawPrimaryText = primaryActionText ?: nextButtonText
    val effectivePrimaryText = translateActionText(rawPrimaryText, isTamil)
    val effectiveSecondaryText = secondaryActionText?.let { translateActionText(it, isTamil) }

    var visible by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        visible = true
    }

    Box(modifier = Modifier.fillMaxSize().statusBarsPadding()) {
        Scaffold(
            topBar = {
                GeoTopBar(
                    title = localizedTitle,
                    subtitle = localizedSubtitle,
                    onBackClick = {
                        activity.finish()
                    }
                )
            },
            containerColor = MaterialTheme.colorScheme.background
        ) { padding ->
            BoxWithConstraints(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentAlignment = Alignment.TopCenter
            ) {
                val isTablet = maxWidth > 600.dp
                val contentWidth = if (isTablet) 600.dp else maxWidth
                val horizontalPadding = if (maxWidth < 360.dp) 12.dp else 16.dp
                val heroGradient = remember {
                    Brush.linearGradient(colors = listOf(GradientHeroStart, GradientHeroMid, GradientHeroEnd))
                }

                AnimatedVisibility(
                    visible = visible,
                    enter = fadeIn(animationSpec = tween(350)) + slideInVertically(animationSpec = tween(350), initialOffsetY = { 20 })
                ) {
                    LazyColumn(
                        modifier = Modifier
                            .width(contentWidth)
                            .fillMaxHeight(),
                        contentPadding = PaddingValues(
                            start = horizontalPadding,
                            end = horizontalPadding,
                            top = 12.dp,
                            bottom = 120.dp
                        ),
                        verticalArrangement = Arrangement.spacedBy(14.dp),
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        // Specific Interactive Layperson Satellite Module matching this screen
                        item {
                            val searchTarget = "$title $localizedTitle"
                            when {
                                searchTarget.contains("Notification", true) || searchTarget.contains("Alert", true) || searchTarget.contains("Warning", true) || searchTarget.contains("அறிவிப்பு", true) || searchTarget.contains("எச்சரிக்கை", true) -> NotificationCenterModule()
                                searchTarget.contains("Vegetation", true) || searchTarget.contains("Crop Health", true) || searchTarget.contains("பயிர் நலம்", true) || searchTarget.contains("பசுமை", true) -> VegetationHealthModule()
                                searchTarget.contains("Soil Moisture", true) || searchTarget.contains("மண் ஈரப்பதம்", true) -> SoilMoistureModule()
                                searchTarget.contains("Watering", true) || searchTarget.contains("Irrigation", true) || searchTarget.contains("பாசனம்", true) || searchTarget.contains("நீர்", true) -> IrrigationTimingModule()
                                searchTarget.contains("Weather", true) || searchTarget.contains("Radar", true) || searchTarget.contains("Spraying", true) || searchTarget.contains("வானிலை", true) || searchTarget.contains("தெளி", true) -> WeatherSprayingModule()
                                searchTarget.contains("Pest", true) || searchTarget.contains("Disease", true) || searchTarget.contains("பூச்சி", true) || searchTarget.contains("நோய்", true) -> PestAdvisoryModule()
                                searchTarget.contains("Yield", true) || searchTarget.contains("Harvest Estimator", true) || searchTarget.contains("விளைச்சல்", true) || searchTarget.contains("மகசூல்", true) -> YieldEstimatorModule()
                                searchTarget.contains("Boundary", true) || searchTarget.contains("Land Area", true) || searchTarget.contains("எல்லை", true) || searchTarget.contains("நிலப்பரப்பு", true) -> FieldBoundaryModule()
                                searchTarget.contains("Calendar", true) || searchTarget.contains("Stages", true) || searchTarget.contains("Sensor", true) || searchTarget.contains("நாள்காட்டி", true) || searchTarget.contains("விதைப்பு", true) -> CropCalendarModule()
                                searchTarget.contains("Operations", true) || searchTarget.contains("Plowing", true) || searchTarget.contains("Machinery", true) || searchTarget.contains("பணிகள்", true) || searchTarget.contains("உழவு", true) || searchTarget.contains("இயந்திர", true) -> FieldOperationModule()
                                searchTarget.contains("Fertiliz", true) || searchTarget.contains("Nutrient", true) || searchTarget.contains("உரம்", true) || searchTarget.contains("ஊட்டச்சத்து", true) -> FertilizationPlanModule()
                                searchTarget.contains("Storage", true) || searchTarget.contains("Harvest Logistics", true) || searchTarget.contains("Harvest Preparation", true) || searchTarget.contains("சேமிப்பு", true) || searchTarget.contains("அறுவடை", true) -> HarvestStorageModule()
                                searchTarget.contains("Financial", true) || searchTarget.contains("Budget", true) || searchTarget.contains("வரவு", true) || searchTarget.contains("செலவு", true) -> FarmBudgetModule()
                                searchTarget.contains("Multi-Farm", true) || searchTarget.contains("Parcels", true) || searchTarget.contains("My Land", true) || searchTarget.contains("வயல்", true) || searchTarget.contains("நிலங்கள்", true) -> MyFieldsModule()
                                searchTarget.contains("Drone", true) || searchTarget.contains("History", true) || searchTarget.contains("வரலாற்று", true) -> SatelliteHistoryModule()
                                searchTarget.contains("Carbon", true) || searchTarget.contains("Organic", true) || searchTarget.contains("Composting", true) || searchTarget.contains("இயற்கை", true) || searchTarget.contains("கரிம", true) -> OrganicSoilModule()
                                searchTarget.contains("Agronomist", true) || searchTarget.contains("Helpline", true) || searchTarget.contains("உதவி", true) || searchTarget.contains("வல்லுநர்", true) -> AgronomistChatModule()
                                searchTarget.contains("Commodity", true) || searchTarget.contains("Mandi", true) || searchTarget.contains("Market", true) || searchTarget.contains("மண்டி", true) || searchTarget.contains("சந்தை", true) || searchTarget.contains("விலை", true) -> MarketCommodityModule()
                                searchTarget.contains("Settings", true) || searchTarget.contains("Sync", true) || searchTarget.contains("Appearance", true) || searchTarget.contains("GIS", true) || searchTarget.contains("Basemap", true) || searchTarget.contains("அமைப்புகள்", true) || searchTarget.contains("சேமிப்பு", true) -> {
                                    AppSettingsSyncModule()
                                    Spacer(modifier = Modifier.height(14.dp))
                                    MapConfigurationModule()
                                }
                                searchTarget.contains("Privacy", true) || searchTarget.contains("Deletion", true) || searchTarget.contains("Export", true) || searchTarget.contains("பாதுகாப்பு", true) || searchTarget.contains("உரிமைகள்", true) || searchTarget.contains("நீக்கம்", true) -> DataPrivacyDeletionModule()
                                else -> GenericFarmerModule(localizedTitle)
                            }
                        }

                        // Contextual Primary Action Button
                        if (effectivePrimaryClass != null) {
                            item {
                                Spacer(modifier = Modifier.height(2.dp))
                                Button(
                                    onClick = {
                                        activity.startActivity(Intent(activity, effectivePrimaryClass))
                                    },
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .height(52.dp),
                                    shape = RoundedCornerShape(14.dp),
                                    colors = ButtonDefaults.buttonColors(
                                        containerColor = MaterialTheme.colorScheme.primary,
                                        contentColor = Color.White
                                    )
                                ) {
                                    Text(effectivePrimaryText, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                                }
                            }
                        }

                        // Contextual Secondary Action Button (Optional)
                        if (secondaryActionClass != null && effectiveSecondaryText != null) {
                            item {
                                val isDark = ThemePreferences.isDarkTheme
                                val secColor = if (isDark) LimeAccent else LeafGreen
                                OutlinedButton(
                                    onClick = {
                                        activity.startActivity(Intent(activity, secondaryActionClass))
                                    },
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .height(52.dp),
                                    shape = RoundedCornerShape(14.dp),
                                    colors = ButtonDefaults.outlinedButtonColors(contentColor = secColor),
                                    border = BorderStroke(1.5.dp, secColor.copy(alpha = 0.7f))
                                ) {
                                    Text(effectiveSecondaryText, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                                }
                            }
                        }

                        // Bottom Spacing for floating dock or navigation bars
                        item {
                            Spacer(modifier = Modifier.height(8.dp))
                        }
                    }
                }
            }
        }
    }
}

// -------------------------------------------------------------
// Agricultural Intelligence & Data Classification Badges
// -------------------------------------------------------------
private data class ClassificationBadgeConfig(
    val bg: Color,
    val fg: Color,
    val labelEn: String,
    val labelTa: String
)

@Composable
fun DataClassificationBadge(
    classification: String,
    modifier: Modifier = Modifier
) {
    val isTamil = com.geopulse.app.util.GeoLanguageManager.isTamil
    val config = when (classification.uppercase()) {
        "OBSERVED" -> ClassificationBadgeConfig(
            bg = Color(0xFF1B3B1B),
            fg = LimeAccent,
            labelEn = "OBSERVED",
            labelTa = "நேரடி செயற்கைக்கோள் பார்வை"
        )
        "DERIVED" -> ClassificationBadgeConfig(
            bg = Color(0xFF102830),
            fg = CyanAccent,
            labelEn = "DERIVED",
            labelTa = "கணக்கிடப்பட்ட பதிவு"
        )
        "ESTIMATED" -> ClassificationBadgeConfig(
            bg = Color(0xFF382510),
            fg = GoldAccent,
            labelEn = "ESTIMATED (FAO-56)",
            labelTa = "மாதிரி மதிப்பீடு"
        )
        "FORECAST" -> ClassificationBadgeConfig(
            bg = Color(0xFF281E3B),
            fg = Color(0xFFB388FF),
            labelEn = "NWP FORECAST",
            labelTa = "வானிலை மாதிரி"
        )
        "RULE_BASED_SCREENING" -> ClassificationBadgeConfig(
            bg = Color(0xFF281E3B),
            fg = Color(0xFFB388FF),
            labelEn = "RISK SCREENING",
            labelTa = "அபாய மதிப்பீடு"
        )
        else -> ClassificationBadgeConfig(
            bg = Color(0xFF382510),
            fg = GoldAccent,
            labelEn = "ESTIMATED GUIDE",
            labelTa = "மதிப்பீட்டு வழிகாட்டி"
        )
    }

    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(6.dp),
        color = config.bg,
        border = BorderStroke(1.dp, config.fg.copy(alpha = 0.5f))
    ) {
        Text(
            text = if (isTamil) config.labelTa else config.labelEn,
            color = config.fg,
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
        )
    }
}

@Composable
fun FieldIntelligenceSummaryCard(
    intelligence: FieldIntelligenceDto,
    modifier: Modifier = Modifier
) {
    val isTamil = com.geopulse.app.util.GeoLanguageManager.isTamil
    val isDark = ThemePreferences.isDarkTheme
    val langKey = if (isTamil) "ta" else "en"
    val dashboard = intelligence.bilingualDashboard?.get(langKey) ?: emptyMap()
    val fallback = intelligence.satelliteFallbackStatus

    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = if (isDark) DarkSurface else Color(0xFFF7FBF7)
        ),
        border = BorderStroke(
            1.dp,
            if (fallback.activeFallback) GoldAccent.copy(alpha = 0.6f) else LeafGreen.copy(alpha = 0.4f)
        )
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = if (isTamil) "விவசாய நுண்ணறிவு & தரவு நிலை" else "Agricultural Intelligence & Data Status",
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Bold,
                    color = if (isDark) TextLight else DarkBackground
                )
                DataClassificationBadge(classification = fallback.classification)
            }

            Spacer(modifier = Modifier.height(10.dp))

            if (fallback.activeFallback) {
                Text(
                    text = if (isTamil) "செயற்கைக்கோள் தரவு மாற்று வழி: ${fallback.fallbackMechanism}"
                           else "Satellite Fallback Active: ${fallback.fallbackMechanism}",
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Medium,
                    color = GoldAccent
                )
                Spacer(modifier = Modifier.height(6.dp))
            }

            dashboard["irrigation_demand"]?.let { demand ->
                Text(
                    text = demand,
                    fontSize = 13.sp,
                    color = if (isDark) TextMuted else Color(0xFF334433),
                    lineHeight = 18.sp
                )
            }

            Spacer(modifier = Modifier.height(4.dp))

            dashboard["crop_growth_stage"]?.let { growth ->
                Text(
                    text = growth,
                    fontSize = 13.sp,
                    color = if (isDark) TextMuted else Color(0xFF334433),
                    lineHeight = 18.sp
                )
            }
        }
    }
}


