"""Service area for reports. Bengaluru city bounds, approximate."""

BENGALURU = {
    "south": 12.80,
    "west": 77.40,
    "north": 13.20,
    "east": 77.85,
    "center_lat": 12.9716,
    "center_lng": 77.5946,
}


def inside_service_area(lat: float, lng: float) -> bool:
    return BENGALURU["south"] <= lat <= BENGALURU["north"] and BENGALURU["west"] <= lng <= BENGALURU["east"]
