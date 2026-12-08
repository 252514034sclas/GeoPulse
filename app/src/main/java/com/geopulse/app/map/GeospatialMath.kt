package com.geopulse.app.map

import com.google.gson.JsonElement
import org.maplibre.android.geometry.LatLng
import org.maplibre.android.geometry.LatLngBounds
import java.util.Locale
import kotlin.math.*

data class GeodesicAreaResult(
    val areaSqMeters: Double,
    val areaHectares: Double,
    val areaAcres: Double
)

object GeospatialMath {

    private const val DUPLICATE_EPSILON_DEG = 1e-7

    /**
     * Checks whether a coordinate represents a valid finite WGS-84 latitude/longitude pair.
     */
    fun isValidCoordinate(lat: Double, lon: Double): Boolean {
        return lat.isFinite() && lon.isFinite() && lat in -90.0..90.0 && lon in -180.0..180.0
    }

    /**
     * Sanitizes a ring of vertices by removing invalid coordinates, collapsing consecutive duplicates,
     * and stripping a redundant closing vertex identical to the first point.
     */
    fun sanitizeOpenRing(points: List<LatLng>): List<LatLng> {
        if (points.isEmpty()) return emptyList()
        val deduped = mutableListOf<LatLng>()
        for (pt in points) {
            if (!isValidCoordinate(pt.latitude, pt.longitude)) continue
            val prev = deduped.lastOrNull()
            if (prev == null ||
                abs(prev.latitude - pt.latitude) > DUPLICATE_EPSILON_DEG ||
                abs(prev.longitude - pt.longitude) > DUPLICATE_EPSILON_DEG
            ) {
                deduped.add(pt)
            }
        }
        if (deduped.size > 1) {
            val first = deduped.first()
            val last = deduped.last()
            if (abs(first.latitude - last.latitude) <= DUPLICATE_EPSILON_DEG &&
                abs(first.longitude - last.longitude) <= DUPLICATE_EPSILON_DEG
            ) {
                deduped.removeAt(deduped.lastIndex)
            }
        }
        return deduped
    }

    /**
     * True geodesic surface area calculation on WGS-84 Earth ellipsoid/sphere.
     * Uses spherical excess formula with mean radius R = 6,371,008.8 meters,
     * identical to backend GeospatialEngine.
     */
    fun calculateGeodesicArea(points: List<LatLng>): GeodesicAreaResult {
        val ring = sanitizeOpenRing(points)
        if (ring.size < 3) return GeodesicAreaResult(0.0, 0.0, 0.0)

        val r = 6371008.8 // Mean Earth radius in meters
        var total = 0.0
        val n = ring.size

        for (i in 0 until n) {
            val p1 = ring[i]
            val p2 = ring[(i + 1) % n]

            val phi1 = Math.toRadians(p1.latitude)
            val phi2 = Math.toRadians(p2.latitude)
            val deltaLambda = Math.toRadians(p2.longitude - p1.longitude)

            total += (deltaLambda * (2.0 + sin(phi1) + sin(phi2)))
        }

        val areaSqM = abs(total * (r * r) / 4.0)
        val areaHa = areaSqM / 10000.0
        val areaAcres = areaSqM / 4046.8564224

        return GeodesicAreaResult(
            areaSqMeters = round(areaSqM * 100.0) / 100.0,
            areaHectares = round(areaHa * 1000.0) / 1000.0,
            areaAcres = round(areaAcres * 100.0) / 100.0
        )
    }

    /**
     * Converts a list of LatLng vertices into Well-Known Text (WKT) Polygon format.
     */
    fun latLngListToWkt(points: List<LatLng>): String {
        val openRing = sanitizeOpenRing(points)
        if (openRing.isEmpty()) return ""
        val coords = openRing.toMutableList()
        coords.add(openRing.first())
        val formatted = coords.joinToString(", ") { "${it.longitude} ${it.latitude}" }
        return "POLYGON (($formatted))"
    }

    /**
     * Parses WKT Polygon (or MultiPolygon) exterior ring into a closed List<LatLng> for MapLibre rendering.
     * Preserves only the outer ring so interior holes never concatenate into crisscrossing spikes.
     */
    fun parseWktToLatLngList(wkt: String): List<LatLng> {
        try {
            val raw = wkt.trim()
            if (raw.isEmpty()) return emptyList()

            val outerRingSegment = extractFirstRingContent(raw) ?: return emptyList()
            val openVertices = outerRingSegment.split(",").mapNotNull { pair ->
                val parts = pair.trim().split("\\s+".toRegex())
                if (parts.size >= 2) {
                    val lon = parts[0].toDoubleOrNull()
                    val lat = parts[1].toDoubleOrNull()
                    if (lat != null && lon != null && isValidCoordinate(lat, lon)) {
                        LatLng(lat, lon)
                    } else null
                } else null
            }

            val cleanOpen = sanitizeOpenRing(openVertices)
            if (cleanOpen.size < 3) return cleanOpen
            return cleanOpen + cleanOpen.first()
        } catch (_: Exception) {
            return emptyList()
        }
    }

    /**
     * Parses a GeoJSON Geometry JSON object (Polygon or MultiPolygon in RFC 7946 [lon, lat] order)
     * into a closed List<LatLng> for MapLibre rendering, reading only the outer exterior ring.
     */
    fun parseGeoJsonGeometryToLatLngList(geometry: JsonElement?): List<LatLng> {
        if (geometry == null || !geometry.isJsonObject) return emptyList()
        return try {
            val obj = geometry.asJsonObject
            val type = obj.get("type")?.asString?.lowercase(Locale.US) ?: return emptyList()
            val coordsElement = obj.get("coordinates") ?: return emptyList()
            if (!coordsElement.isJsonArray) return emptyList()

            val outerRingArray = when (type) {
                "polygon" -> coordsElement.asJsonArray.firstOrNull()?.takeIf { it.isJsonArray }?.asJsonArray
                "multipolygon" -> {
                    // Pick the first polygon's exterior ring (largest bounding box if multiple)
                    coordsElement.asJsonArray
                        .mapNotNull { polyEl ->
                            polyEl.takeIf { it.isJsonArray }
                                ?.asJsonArray
                                ?.firstOrNull()
                                ?.takeIf { it.isJsonArray }
                                ?.asJsonArray
                        }
                        .maxByOrNull { it.size() }
                }
                else -> null
            } ?: return emptyList()

            val openVertices = mutableListOf<LatLng>()
            outerRingArray.forEach { ptEl ->
                if (ptEl.isJsonArray && ptEl.asJsonArray.size() >= 2) {
                    val lon = ptEl.asJsonArray[0].asDouble
                    val lat = ptEl.asJsonArray[1].asDouble
                    if (isValidCoordinate(lat, lon)) {
                        openVertices.add(LatLng(lat, lon))
                    }
                }
            }
            val cleanOpen = sanitizeOpenRing(openVertices)
            if (cleanOpen.size < 3) return cleanOpen
            cleanOpen + cleanOpen.first()
        } catch (_: Exception) {
            emptyList()
        }
    }

    private fun extractFirstRingContent(wkt: String): String? {
        val openIdx = wkt.indexOf('(')
        if (openIdx < 0) return wkt
        // Find the innermost first ring starting at the deepest consecutive '('
        var start = -1
        for (i in openIdx until wkt.length) {
            when (wkt[i]) {
                '(' -> start = i + 1
                ')' -> if (start in 0 until i) {
                    return wkt.substring(start, i)
                }
            }
        }
        return null
    }

    /**
     * Detects whether a polygon's non-adjacent boundary segments intersect (e.g., bowtie / hourglass shape).
     */
    fun hasSelfIntersection(points: List<LatLng>): Boolean {
        val ring = sanitizeOpenRing(points)
        val n = ring.size
        if (n < 4) return false

        for (i in 0 until n) {
            val a1 = ring[i]
            val a2 = ring[(i + 1) % n]
            for (j in (i + 2) until n) {
                // Skip closing-adjacent edge pair (0 and n-1 share vertex 0)
                if (i == 0 && j == n - 1) continue
                val b1 = ring[j]
                val b2 = ring[(j + 1) % n]
                if (segmentsIntersect(a1, a2, b1, b2)) {
                    return true
                }
            }
        }
        return false
    }

    private fun segmentsIntersect(p1: LatLng, p2: LatLng, q1: LatLng, q2: LatLng): Boolean {
        val o1 = orientation(p1, p2, q1)
        val o2 = orientation(p1, p2, q2)
        val o3 = orientation(q1, q2, p1)
        val o4 = orientation(q1, q2, p2)

        if (o1 != o2 && o3 != o4) return true
        if (o1 == 0 && onSegment(p1, q1, p2)) return true
        if (o2 == 0 && onSegment(p1, q2, p2)) return true
        if (o3 == 0 && onSegment(q1, p1, q2)) return true
        if (o4 == 0 && onSegment(q1, p2, q2)) return true
        return false
    }

    private fun orientation(a: LatLng, b: LatLng, c: LatLng): Int {
        // Cross product in (lon=x, lat=y) coordinates
        val cross = (b.longitude - a.longitude) * (c.latitude - a.latitude) -
            (b.latitude - a.latitude) * (c.longitude - a.longitude)
        val eps = 1e-12
        return when {
            abs(cross) <= eps -> 0
            cross > 0 -> 1
            else -> -1
        }
    }

    private fun onSegment(a: LatLng, b: LatLng, c: LatLng): Boolean {
        return b.longitude <= max(a.longitude, c.longitude) + 1e-12 &&
            b.longitude >= min(a.longitude, c.longitude) - 1e-12 &&
            b.latitude <= max(a.latitude, c.latitude) + 1e-12 &&
            b.latitude >= min(a.latitude, c.latitude) - 1e-12
    }

    /**
     * Exact ray-casting point-in-polygon hit test on distinct polygon vertices.
     */
    fun isPointInPolygon(point: LatLng, polygon: List<LatLng>): Boolean {
        val ring = sanitizeOpenRing(polygon)
        if (ring.size < 3) return false
        var inside = false
        var j = ring.lastIndex
        for (i in ring.indices) {
            val xi = ring[i].longitude
            val yi = ring[i].latitude
            val xj = ring[j].longitude
            val yj = ring[j].latitude
            val intersects = ((yi > point.latitude) != (yj > point.latitude)) &&
                (point.longitude < (xj - xi) * (point.latitude - yi) / ((yj - yi).takeIf { abs(it) > 1e-15 } ?: 1e-15) + xi)
            if (intersects) inside = !inside
            j = i
        }
        return inside
    }

    /**
     * Computes area-weighted Shoelace centroid of distinct polygon vertices (without double-counting
     * closing points), falling back to vertex average if the polygon has near-zero signed area.
     */
    fun getCentroid(points: List<LatLng>): LatLng {
        val ring = sanitizeOpenRing(points)
        if (ring.isEmpty()) return LatLng(13.06, 80.21)
        if (ring.size < 3) {
            return LatLng(ring.map { it.latitude }.average(), ring.map { it.longitude }.average())
        }

        var doubleArea = 0.0
        var cx = 0.0
        var cy = 0.0
        for (i in ring.indices) {
            val p1 = ring[i]
            val p2 = ring[(i + 1) % ring.size]
            val cross = p1.longitude * p2.latitude - p2.longitude * p1.latitude
            doubleArea += cross
            cx += (p1.longitude + p2.longitude) * cross
            cy += (p1.latitude + p2.latitude) * cross
        }

        if (abs(doubleArea) > 1e-12) {
            val centroidLon = cx / (3.0 * doubleArea)
            val centroidLat = cy / (3.0 * doubleArea)
            if (isValidCoordinate(centroidLat, centroidLon)) {
                return LatLng(centroidLat, centroidLon)
            }
        }
        return LatLng(ring.map { it.latitude }.average(), ring.map { it.longitude }.average())
    }

    /**
     * Formats parcel area cleanly without rounding tiny valid plots (e.g. 0.016 ha) down to "0.0 ha".
     */
    fun formatHectares(areaHectares: Double): String {
        if (areaHectares <= 0.0) return "0 ha"
        return when {
            areaHectares < 0.01 -> String.format(Locale.US, "%.3f ha", areaHectares)
            areaHectares < 0.1 -> String.format(Locale.US, "%.2f ha", areaHectares)
            else -> String.format(Locale.US, "%.1f ha", areaHectares)
        }
    }

    fun formatAcres(areaAcres: Double): String {
        if (areaAcres <= 0.0) return "0 ac"
        return when {
            areaAcres < 0.1 -> String.format(Locale.US, "%.2f ac", areaAcres)
            else -> String.format(Locale.US, "%.1f ac", areaAcres)
        }
    }

    fun formatAreaPair(areaHectares: Double, areaAcres: Double, isTamil: Boolean = false): String {
        val haStr = if (areaHectares <= 0.0) {
            if (isTamil) "0 ஹெ." else "0 ha"
        } else {
            val num = when {
                areaHectares < 0.01 -> String.format(Locale.US, "%.3f", areaHectares)
                areaHectares < 0.1 -> String.format(Locale.US, "%.2f", areaHectares)
                else -> String.format(Locale.US, "%.1f", areaHectares)
            }
            if (isTamil) "$num ஹெக்டேர்" else "$num ha"
        }
        val acStr = if (areaAcres <= 0.0) {
            if (isTamil) "0 ஏக்." else "0 ac"
        } else {
            val num = if (areaAcres < 0.1) String.format(Locale.US, "%.2f", areaAcres) else String.format(Locale.US, "%.1f", areaAcres)
            if (isTamil) "$num ஏக்கர்" else "$num ac"
        }
        return "$haStr ($acStr)"
    }

    /**
     * Computes LatLngBounds to fit camera to polygon.
     */
    fun getBounds(points: List<LatLng>): LatLngBounds? {
        val clean = sanitizeOpenRing(points)
        if (clean.isEmpty()) return null
        val builder = LatLngBounds.Builder()
        clean.forEach { builder.include(it) }
        return try {
            builder.build()
        } catch (_: Exception) {
            null
        }
    }

    /**
     * Computes closed polygon perimeter in meters using the spherical Haversine formula.
     * Returns 0.0 when fewer than 3 vertices are present.
     */
    fun calculatePerimeterMeters(points: List<LatLng>): Double {
        val distinct = sanitizeOpenRing(points)
        if (distinct.size < 3) return 0.0

        val earthRadiusM = 6371008.8
        var perimeterM = 0.0
        for (i in distinct.indices) {
            val a = distinct[i]
            val b = distinct[(i + 1) % distinct.size]
            val dLat = Math.toRadians(b.latitude - a.latitude)
            val dLon = Math.toRadians(b.longitude - a.longitude)
            val sinLat = sin(dLat / 2.0)
            val sinLon = sin(dLon / 2.0)
            val h = sinLat * sinLat +
                cos(Math.toRadians(a.latitude)) * cos(Math.toRadians(b.latitude)) * sinLon * sinLon
            val c = 2.0 * atan2(sqrt(h), sqrt((1.0 - h).coerceAtLeast(0.0)))
            perimeterM += earthRadiusM * c
        }
        return round(perimeterM * 10.0) / 10.0
    }
}

data class FieldBoundarySummary(
    val hasFields: Boolean,
    val fieldCount: Int,
    val fieldId: Int?,
    val fieldName: String?,
    val cropType: String?,
    val areaAcres: Double,
    val areaHectares: Double,
    val vertexCount: Int,
    val perimeterMeters: Double,
    val hasPolygonBoundary: Boolean
)

object FieldBoundarySummarizer {
    /**
     * Selects the active parcel (preserving valid selection across multi-field accounts)
     * and computes real area, vertex count, and perimeter without fabricating defaults.
     */
    fun summarize(
        fields: List<com.geopulse.app.network.FieldDto>,
        requestedFieldId: Int?
    ): FieldBoundarySummary {
        if (fields.isEmpty()) {
            return FieldBoundarySummary(
                hasFields = false,
                fieldCount = 0,
                fieldId = null,
                fieldName = null,
                cropType = null,
                areaAcres = 0.0,
                areaHectares = 0.0,
                vertexCount = 0,
                perimeterMeters = 0.0,
                hasPolygonBoundary = false
            )
        }
        val selected = fields.firstOrNull { it.id == requestedFieldId } ?: fields.first()
        val parsed = selected.boundary?.let { GeospatialMath.parseWktToLatLngList(it) } ?: emptyList()
        val distinct = GeospatialMath.sanitizeOpenRing(parsed)
        val hasPolygon = distinct.size >= 3
        val perimeterM = if (hasPolygon) GeospatialMath.calculatePerimeterMeters(distinct) else 0.0
        val areaHa = selected.areaAcres / 2.47105
        return FieldBoundarySummary(
            hasFields = true,
            fieldCount = fields.size,
            fieldId = selected.id,
            fieldName = selected.name,
            cropType = selected.cropType,
            areaAcres = selected.areaAcres,
            areaHectares = areaHa,
            vertexCount = distinct.size,
            perimeterMeters = perimeterM,
            hasPolygonBoundary = hasPolygon
        )
    }
}
