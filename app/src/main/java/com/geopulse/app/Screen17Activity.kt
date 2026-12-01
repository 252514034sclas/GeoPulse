package com.geopulse.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Map
import com.geopulse.app.ui.theme.GeoPulseTheme

class Screen17Activity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
            GeoPulseTheme {
                GeoDetailScreenContent(
                    title = if (isTa) "வயல் எல்லை & GPS பலகோண அளவீடு" else "Field Boundary & GPS Polygon Survey",
                    subtitle = if (isTa) "உங்கள் வயலின் GPS எல்லை, சுற்றளவு மற்றும் பரப்பளவைப் பார்க்கவும்." else "Survey parcel GPS vertices, perimeter, and verified parcel acreage.",
                    icon = Icons.Default.Map,
                    activity = this,
                    primaryActionClass = Screen7Activity::class.java,
                    primaryActionText = if (isTa) "பண்ணை முகப்புக்குத் திரும்பு" else "Return to Farm Dashboard"
                )
            }
        }
    }
}
