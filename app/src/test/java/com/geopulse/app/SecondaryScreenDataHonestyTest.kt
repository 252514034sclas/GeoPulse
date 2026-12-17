package com.geopulse.app

import com.geopulse.app.network.GeoJsonFeatureCollectionDto
import com.geopulse.app.network.GeoJsonFeatureDto
import com.geopulse.app.network.GeoJsonFieldPropertiesDto
import com.geopulse.app.util.SecondaryScreenHelper
import com.google.gson.JsonParser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SecondaryScreenDataHonestyTest {

    @Test
    fun testYieldEstimateDisclosesMissingInputsWithoutHardcodedCorn() {
        val state = SecondaryScreenHelper.evaluateYieldEstimate(
            cropType = "Paddy",
            areaAcres = 4.5,
            sowingDate = null,
            ndviValue = null,
            expectedYieldRange = "5.5 - 6.2 tonnes/ha",
            stageLabel = "Vegetative",
            daysToHarvest = null,
            progressPct = null,
            isTamil = false,
            daysAfterSowing = 232
        )

        assertTrue(state.headline.contains("Model Benchmark Estimate"))
        assertTrue(state.headline.contains("Paddy"))
        assertTrue(state.headline.contains("4.5 ac"))
        assertFalse(state.headline.contains("Corn"))
        assertFalse(state.headline.contains("438"))
        assertTrue(state.detailText.contains("232 days ago"))
        assertTrue(state.missingInputs.contains("Sowing date"))
        assertTrue(state.missingInputs.contains("Cloud-free satellite NDVI"))
        assertEquals("Unavailable", state.progressDisplay)
        assertEquals("Unavailable", state.harvestInDisplay)
    }

    @Test
    fun testFieldWorkabilityShowsUnavailableWhenTelemetryMissing() {
        val unavail = SecondaryScreenHelper.evaluateFieldWorkability(
            cropType = "Paddy",
            moisturePct = null,
            isSafeNow = null,
            windKmh = null,
            weatherVerdict = null,
            isTamil = false
        )
        assertEquals("UNAVAILABLE", unavail.statusTier)
        assertEquals("Unavailable", unavail.moistureDisplay)
        assertEquals("Unavailable", unavail.workabilityDisplay)
        assertEquals("Unavailable", unavail.windDisplay)

        val caution = SecondaryScreenHelper.evaluateFieldWorkability(
            cropType = "Paddy",
            moisturePct = 82.0,
            isSafeNow = false,
            windKmh = 21.5,
            weatherVerdict = "High wind",
            isTamil = false
        )
        assertEquals("CAUTION", caution.statusTier)
        assertEquals("82%", caution.moistureDisplay)
        assertEquals("Hold", caution.workabilityDisplay)
    }

    @Test
    fun testOrganicSoilNeverHardcodesSomOrClayLoamWhenUnavailable() {
        val missing = SecondaryScreenHelper.evaluateOrganicSoil(
            cropType = "Paddy",
            soilType = null,
            moisturePct = null,
            isTamil = false
        )
        assertEquals("Unavailable", missing.soilTypeDisplay)
        assertEquals("Unavailable", missing.moistureDisplay)
        assertEquals("Unavailable (Lab)", missing.carbonDisplay)
        assertFalse(missing.subtitle.contains("Clay Loam"))

        val present = SecondaryScreenHelper.evaluateOrganicSoil(
            cropType = "Soybean",
            soilType = "Sandy Loam",
            moisturePct = 54.0,
            isTamil = false
        )
        assertEquals("Sandy Loam", present.soilTypeDisplay)
        assertEquals("54%", present.moistureDisplay)
        assertTrue(present.recommendation.contains("Rhizobium"))
    }

    @Test
    fun testGeoJsonExportReadinessRejectsEmptyFeaturesOrUnwrittenFile() {
        assertFalse(SecondaryScreenHelper.isGeoJsonExportReady(featureCount = 0, fileWritten = true))
        assertFalse(SecondaryScreenHelper.isGeoJsonExportReady(featureCount = 2, fileWritten = false))
        assertTrue(SecondaryScreenHelper.isGeoJsonExportReady(featureCount = 1, fileWritten = true))
    }

    @Test
    fun testGeoJsonSerializationEmitsExplicitNullGeometryAndPreservesPolygon() {
        val polygon = JsonParser.parseString(
            """{"type":"Polygon","coordinates":[[[79.10,10.75],[79.11,10.75],[79.11,10.76],[79.10,10.75]]]}"""
        )
        val collection = GeoJsonFeatureCollectionDto(
            type = "FeatureCollection",
            features = listOf(
                GeoJsonFeatureDto(
                    type = "Feature",
                    id = 1,
                    geometry = polygon,
                    properties = GeoJsonFieldPropertiesDto(
                        id = 1,
                        name = "Polygon Field",
                        cropType = "Paddy",
                        areaAcres = 4.5,
                        areaHectares = 1.82,
                        status = "Healthy",
                        sowingDate = "2026-04-15",
                        latitude = 10.755,
                        longitude = 79.105,
                        boundaryWkt = "POLYGON((79.10 10.75, 79.11 10.75, 79.11 10.76, 79.10 10.75))",
                        latestSatelliteDate = null,
                        ndviValue = null,
                        healthStatus = "No Observation",
                        moisturePct = 91.1,
                        moistureStatus = "Optimal",
                        disclaimer = null
                    )
                ),
                GeoJsonFeatureDto(
                    type = "Feature",
                    id = 2,
                    geometry = null,
                    properties = GeoJsonFieldPropertiesDto(
                        id = 2,
                        name = "Point-Only Field",
                        cropType = "Corn",
                        areaAcres = 2.0,
                        areaHectares = 0.81,
                        status = "Active",
                        sowingDate = null,
                        latitude = 10.78,
                        longitude = 79.13,
                        boundaryWkt = null,
                        latestSatelliteDate = null,
                        ndviValue = null,
                        healthStatus = "No Observation",
                        moisturePct = null,
                        moistureStatus = "Unmeasured",
                        disclaimer = null
                    )
                )
            )
        )

        val jsonText = SecondaryScreenHelper.serializeGeoJsonFeatureCollection(collection)
        val parsed = JsonParser.parseString(jsonText).asJsonObject
        val features = parsed.getAsJsonArray("features")
        assertEquals("FeatureCollection", parsed.get("type").asString)
        assertEquals(2, features.size())
        assertEquals("Polygon", features[0].asJsonObject.getAsJsonObject("geometry").get("type").asString)
        assertTrue(features[1].asJsonObject.has("geometry"))
        assertTrue(features[1].asJsonObject.get("geometry").isJsonNull)
    }

    @Test
    fun testZeroAreaAndTamilYieldWorkabilityFormatting() {
        val zeroAreaTamilYield = SecondaryScreenHelper.evaluateYieldEstimate(
            cropType = "Paddy",
            areaAcres = 0.0,
            sowingDate = null,
            ndviValue = null,
            expectedYieldRange = "5.0 - 5.8 tonnes/ha",
            stageLabel = null,
            daysToHarvest = null,
            progressPct = null,
            isTamil = true,
            daysAfterSowing = 45
        )
        assertTrue("Tamil yield headline must retain zero-area indicator safely", zeroAreaTamilYield.headline.contains("0 ஏக்கர்"))
        assertTrue(zeroAreaTamilYield.headline.contains("மாதிரி மதிப்பீடு"))
        assertEquals("கிடைக்கவில்லை", zeroAreaTamilYield.progressDisplay)
        assertEquals("கிடைக்கவில்லை", zeroAreaTamilYield.harvestInDisplay)

        val unavailTamilWorkability = SecondaryScreenHelper.evaluateFieldWorkability(
            cropType = "Paddy",
            moisturePct = null,
            isSafeNow = null,
            windKmh = null,
            weatherVerdict = null,
            isTamil = true
        )
        assertEquals("UNAVAILABLE", unavailTamilWorkability.statusTier)
        assertEquals("கிடைக்கவில்லை", unavailTamilWorkability.moistureDisplay)
        assertEquals("கிடைக்கவில்லை", unavailTamilWorkability.windDisplay)
    }
}
