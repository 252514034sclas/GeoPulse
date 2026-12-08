package com.geopulse.app.notifications

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import com.geopulse.app.MainActivity
import com.geopulse.app.R
import com.geopulse.app.network.ApiClient
import com.geopulse.app.network.DeviceRegisterRequestDto
import com.geopulse.app.network.DeviceUnregisterRequestDto
import com.geopulse.app.network.UserSession
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class GeoPulseFirebaseMessagingService : FirebaseMessagingService() {

    companion object {
        private const val TAG = "GeoPulseFCM"
        const val PREFS_FCM = "geopulse_fcm_prefs"
        const val KEY_FCM_TOKEN = "fcm_device_token"

        const val CHANNEL_CRITICAL = "geopulse_critical"
        const val CHANNEL_WEATHER = "geopulse_weather"
        const val CHANNEL_IRRIGATION = "geopulse_irrigation"
        const val CHANNEL_CROP_HEALTH = "geopulse_crop_health"
        const val CHANNEL_AGRONOMY = "geopulse_agronomy"

        fun resolveTargetScreen(category: String?, fieldId: Int?): String {
            return when (category?.trim()?.lowercase()) {
                "irrigation" -> "Screen13Activity"
                "rain", "rain_forecast", "rainforecast" -> "Screen14Activity"
                "crophealth", "crop_health", "vegetation" -> "Screen11Activity"
                "soilmoisture", "soil_moisture" -> "Screen12Activity"
                "spraying", "spray_safety" -> "Screen14Activity"
                "sowing", "cropstage", "crop_stage", "agronomy" -> "Screen18Activity"
                "severeweather", "severe_weather", "critical", "heatwave", "wind", "windalert", "warning", "weather" -> "Screen28Activity"
                else -> if (fieldId != null && fieldId > 0) "Screen13Activity" else "Screen28Activity"
            }
        }

        /**
         * Pure authorization check ensuring confidential FCM payloads are never
         * persisted or shown when logged out or targeted at a different user ID.
         */
        fun shouldAcceptIncomingPush(
            isLoggedIn: Boolean,
            sessionUserId: Int,
            payloadTargetUserId: Int?
        ): Boolean {
            if (!isLoggedIn || sessionUserId <= 0) return false
            if (payloadTargetUserId != null && payloadTargetUserId > 0 && payloadTargetUserId != sessionUserId) {
                return false
            }
            return true
        }

        fun getSavedToken(context: Context): String? {
            return context.getSharedPreferences(PREFS_FCM, Context.MODE_PRIVATE)
                .getString(KEY_FCM_TOKEN, null)
        }

        fun saveTokenLocally(context: Context, token: String) {
            context.getSharedPreferences(PREFS_FCM, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_FCM_TOKEN, token)
                .apply()
        }

        @Volatile
        private var lastRegisteredKey: String? = null
        @Volatile
        private var lastRegisteredAtMs: Long = 0L

        fun registerDeviceWithBackend(context: Context, token: String) {
            saveTokenLocally(context, token)
            val authToken = UserSession.getToken(context)
            if (authToken.isNullOrEmpty()) {
                Log.d(TAG, "User not authenticated yet. Deferred device token registration.")
                return
            }

            val dedupeKey = "${authToken.takeLast(12)}:$token"
            val nowMs = System.currentTimeMillis()
            synchronized(this) {
                if (dedupeKey == lastRegisteredKey && (nowMs - lastRegisteredAtMs) < 5_000L) {
                    return
                }
                lastRegisteredKey = dedupeKey
                lastRegisteredAtMs = nowMs
            }

            CoroutineScope(Dispatchers.IO).launch {
                try {
                    val api = ApiClient.service
                    val req = DeviceRegisterRequestDto(
                        fcmToken = token,
                        deviceType = "android",
                        deviceName = "${Build.MANUFACTURER} ${Build.MODEL}",
                        appVersion = "1.0.0"
                    )
                    val response = api.registerDevice(req)
                    if (response.isSuccessful) {
                        Log.i(TAG, "Device token registered with backend successfully: ${response.body()?.message}")
                    } else {
                        Log.w(TAG, "Device token registration returned error: ${response.code()} ${response.errorBody()?.string()}")
                    }
                } catch (e: Exception) {
                    Log.e(TAG, "Failed to register device token with backend: ${e.message}")
                }
            }
        }

        fun unregisterDeviceWithBackend(
            context: Context,
            onFinished: () -> Unit = {}
        ) {
            val fcmToken = getSavedToken(context)?.takeIf { it.isNotBlank() }
            val authToken = UserSession.getToken(context)
            if (fcmToken == null || authToken.isNullOrEmpty()) {
                onFinished()
                return
            }

            CoroutineScope(Dispatchers.IO).launch {
                try {
                    val response = ApiClient.service.unregisterDevice(
                        DeviceUnregisterRequestDto(fcmToken = fcmToken)
                    )
                    if (response.isSuccessful) {
                        Log.i(TAG, "Device token deactivated on backend upon sign-out.")
                    } else {
                        Log.w(TAG, "Device token unregister returned HTTP ${response.code()}")
                    }
                } catch (e: Exception) {
                    Log.w(TAG, "Failed to unregister device token: ${e.message}")
                } finally {
                    CoroutineScope(Dispatchers.Main).launch {
                        onFinished()
                    }
                }
            }
        }

        fun createNotificationChannels(context: Context) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                val notificationManager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

                val criticalChannel = NotificationChannel(
                    CHANNEL_CRITICAL,
                    "Critical Farm Alerts",
                    NotificationManager.IMPORTANCE_HIGH
                ).apply {
                    description = "Severe weather warnings, heatwave, storm, high winds and emergency agricultural alerts"
                    enableVibration(true)
                    enableLights(true)
                    lightColor = android.graphics.Color.RED
                }

                val weatherChannel = NotificationChannel(
                    CHANNEL_WEATHER,
                    "Weather Alerts",
                    NotificationManager.IMPORTANCE_HIGH
                ).apply {
                    description = "Rain forecasts, wind squalls, spray safety windows & microclimate warnings"
                    enableVibration(true)
                }

                val irrigationChannel = NotificationChannel(
                    CHANNEL_IRRIGATION,
                    "Irrigation Reminders",
                    NotificationManager.IMPORTANCE_DEFAULT
                ).apply {
                    description = "FAO-56 Soil Moisture & Water Balance Irrigation Recommendations"
                    enableVibration(true)
                }

                val cropHealthChannel = NotificationChannel(
                    CHANNEL_CROP_HEALTH,
                    "Crop Health Updates",
                    NotificationManager.IMPORTANCE_DEFAULT
                ).apply {
                    description = "Copernicus Sentinel-2 NDVI canopy vigor and vegetation stress updates"
                }

                val agronomyChannel = NotificationChannel(
                    CHANNEL_AGRONOMY,
                    "Farming Activity Reminders",
                    NotificationManager.IMPORTANCE_DEFAULT
                ).apply {
                    description = "Phenological crop stage, split fertilizer & scheduled field inspection tasks"
                }

                notificationManager.createNotificationChannels(listOf(
                    criticalChannel,
                    weatherChannel,
                    irrigationChannel,
                    cropHealthChannel,
                    agronomyChannel
                ))
            }
        }
    }

    override fun onCreate() {
        super.onCreate()
        createNotificationChannels(this)
    }

    override fun onNewToken(token: String) {
        super.onNewToken(token)
        Log.i(TAG, "New FCM device registration token received: ${token.take(20)}...")
        registerDeviceWithBackend(applicationContext, token)
    }

    override fun onMessageReceived(remoteMessage: RemoteMessage) {
        super.onMessageReceived(remoteMessage)
        Log.i(TAG, "FCM Push notification received from: ${remoteMessage.from}")

        val data = remoteMessage.data
        val currentUserId = UserSession.getUserId(applicationContext)
        val targetUserId = data["target_user_id"]?.toIntOrNull() ?: data["user_id"]?.toIntOrNull()
        if (!shouldAcceptIncomingPush(
                isLoggedIn = UserSession.isLoggedIn(applicationContext),
                sessionUserId = currentUserId,
                payloadTargetUserId = targetUserId
            )
        ) {
            Log.i(TAG, "Blocked incoming FCM push notification for unauthenticated or mismatched session.")
            return
        }

        val isTamil = UserSession.getLanguage(applicationContext) == "ta"

        val title = if (isTamil && !data["title_ta"].isNullOrBlank()) {
            data["title_ta"]!!
        } else {
            data["title_en"]?.takeIf { it.isNotBlank() }
                ?: remoteMessage.notification?.title
                ?: data["title"]
                ?: if (isTamil) "GeoPulse வேளாண் ஆலோசனை" else "GeoPulse Farm Advisory"
        }

        val body = if (isTamil && !data["message_ta"].isNullOrBlank()) {
            data["message_ta"]!!
        } else {
            data["message_en"]?.takeIf { it.isNotBlank() }
                ?: remoteMessage.notification?.body
                ?: data["message"]
                ?: if (isTamil) "புதிய வயல் மேலாண்மை தகவல் பெறப்பட்டது." else "New agricultural field advisory received."
        }

        val category = data["category"] ?: "Agronomy"
        val priority = data["priority"] ?: "HIGH"
        val fieldIdStr = data["field_id"]
        val fieldId = fieldIdStr?.toIntOrNull()
        val notifIdStr = data["notification_id"] ?: System.currentTimeMillis().toString()
        val notifId = notifIdStr.hashCode()

        val geoNotif = GeoNotification(
            id = notifIdStr,
            title = title,
            message = body,
            timestamp = "Just now",
            isRead = false,
            priority = priority,
            category = category,
            fieldId = fieldId,
            fieldName = data["field_name"],
            actionNeeded = data["action_needed"],
            recommendedDatetime = data["recommended_datetime"],
            inputQuantity = data["input_quantity"],
            reason = data["reason"],
            confidence = data["confidence"]
        )

        // Store notification in repository bound to the authenticated user
        NotificationRepository.addNotification(geoNotif, ownerUserId = currentUserId)

        // Display system status bar notification
        displaySystemNotification(
            notificationId = notifId,
            title = title,
            body = body,
            category = category,
            fieldId = fieldId,
            priority = priority
        )
    }

    private fun displaySystemNotification(
        notificationId: Int,
        title: String,
        body: String,
        category: String,
        fieldId: Int?,
        priority: String
    ) {
        val channelId = when {
            priority.equals("CRITICAL", ignoreCase = true) ||
            category.equals("Critical", ignoreCase = true) ||
            category.equals("SevereWeather", ignoreCase = true) -> CHANNEL_CRITICAL
            category.equals("Weather", ignoreCase = true) ||
            category.equals("Spraying", ignoreCase = true) ||
            category.equals("WindAlert", ignoreCase = true) ||
            category.equals("HeatWave", ignoreCase = true) ||
            category.equals("Thunderstorm", ignoreCase = true) ||
            category.equals("Flood", ignoreCase = true) -> CHANNEL_WEATHER
            category.equals("Irrigation", ignoreCase = true) -> CHANNEL_IRRIGATION
            category.equals("CropHealth", ignoreCase = true) -> CHANNEL_CROP_HEALTH
            else -> CHANNEL_AGRONOMY
        }

        // Explicit notification destination mapping
        val targetScreen = resolveTargetScreen(category, fieldId)

        // Tap deep link intent with single-top flags to prevent duplicate activity stacks
        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP
            putExtra("TARGET_SCREEN", targetScreen)
            putExtra("FIELD_ID", fieldId ?: -1)
            putExtra("NOTIFICATION_ID", notificationId)
            putExtra("NOTIFICATION_CATEGORY", category)
            putExtra("NOTIFICATION_PRIORITY", priority)
        }

        val pendingIntent = PendingIntent.getActivity(
            this,
            notificationId,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val isHighPriority = priority.equals("HIGH", ignoreCase = true) || priority.equals("CRITICAL", ignoreCase = true)
        val defaultSoundUri = android.media.RingtoneManager.getDefaultUri(android.media.RingtoneManager.TYPE_NOTIFICATION)

        val builder = NotificationCompat.Builder(this, channelId)
            .setSmallIcon(R.drawable.ic_stat_geopulse_leaf)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setColor(0xFF2E7D32.toInt())
            .setAutoCancel(true)
            .setContentIntent(pendingIntent)
            .setSound(defaultSoundUri)
            .setVibrate(longArrayOf(0, 300, 200, 300))
            .setPriority(
                if (isHighPriority) NotificationCompat.PRIORITY_HIGH
                else NotificationCompat.PRIORITY_DEFAULT
            )

        try {
            NotificationManagerCompat.from(this).notify(notificationId, builder.build())
        } catch (se: SecurityException) {
            Log.w(TAG, "Notification permission not granted: ${se.message}")
        }
    }
}
