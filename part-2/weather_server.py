import ssl

import httpx
import truststore
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Trust the operating system certificate store so corporate proxies that inspect TLS do not break requests.
SSL_CONTEXT = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

mcp = FastMCP(
    name="weather",
    instructions="Check the current weather and forecast of any city using Open-Meteo.",
)


def _get(url: str, params: dict) -> dict:
    try:
        response = httpx.get(url, params=params, timeout=10, verify=SSL_CONTEXT)
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise ToolError(f"Open-Meteo is not available: {error}") from error
    return response.json()


def _geocode(city: str) -> dict:
    data = _get(GEOCODING_URL, {"name": city, "count": 1, "language": "en"})
    results = data.get("results")
    if not results:
        raise ToolError(f"No city called '{city}' was found.")
    return results[0]


@mcp.tool
def geocode_city(city: str) -> dict:
    """Return the coordinates, country, and time zone of a city."""
    place = _geocode(city)
    return {
        "name": place["name"],
        "country": place.get("country"),
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "timezone": place["timezone"],
    }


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


def _describe(code: int) -> str:
    return WEATHER_CODES.get(code, f"WMO code {code}")


@mcp.tool
def current_weather(city: str) -> dict:
    """Return the current weather of a city: temperature, feels-like, humidity, and wind."""
    place = _geocode(city)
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
        "city": f"{place['name']}, {place.get('country', '')}",
        "observed_at": current["time"],
        "conditions": _describe(current["weather_code"]),
        "temperature_c": current["temperature_2m"],
        "feels_like_c": current["apparent_temperature"],
        "humidity_pct": current["relative_humidity_2m"],
        "wind_kmh": current["wind_speed_10m"],
    }


@mcp.tool
def forecast(city: str, days: int = 3) -> dict:
    """Return the daily forecast (max, min, rain) of a city for 1 to 7 days."""
    if not 1 <= days <= 7:
        raise ToolError("'days' must be between 1 and 7.")
    place = _geocode(city)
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
        "city": f"{place['name']}, {place.get('country', '')}",
        "days": [
            {
                "date": daily["time"][i],
                "conditions": _describe(daily["weather_code"][i]),
                "max_c": daily["temperature_2m_max"][i],
                "min_c": daily["temperature_2m_min"][i],
                "precipitation_mm": daily["precipitation_sum"][i],
            }
            for i in range(len(daily["time"]))
        ],
    }


@mcp.tool
def compare_cities(city_a: str, city_b: str) -> dict:
    """Compare the current weather of two cities and say which one is warmer."""
    a, b = current_weather(city_a), current_weather(city_b)
    warmer = a if a["temperature_c"] >= b["temperature_c"] else b
    return {
        "city_a": a,
        "city_b": b,
        "warmer_city": warmer["city"],
        "difference_c": round(abs(a["temperature_c"] - b["temperature_c"]), 1),
    }


if __name__ == "__main__":
    mcp.run()
