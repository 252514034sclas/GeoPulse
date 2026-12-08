package com.geopulse.app

import com.geopulse.app.map.GeospatialMath
import com.geopulse.app.util.SecondaryScreenHelper
import com.google.gson.JsonParser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.maplibre.android.geometry.LatLng

class RealWorldMapAndDataRegressionTest {

    @Test
    fun testWktWithInteriorHoleExtractsOnlyOuterRingWithoutSpikes() {
        val wktWithHole = "POLYGON ((80.200 13.060, 80.210 13.060, 80.210 13.070, 80.200 13.070, 80.200 13.060), (80.203 13.063, 80.206 13.063, 80.206 13.066, 80.203 13.066, 80.203 13.063))"
        val parsed = GeospatialMath.parseWktToLatLngList(wktWithHole)
        val open = GeospatialMath.sanitizeOpenRing(parsed)
        assertEquals("Only 4 outer ring vertices should be parsed", 4, open.size)
        assertFalse("Outer ring must remain non-self-intersecting", GeospatialMath.hasSelfIntersection(open))
    }

    @Test
    fun testGeoJsonPolygonAndMultiPolygonRespectLonLatOrder() {
        val geoJson = JsonParser.parseString(
            """
            {
              "type": "MultiPolygon",
              "coordinates": [
                [[[80.201, 13.061], [80.205, 13.061], [80.205, 13.065], [80.201, 13.065], [80.201, 13.061]]]
              ]
            }
            """.trimIndent()
        )
        val parsed = GeospatialMath.parseGeoJsonGeometryToLatLngList(geoJson)
        val open = GeospatialMath.sanitizeOpenRing(parsed)
        assertEquals(4, open.size)
        assertEquals(13.061, open[0].latitude, 1e-6)
        assertEquals(80.201, open[0].longitude, 1e-6)
        assertFalse(GeospatialMath.hasSelfIntersection(open))
    }

    @Test
    fun testBowtieSelfIntersectionDetectionAndValidIrregularParcel() {
        val bowtie = listOf(
            LatLng(13.060, 80.200),
            LatLng(13.065, 80.205),
            LatLng(13.065, 80.200),
            LatLng(13.060, 80.205)
        )
        assertTrue("Bowtie polygon must be flagged as self-intersecting", GeospatialMath.hasSelfIntersection(bowtie))

        val irregularValidLShape = listOf(
            LatLng(13.060, 80.200),
            LatLng(13.060, 80.206),
            LatLng(13.063, 80.206),
            LatLng(13.063, 80.203),
            LatLng(13.066, 80.203),
            LatLng(13.066, 80.200)
        )
        assertFalse("Valid L-shaped concave parcel must not trigger self-intersection", GeospatialMath.hasSelfIntersection(irregularValidLShape))
    }

    @Test
    fun testExactPointInPolygonSelectionAndShoelaceCentroidStability() {
        val parcelA = listOf(
            LatLng(13.060, 80.200),
            LatLng(13.060, 80.204),
            LatLng(13.064, 80.204),
            LatLng(13.064, 80.200)
        )
        val parcelB = listOf(
            LatLng(13.060, 80.205),
            LatLng(13.060, 80.209),
            LatLng(13.064, 80.209),
            LatLng(13.064, 80.205)
        )
        assertTrue(GeospatialMath.isPointInPolygon(LatLng(13.062, 80.202), parcelA))
        assertFalse(GeospatialMath.isPointInPolygon(LatLng(13.062, 80.202), parcelB))

        // Closed ring must produce same centroid as open ring without start-vertex skew
        val openCentroid = GeospatialMath.getCentroid(parcelA)
        val closedCentroid = GeospatialMath.getCentroid(parcelA + parcelA.first())
        assertEquals(13.062, openCentroid.latitude, 1e-6)
        assertEquals(80.202, openCentroid.longitude, 1e-6)
        assertEquals(openCentroid.latitude, closedCentroid.latitude, 1e-6)
        assertEquals(openCentroid.longitude, closedCentroid.longitude, 1e-6)
    }

    @Test
    fun testSmallParcelPrecisionNeverCollapsesToZeroPointZero() {
        assertEquals("0.02 ha", GeospatialMath.formatHectares(0.016))
        assertEquals("0.04 ac", GeospatialMath.formatAcres(0.04))
        assertEquals("0.02 ha (0.04 ac)", GeospatialMath.formatAreaPair(0.016, 0.04))
        assertEquals("0.2 ha (0.4 ac)", GeospatialMath.formatAreaPair(0.16, 0.40))
    }

    @Test
    fun testIrrigationUiPreventsZeroAreaVolumesAndAdequacyContradictions() {
        // Adequate recommendation must force 0 depth & 0 litres
        val adequate = SecondaryScreenHelper.evaluateIrrigationUi(
            recommendation = "ADEQUATE SOIL MOISTURE",
            recommendationTa = null,
            recommendedDepthMm = 25.0,
            totalWaterVolumeLitres = 5000L,
            fieldAreaHa = 0.2,
            dailyCropWaterDemandMm = 4.2,
            currentMoisturePct = 78.0,
            isTamil = false
        )
        assertFalse(adequate.waterNeeded)
        assertTrue(adequate.badgePositive)
        assertEquals(0.0, adequate.displayDepthMm!!, 0.001)
        assertEquals(0L, adequate.displayVolumeLitres!!)

        // Tiny valid 0.016 ha plot with 52.9 mm / 8464 L must never display "0.0 ha"
        val tinyPlot = SecondaryScreenHelper.evaluateIrrigationUi(
            recommendation = "IRRIGATION RECOMMENDED",
            recommendationTa = "பாசனம் பரிந்துரைக்கப்படுகிறது",
            recommendedDepthMm = 52.9,
            totalWaterVolumeLitres = 8464L,
            fieldAreaHa = 0.016,
            dailyCropWaterDemandMm = 5.2,
            currentMoisturePct = 28.0,
            isTamil = true
        )
        assertTrue(tinyPlot.waterNeeded)
        assertTrue(tinyPlot.areaCaption.contains("0.02"))
        assertFalse(tinyPlot.areaCaption.contains("0.0 ஹெக்டேர்"))

        // Zero area must withhold volume instead of printing "8,464 L for 0.0 ha"
        val zeroArea = SecondaryScreenHelper.evaluateIrrigationUi(
            recommendation = "IRRIGATION RECOMMENDED",
            recommendationTa = null,
            recommendedDepthMm = 52.9,
            totalWaterVolumeLitres = 8464L,
            fieldAreaHa = 0.0,
            dailyCropWaterDemandMm = 5.2,
            currentMoisturePct = 28.0,
            isTamil = false
        )
        assertFalse(zeroArea.hasValidArea)
        assertNull(zeroArea.displayVolumeLitres)
    }

    @Test
    fun testSatelliteVigorConsistencyBetweenPercentageNdviAndTamilAdvice() {
        val measured = SecondaryScreenHelper.evaluateSatelliteVigorUi(
            ndviValue = 0.724,
            dataType = "MEASURED_FROM_DOWNLOADED_PIXELS",
            recordedDate = "2026-11-30",
            laymanAdvice = "No recent cloud-free satellite NDVI observation is available.",
            disclaimer = null,
            isTamil = true
        )
        assertTrue(measured.hasMeasuredNdvi)
        assertEquals(72, measured.vigorPercent)
        assertEquals("0.724", measured.ndviChipValue)
        assertFalse(measured.adviceText.contains("No recent cloud-free"))
        assertTrue("Tamil screen advice must render in Tamil script", measured.adviceText.any { it in '\u0B80'..'\u0BFF' })

        val unavailable = SecondaryScreenHelper.evaluateSatelliteVigorUi(
            ndviValue = null,
            dataType = "UNAVAILABLE",
            recordedDate = "",
            laymanAdvice = null,
            disclaimer = null,
            isTamil = false
        )
        assertFalse(unavailable.hasMeasuredNdvi)
        assertNull(unavailable.vigorPercent)
        assertEquals("Unavailable", unavailable.ndviChipValue)
        assertEquals(0f, unavailable.vigorFraction, 0.001f)

        val screeningFallback = SecondaryScreenHelper.evaluateSatelliteVigorUi(
            ndviValue = null,
            dataType = "CANOPY_SCREENING_FALLBACK",
            recordedDate = "2026-12-08",
            laymanAdvice = "Canopy condition favorable under GDD vegetative screening.",
            disclaimer = "Agro-climatic GDD screening",
            isTamil = false
        )
        assertFalse(screeningFallback.hasMeasuredNdvi)
        assertEquals("Canopy Stress Screening", screeningFallback.statusText)
        assertEquals("Screened", screeningFallback.ndviChipValue)
        assertFalse(screeningFallback.adviceText.contains("Unavailable", ignoreCase = true))
    }
}
