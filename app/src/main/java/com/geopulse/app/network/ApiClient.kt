package com.geopulse.app.network

import com.geopulse.app.BuildConfig
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

object ApiClient {
    const val DEFAULT_PRODUCTION_URL = "https://api.geopulse.app/"
    const val DEFAULT_DEV_LOOPBACK = "http://127.0.0.1:8000/"
    private const val PREFS_NETWORK = "geopulse_network_config"
    private const val KEY_BASE_URL = "configured_base_url"

    // Release builds must never default to a loopback/cleartext host.
    var baseUrl: String = if (BuildConfig.DEBUG) DEFAULT_DEV_LOOPBACK else DEFAULT_PRODUCTION_URL
        set(value) {
            field = if (value.endsWith("/")) value else "$value/"
            retrofitInstance = null
            apiServiceInstance = null
        }

    @Volatile
    private var appContext: android.content.Context? = null

    fun initFromContext(context: android.content.Context) {
        appContext = context.applicationContext
        try {
            val prefs = context.getSharedPreferences(PREFS_NETWORK, android.content.Context.MODE_PRIVATE)
            val saved = prefs.getString(KEY_BASE_URL, null)
            if (!saved.isNullOrBlank() && (BuildConfig.DEBUG || saved.startsWith("https://"))) {
                baseUrl = saved
            }
        } catch (_: Exception) {}
        try {
            UserSession.initSession(context)
        } catch (_: Exception) {}
    }

    /**
     * Persist a user-supplied API base URL.
     *
     * Debug builds accept http:// loopback/LAN hosts. Release builds accept only
     * HTTPS and fail explicitly (return false) for any cleartext URL, so a
     * release APK cannot be pointed at an insecure backend.
     */
    fun setAndPersistBaseUrl(context: android.content.Context, url: String): Boolean {
        val trimmed = url.trim()
        if (trimmed.isEmpty()) return false

        val withScheme = when {
            trimmed.startsWith("http://") || trimmed.startsWith("https://") -> trimmed
            BuildConfig.DEBUG -> "http://$trimmed"
            else -> "https://$trimmed"
        }
        val formattedUrl = if (withScheme.endsWith("/")) withScheme else "$withScheme/"

        if (!BuildConfig.DEBUG && !formattedUrl.startsWith("https://")) {
            return false
        }

        baseUrl = formattedUrl
        appContext = context.applicationContext
        try {
            context.getSharedPreferences(PREFS_NETWORK, android.content.Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_BASE_URL, formattedUrl)
                .apply()
        } catch (_: Exception) {}
        return true
    }

    @Volatile
    var authToken: String? = null

    private val _sessionExpired = kotlinx.coroutines.flow.MutableSharedFlow<Unit>(extraBufferCapacity = 1)
    val sessionExpired: kotlinx.coroutines.flow.SharedFlow<Unit> = _sessionExpired

    private var retrofitInstance: Retrofit? = null
    private var apiServiceInstance: GeoPulseApiService? = null

    private fun getOkHttpClient(): OkHttpClient {
        val logging = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BASIC
        }
        return OkHttpClient.Builder()
            .addInterceptor { chain ->
                val original = chain.request()
                val requestBuilder = original.newBuilder()
                val token = authToken ?: appContext?.let { UserSession.getToken(it) }
                val hadAuth = !token.isNullOrBlank()
                token?.let {
                    requestBuilder.header("Authorization", "Bearer $it")
                }
                val response = chain.proceed(requestBuilder.build())
                val path = original.url.encodedPath
                if (response.code == 401 && hadAuth && !path.contains("/auth/")) {
                    authToken = null
                    appContext?.let { ctx ->
                        try {
                            UserSession.clearSession(ctx)
                        } catch (_: Exception) {}
                    }
                    _sessionExpired.tryEmit(Unit)
                }
                response
            }
            .addInterceptor(logging)
            .connectTimeout(12, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .build()
    }

    private fun getRetrofit(): Retrofit {
        return retrofitInstance ?: synchronized(this) {
            retrofitInstance ?: Retrofit.Builder()
                .baseUrl(baseUrl)
                .client(getOkHttpClient())
                .addConverterFactory(GsonConverterFactory.create())
                .build().also { retrofitInstance = it }
        }
    }

    val service: GeoPulseApiService
        get() = apiServiceInstance ?: synchronized(this) {
            apiServiceInstance ?: getRetrofit().create(GeoPulseApiService::class.java).also {
                apiServiceInstance = it
            }
        }
}
