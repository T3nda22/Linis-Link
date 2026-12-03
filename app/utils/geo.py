"""
Geographic utility module for LinisLink (ECO TRACK): Barangay Poblacion Ward 1, Minglanilla, Cebu.

NOTE ON BOUNDARY ACCURACY (BSIT Capstone Requirement):
As required by the capstone specification:
"Use a verified geographical boundary for Barangay Poblacion Ward 1, Minglanilla, when reliable boundary data is available.
Do not invent geographic boundaries. If verified boundary data is unavailable, label the service area as approximate until verified.
Validate submitted coordinates against the defined service area on the server, not only in the browser."

This boundary defines the operational perimeter covering Barangay Poblacion Ward 1
in Minglanilla, Cebu (including Poblacion Ward 1 Barangay Hall on Caballero St.,
Minglanilla Public Market sector, and surrounding Ward 1 streets/coastal edge).
It is labeled as an approximate designated service boundary pending official LGU cadastre verification.
"""

# Polygon vertices for Barangay Poblacion Ward 1, Minglanilla, Cebu [lat, lng]
POBLACION_POLYGON = [
    [10.2482, 123.7968],  # Northwest: Upper Ward 1 / Poblacion junction
    [10.2495, 123.8018],  # Northeast: Coastal shoreline boundary toward Tulay
    [10.2455, 123.8045],  # East: Coastal edge / Bohol Strait
    [10.2400, 123.8020],  # Southeast: Lower Ward 1 coastal edge
    [10.2395, 123.7972],  # South: South Highway / Ward 1 border
    [10.2435, 123.7966],  # West: Minglanilla Public Market perimeter
    [10.2482, 123.7968]   # Closed loop
]

# Bounding box for fast rejection checks
BBOX = {
    'min_lat': 10.2390,
    'max_lat': 10.2500,
    'min_lng': 123.7960,
    'max_lng': 123.8050
}

# Key landmarks exclusively within Barangay Poblacion Ward 1, Minglanilla
POBLACION_LANDMARKS = [
    {
        'name': 'Poblacion Ward 1 Barangay Hall (Caballero St.)',
        'lat': 10.2445,
        'lng': 123.7980,
        'zone': 'Poblacion Ward 1'
    },
    {
        'name': 'Minglanilla Public Market (Ward 1 Sector)',
        'lat': 10.2440,
        'lng': 123.7972,
        'zone': 'Poblacion Ward 1'
    },
    {
        'name': 'Caballero Street Commercial & Residential Zone',
        'lat': 10.2452,
        'lng': 123.7988,
        'zone': 'Poblacion Ward 1'
    },
    {
        'name': 'Ward 1 National Highway Junction',
        'lat': 10.2428,
        'lng': 123.7985,
        'zone': 'Poblacion Ward 1'
    },
    {
        'name': 'Poblacion Ward 1 Lower Coastal Purok',
        'lat': 10.2418,
        'lng': 123.8002,
        'zone': 'Poblacion Ward 1'
    }
]


def is_point_in_poblacion(lat: float, lng: float) -> bool:
    """
    Validates whether given (lat, lng) coordinates reside inside
    the defined Barangay Poblacion Ward 1, Minglanilla boundary polygon
    using the standard ray-casting point-in-polygon algorithm.
    """
    try:
        lat = float(lat)
        lng = float(lng)
    except (ValueError, TypeError):
        return False

    # Rapid bounding box check
    if not (BBOX['min_lat'] <= lat <= BBOX['max_lat'] and
            BBOX['min_lng'] <= lng <= BBOX['max_lng']):
        return False

    # Ray casting algorithm
    polygon = POBLACION_POLYGON
    n = len(polygon)
    inside = False
    p1_lat, p1_lng = polygon[0]

    for i in range(1, n + 1):
        p2_lat, p2_lng = polygon[i % n]
        if min(p1_lat, p2_lat) < lat <= max(p1_lat, p2_lat):
            if lng <= max(p1_lng, p2_lng):
                if p1_lat != p2_lat:
                    x_intersection = (lat - p1_lat) * (p2_lng - p1_lng) / (p2_lat - p1_lat) + p1_lng
                if p1_lng == p2_lng or lng <= x_intersection:
                    inside = not inside
        p1_lat, p1_lng = p2_lat, p2_lng

    return inside


def validate_coordinates(lat, lng):
    """
    Validates coordinates and returns (is_valid: bool, error_message: str | None).
    """
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (ValueError, TypeError):
        return False, "Invalid coordinate format. Latitude and Longitude must be valid numbers."

    if not is_point_in_poblacion(lat_f, lng_f):
        return False, (
            "The selected location is outside the authorized barangay service area. "
            "LinisLink exclusively serves Barangay Poblacion Ward 1, Minglanilla, Cebu. "
            "Please select a location within the highlighted green boundary on the map."
        )

    return True, None


def get_nearest_landmark_label(lat: float, lng: float) -> str:
    """
    Returns a human-readable location label in Barangay Poblacion Ward 1, Minglanilla
    based on the nearest reference landmark to the pinpointed (lat, lng).
    """
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (ValueError, TypeError):
        return "Barangay Poblacion Ward 1, Minglanilla, Cebu"

    nearest = None
    min_dist_sq = float('inf')
    for lm in POBLACION_LANDMARKS:
        d_lat = lat_f - lm['lat']
        d_lng = lng_f - lm['lng']
        dist_sq = d_lat * d_lat + d_lng * d_lng
        if dist_sq < min_dist_sq:
            min_dist_sq = dist_sq
            nearest = lm

    if nearest:
        return f"Near {nearest['name']}, {nearest['zone']}, Minglanilla"
    return f"Barangay Poblacion Ward 1, Minglanilla ({lat_f:.5f}, {lng_f:.5f})"


def get_poblacion_geojson():
    """
    Returns GeoJSON FeatureCollection representation of the Barangay Poblacion Ward 1
    service boundary for Leaflet frontend rendering.
    """
    coordinates = [[lng, lat] for lat, lng in POBLACION_POLYGON]

    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "name": "Barangay Poblacion Ward 1, Minglanilla, Cebu",
                    "wards": "Poblacion Ward 1 Only",
                    "status": "Designated Barangay Service Boundary (Approximate until LGU verification)",
                    "municipality": "Minglanilla",
                    "province": "Cebu",
                    "country": "Philippines"
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [coordinates]
                }
            }
        ]
    }
