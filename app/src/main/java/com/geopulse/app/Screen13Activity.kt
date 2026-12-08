package com.geopulse.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Water
import com.geopulse.app.ui.theme.GeoPulseTheme

class Screen13Activity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val isTa = com.geopulse.app.util.GeoLanguageManager.isTamil
            GeoPulseTheme {
                GeoDetailScreenContent(
                    title = if (isTa) "துல்லிய நீர்ப்பாசன வழிகாட்டி" else "Safe Watering Timing Guide",
                    subtitle = if (isTa) "மண் ஈரப்பதம் மற்றும் மழை முன்னறிவிப்பு அடிப்படையிலான பாசன ஆலோசனை." else "Practical irrigation advice based on satellite moisture and rainfall forecast to avoid water waste.",
                    icon = Icons.Default.Water,
                    activity = this,
                    primaryActionClass = Screen14Activity::class.java,
                    primaryActionText = if (isTa) "மழை & தெளிப்பு முன்னறிவிப்பைப் பார்க்க" else "View Rain & Spray Forecast"
                )
            }
        }
    }
}
