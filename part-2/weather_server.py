import ssl

import httpx
import truststore
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

# Trust the operating system certificate store so corporate proxies that inspect TLS do not break requests.
SSL_CONTEXT = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

# WMO weather interpretation codes returned by Open-Meteo.
WEATHER_CODES = {
    0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Rime fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow",
    80: "Light showers", 81: "Showers", 82: "Violent showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Severe thunderstorm with hail",
}

mcp = FastMCP(
    name="weather",
    instructions="Get current weather, daily forecasts, and air quality of any city using Open-Meteo.",
)


def _get(url: str, params: dict) -> dict:
    try:
        response = httpx.get(url, params=params, timeout=10, verify=SSL_CONTEXT)
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise ToolError(f"Open-Meteo is not available: {error}") from error
    return response.json()


def _find_city(city: str) -> dict:
    places = _get(GEOCODING_URL, {"name": city, "count": 1, "language": "en"}).get("results")
    if not places:
        raise ToolError(f"No city called '{city}' was found.")
    return places[0]


def _label(place: dict) -> str:
    return f"{place['name']}, {place.get('country', '')}"


@mcp.tool
def current_weather(city: str) -> dict:
    """Return the current weather of a city: conditions, temperature, feels-like, humidity, and wind."""
    place = _find_city(city)

    data = _get(
        FORECAST_URL,
        {
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
            "timezone": "auto",
        },
    )
    current = data["current"]
    return {
        "city": _label(place),
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "observed_at": current["time"],
        "conditions": WEATHER_CODES.get(current["weather_code"], f"WMO code {current['weather_code']}"),
        "temperature_c": current["temperature_2m"],
        "feels_like_c": current["apparent_temperature"],
        "humidity_pct": current["relative_humidity_2m"],
        "wind_kmh": current["wind_speed_10m"],
    }


@mcp.tool
def forecast(city: str, days: int = 3) -> dict:
    """Return the daily forecast of a city for 1 to 7 days: conditions, min/max temperature, and precipitation."""
    if not 1 <= days <= 7:
        raise ToolError("days must be between 1 and 7.")
    place = _find_city(city)

    data = _get(
        FORECAST_URL,
        {
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
            "forecast_days": days,
            "timezone": "auto",
        },
    )
    daily = data["daily"]
    return {
        "city": _label(place),
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "days": [
            {
                "date": daily["time"][i],
                "conditions": WEATHER_CODES.get(daily["weather_code"][i], f"WMO code {daily['weather_code'][i]}"),
                "temperature_max_c": daily["temperature_2m_max"][i],
                "temperature_min_c": daily["temperature_2m_min"][i],
                "precipitation_mm": daily["precipitation_sum"][i],
            }
            for i in range(len(daily["time"]))
        ],
    }


@mcp.tool
def air_quality(city: str) -> dict:
    """Return the current air quality of a city: European AQI, PM10, and PM2.5."""
    place = _find_city(city)

    data = _get(
        AIR_QUALITY_URL,
        {
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "current": "european_aqi,pm10,pm2_5",
            "timezone": "auto",
        },
    )
    current = data["current"]
    return {
        "city": _label(place),
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "observed_at": current["time"],
        "european_aqi": current["european_aqi"],
        "pm10": current["pm10"],
        "pm2_5": current["pm2_5"],
    }


if __name__ == "__main__":
    mcp.run()
