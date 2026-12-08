package com.geopulse.app

import com.geopulse.app.network.FieldCreateOutcome
import com.geopulse.app.network.FieldDto
import com.geopulse.app.network.GeoPulseApiService
import com.geopulse.app.network.GeoPulseRepository
import com.geopulse.app.network.UserSession
import com.geopulse.app.notifications.GeoNotification
import com.geopulse.app.notifications.GeoPulseFirebaseMessagingService
import com.geopulse.app.notifications.NotificationRepository
import kotlinx.coroutines.runBlocking
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Response
import java.lang.reflect.Proxy

class SecurityAndFieldIntegrityTest {

    @Test
    fun testArbitraryFieldIdRejectedWhenNotOwned() {
        val ownedFieldIds = setOf(10, 20, 30)
        val arbitraryUntrustedId = 9999

        // 1. Ownership check must reject arbitrary ID
        val isOwned = UserSession.validateFieldOwnership(arbitraryUntrustedId, ownedFieldIds)
        assertFalse("Arbitrary field ID 9999 must be rejected as unowned", isOwned)

        // 2. Sanitization must preserve existing valid selected field and not replace with untrusted ID
        val sanitized = UserSession.sanitizeSelectedFieldId(
            requestedId = arbitraryUntrustedId,
            ownedIds = ownedFieldIds,
            currentSelectedId = 10
        )
        assertEquals("Existing valid selected field 10 must be preserved", 10, sanitized)
    }

    @Test
    fun testCrossAccountFieldIdDoesNotOverwriteSelectedField() {
        val userAOwnedFields = setOf(101, 102)
        val userBTargetField = 205 // Belonging to User B
        val currentUserASelection = 101

        // 1. Cross-account ID check
        assertFalse(
            "User B's field ID 205 must be rejected for User A",
            UserSession.validateFieldOwnership(userBTargetField, userAOwnedFields)
        )

        // 2. Attempt to select User B's field must fail and retain User A's selection
        val sanitized = UserSession.sanitizeSelectedFieldId(
            requestedId = userBTargetField,
            ownedIds = userAOwnedFields,
            currentSelectedId = currentUserASelection
        )
        assertEquals("User A's selected field must remain 101", 101, sanitized)
    }

    @Test
    fun testEmptyFieldFarmerHandledSafely() {
        val zeroFields = emptySet<Int>()

        // When user has zero fields, any field ID is rejected
        assertFalse("No field can be owned when user has 0 fields", UserSession.validateFieldOwnership(1, zeroFields))

        val sanitized = UserSession.sanitizeSelectedFieldId(
            requestedId = 1,
            ownedIds = zeroFields,
            currentSelectedId = null
        )
        assertNull("Selected field must be null when user owns zero fields", sanitized)
    }

    @Test
    fun testDestinationAllowlistRejectsInvalidDestinations() {
        // Valid screens must all be accepted
        val sampleValidScreens = listOf(
            "Screen7Activity", "Screen8Activity", "Screen9Activity", "Screen10Activity",
            "Screen11Activity", "Screen12Activity", "Screen13Activity", "Screen14Activity",
            "Screen17Activity", "Screen23Activity", "Screen27Activity", "Screen30Activity",
            "WelcomeActivity", "LoginActivity", "SplashActivity"
        )
        for (screen in sampleValidScreens) {
            assertTrue("Allowlist must accept legitimate screen $screen", MainActivity.isDestinationAllowed(screen))
        }

        // Malicious or arbitrary targets must be rejected
        val attackTargets = listOf(
            "com.attacker.MaliciousActivity",
            "AdminSettingsActivity",
            "Screen99Activity",
            "../secret/file",
            "",
            "   ",
            null
        )
        for (attack in attackTargets) {
            assertFalse("Allowlist must strictly reject unauthorized target '$attack'", MainActivity.isDestinationAllowed(attack))
        }
    }

    @Test
    fun testProtectedDestinationsRequireAuthentication() {
        // Public screens
        assertTrue("WelcomeActivity is public", MainActivity.isPublicDestination("WelcomeActivity"))
        assertTrue("LoginActivity is public", MainActivity.isPublicDestination("LoginActivity"))
        assertTrue("SplashActivity is public", MainActivity.isPublicDestination("SplashActivity"))

        // Protected screens (agricultural hubs and features)
        val protectedScreens = listOf(
            "Screen7Activity", "Screen8Activity", "Screen11Activity",
            "Screen12Activity", "Screen13Activity", "Screen17Activity",
            "Screen23Activity", "Screen27Activity", "Screen30Activity"
        )
        for (screen in protectedScreens) {
            assertFalse("Screen $screen must be protected and require authentication", MainActivity.isPublicDestination(screen))
        }
    }

    @Test
    fun testIntentExtrasSanitizationStripsAuthTokens() {
        val untrustedExtras: Map<String, Any?> = mapOf(
            "auth_token" to "malicious_spoofed_jwt_token",
            "token" to "stolen_bearer_token",
            "user_id" to 42,
            "password" to "injected_credential",
            "email" to "attacker@evil.com",
            "api_key" to "untrusted_key",
            "IS_LOGGED_IN" to true,
            "TARGET_SCREEN" to "Screen13Activity",
            "FIELD_ID" to 101,
            "NOTIFICATION_CATEGORY" to "Irrigation"
        )

        val sanitized = MainActivity.sanitizeIntentExtras(untrustedExtras)

        // Sensitive auth keys must be purged
        assertFalse("auth_token must be purged", sanitized.containsKey("auth_token"))
        assertFalse("token must be purged", sanitized.containsKey("token"))
        assertFalse("user_id must be purged", sanitized.containsKey("user_id"))
        assertFalse("password must be purged", sanitized.containsKey("password"))
        assertFalse("email must be purged", sanitized.containsKey("email"))
        assertFalse("api_key must be purged", sanitized.containsKey("api_key"))
        assertFalse("IS_LOGGED_IN must be purged", sanitized.containsKey("IS_LOGGED_IN"))

        // Legitimate navigation data must be preserved
        assertEquals("Screen13Activity", sanitized["TARGET_SCREEN"])
        assertEquals(101, sanitized["FIELD_ID"])
        assertEquals("Irrigation", sanitized["NOTIFICATION_CATEGORY"])
    }

    @Test
    fun testBuiltUp422RejectionParsedIntoValidationRejectedOutcome() {
        val errJson = """
            {
              "detail": {
                "code": "LAND_BUILT_UP",
                "message": "Built-up property detected",
                "validation": {
                  "status": "BUILT_UP",
                  "is_agricultural_valid": false,
                  "can_register": false,
                  "confidence_level": "HIGH",
                  "building_count": 7,
                  "built_up_pct": 84.5,
                  "title": "⚠️ This doesn't appear to be agricultural land.",
                  "farmer_message": "⚠️ This doesn't appear to be agricultural land. Buildings detected."
                }
              }
            }
        """.trimIndent()

        val fakeApi = Proxy.newProxyInstance(
            GeoPulseApiService::class.java.classLoader,
            arrayOf(GeoPulseApiService::class.java)
        ) { _, method, _ ->
            if (method.name == "createDrawnField") {
                Response.error<FieldDto>(422, errJson.toResponseBody("application/json".toMediaType()))
            } else {
                throw UnsupportedOperationException("Unexpected call: ${method.name}")
            }
        } as GeoPulseApiService

        val repo = GeoPulseRepository(fakeApi)
        val outcome = runBlocking {
            repo.createValidatedDrawnField("Urban Plot", "Paddy", "POLYGON((80.23 13.04, 80.24 13.04, 80.24 13.05, 80.23 13.04))")
        }

        assertTrue("Expected ValidationRejected outcome", outcome is FieldCreateOutcome.ValidationRejected)
        val rejected = outcome as FieldCreateOutcome.ValidationRejected
        assertEquals("BUILT_UP", rejected.validation.status)
        assertFalse(rejected.validation.isAgriculturalValid)
        assertFalse(rejected.validation.canRegister)
        assertEquals(7, rejected.validation.buildingCount)
        assertTrue(rejected.validation.farmerMessage.contains("This doesn't appear to be agricultural land"))
    }

    @Test
    fun testValidateLandNetworkFailureNeverFakesAgricultural() {
        val failingApi = Proxy.newProxyInstance(
            GeoPulseApiService::class.java.classLoader,
            arrayOf(GeoPulseApiService::class.java)
        ) { _, method, _ ->
            if (method.name == "validateLand") {
                throw RuntimeException("Simulated network timeout")
            } else {
                throw UnsupportedOperationException("Unexpected call: ${method.name}")
            }
        } as GeoPulseApiService

        val repo = GeoPulseRepository(failingApi)
        val result = runBlocking {
            repo.validateLandPolygon("POLYGON((79.16 10.81, 79.17 10.81, 79.17 10.82, 79.16 10.81))")
        }

        assertEquals("UNAVAILABLE", result.status)
        assertFalse("Offline outage must NEVER claim isAgriculturalValid=true", result.isAgriculturalValid)
        assertFalse("Offline outage must NEVER allow registration", result.canRegister)
        assertTrue(result.retryRecommended)
    }

    @Test
    fun testMixedAndUncertainAndAgriculturalValidationOutcomes() {
        val mixedErrJson = """
            {
              "detail": {
                "code": "LAND_MIXED",
                "message": "Parcel contains both farmland and built-up area",
                "validation": {
                  "status": "MIXED",
                  "is_agricultural_valid": false,
                  "can_register": false,
                  "confidence_level": "MODERATE",
                  "built_up_pct": 28.0,
                  "cropland_pct": 52.0,
                  "title": "Parcel Contains Both Farmland and Built-Up Property",
                  "farmer_message": "Draw your boundary around the cultivated crop portion only."
                }
              }
            }
        """.trimIndent()

        val uncertainDto = com.geopulse.app.network.LandValidationResponseDto(
            status = "UNCERTAIN",
            isAgriculturalValid = false,
            canRegister = false,
            confidenceLevel = "LOW",
            title = "Unable to Confirm Agricultural Land",
            farmerMessage = "Recent Sentinel-2 imagery had cloud cover. Retry or redraw clearly.",
            retryRecommended = true
        )

        val validField = FieldDto(
            id = 55,
            userId = 1,
            name = "Cauvery Verified Plot",
            cropType = "Paddy (Rice)",
            areaAcres = 2.9,
            sowingDate = "2026-10-10",
            status = "Healthy",
            latitude = 10.8155,
            longitude = 79.1645,
            boundary = "POLYGON((79.1635 10.8145, 79.1665 10.8145, 79.1665 10.8165, 79.1635 10.8145))",
            landValidationStatus = "AGRICULTURAL",
            landValidationConfidence = "HIGH"
        )

        var mode = "MIXED"
        val apiStub = Proxy.newProxyInstance(
            GeoPulseApiService::class.java.classLoader,
            arrayOf(GeoPulseApiService::class.java)
        ) { _, method, _ ->
            when (method.name) {
                "createDrawnField" -> if (mode == "MIXED") {
                    Response.error<FieldDto>(422, mixedErrJson.toResponseBody("application/json".toMediaType()))
                } else {
                    Response.success(validField)
                }
                "validateLand" -> Response.success(uncertainDto)
                else -> throw UnsupportedOperationException("Unexpected call: ${method.name}")
            }
        } as GeoPulseApiService

        val repo = GeoPulseRepository(apiStub)

        val mixedOutcome = runBlocking {
            repo.createValidatedDrawnField("Edge Plot", "Cotton", "POLYGON((79.15 10.80, 79.155 10.80, 79.155 10.805, 79.15 10.80))")
        }
        assertTrue(mixedOutcome is FieldCreateOutcome.ValidationRejected)
        assertEquals("MIXED", (mixedOutcome as FieldCreateOutcome.ValidationRejected).validation.status)
        assertFalse(mixedOutcome.validation.canRegister)

        val uncertainRes = runBlocking {
            repo.validateLandPolygon("POLYGON((79.16 10.81, 79.17 10.81, 79.17 10.82, 79.16 10.81))")
        }
        assertEquals("UNCERTAIN", uncertainRes.status)
        assertFalse(uncertainRes.isAgriculturalValid)
        assertTrue(uncertainRes.retryRecommended)

        mode = "AGRICULTURAL"
        val okOutcome = runBlocking {
            repo.createValidatedDrawnField("Cauvery Verified Plot", "Paddy (Rice)", "POLYGON((79.1635 10.8145, 79.1665 10.8145, 79.1665 10.8165, 79.1635 10.8145))")
        }
        assertTrue(okOutcome is FieldCreateOutcome.Success)
        assertEquals("AGRICULTURAL", (okOutcome as FieldCreateOutcome.Success).field.landValidationStatus)
    }

    @Test
    fun testPhase1NotificationIsolationAcrossAccountSwitchAndLogout() {
        val farmerANotif = GeoNotification(
            id = "901",
            title = "Confidential Farmer A Field Alert",
            message = "Irrigate North Plot tonight",
            timestamp = "2026-12-07 09:00",
            priority = "HIGH",
            category = "Irrigation",
            fieldId = 101
        )

        // Farmer B must never see Farmer A's cached notification list
        val leakedToFarmerB = NotificationRepository.scopeNotificationsForUser(
            items = listOf(farmerANotif),
            cachedOwnerUserId = 1,
            activeSessionUserId = 2,
            isLoggedIn = true
        )
        assertTrue("Cross-account notifications must be dropped for Farmer B", leakedToFarmerB.isEmpty())

        // Logged-out caller must never receive cached confidential notifications
        val leakedWhenLoggedOut = NotificationRepository.scopeNotificationsForUser(
            items = listOf(farmerANotif),
            cachedOwnerUserId = 1,
            activeSessionUserId = 1,
            isLoggedIn = false
        )
        assertTrue("Logged-out state must return empty notifications", leakedWhenLoggedOut.isEmpty())

        // Matching authenticated user receives own cached list
        val ownedByFarmerA = NotificationRepository.scopeNotificationsForUser(
            items = listOf(farmerANotif),
            cachedOwnerUserId = 1,
            activeSessionUserId = 1,
            isLoggedIn = true
        )
        assertEquals(1, ownedByFarmerA.size)

        // Read preference keys must be user-scoped rather than global
        assertEquals("read_notification_ids_1", NotificationRepository.readIdsKeyForUser(1))
        assertEquals("read_notification_ids_2", NotificationRepository.readIdsKeyForUser(2))
    }

    @Test
    fun testPhase1LoggedOutAndCrossUserPushBlockedBeforeDisplay() {
        // Logged-out device must drop incoming private push
        assertFalse(
            "Logged-out push must be rejected",
            GeoPulseFirebaseMessagingService.shouldAcceptIncomingPush(
                isLoggedIn = false,
                sessionUserId = -1,
                payloadTargetUserId = 1
            )
        )

        // Push targeted at Farmer A must be rejected while Farmer B is signed in
        assertFalse(
            "Mismatched user_id push must be rejected",
            GeoPulseFirebaseMessagingService.shouldAcceptIncomingPush(
                isLoggedIn = true,
                sessionUserId = 2,
                payloadTargetUserId = 1
            )
        )

        // Authenticated matching user is accepted cleanly
        assertTrue(
            "Matching authenticated user push must succeed",
            GeoPulseFirebaseMessagingService.shouldAcceptIncomingPush(
                isLoggedIn = true,
                sessionUserId = 2,
                payloadTargetUserId = 2
            )
        )
    }
}
