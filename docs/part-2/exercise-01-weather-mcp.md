# Exercise 1 — Build Your Own MCP Server

[← Back to README](../../README.md#part-2--build-your-own-mcp-server) · [← Setup](setup.md)

## Objective

Build an MCP server from scratch, run it, inspect it, and let the agent use it. The server exposes the live weather of any city through the free [Open-Meteo](https://open-meteo.com/) APIs, which need no account and no API key.

You will see the three ideas behind every MCP server:

- a **tool** is a plain Python function: its name, type hints, and docstring become the contract the agent reads;
- the agent decides **when** to call a tool and chains several of them (for example, geocode a city, then ask for its weather);
- the server is a normal program that talks to the outside world, so **errors and limits are your responsibility**.

## Step 1 — Create the server

Open your project folder, `agentsdata-workshop-part2`, in VS Code. It already has a Python virtual environment (`.venv`) with FastMCP, `httpx`, and `truststore`; `uv run` always uses it, so you never activate anything. Open a terminal in VS Code (**Terminal → New Terminal**) and check it:

```bash
uv run python -c "import fastmcp; print(fastmcp.__version__)"
```

Create `weather_server.py` in the project folder with the imports and the server object:

```python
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
```

> `truststore` is only needed when your network inspects HTTPS traffic. Without it, requests fail with `CERTIFICATE_VERIFY_FAILED`.

## Step 2 — Write the first tool

Add a helper that calls Open-Meteo and turns network failures into a readable error, and the first tool:

```python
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


if __name__ == "__main__":
    mcp.run()
```

Three details are worth noticing:

- `@mcp.tool` registers the function. FastMCP builds the JSON schema of the arguments from the type hints and uses the docstring as the tool description the agent reads.
- `ToolError` is the way to report an expected problem. The message reaches the agent, which can explain it to the user or retry with another input.
- `mcp.run()` starts the server on **stdio**, the transport VS Code uses to launch local servers.

## Step 3 — Test it with MCP Inspector

Before connecting any agent, check the server with the official MCP Inspector, which is already installed in your project folder:

```bash
npm exec -- mcp-inspector uv run weather_server.py
```

It opens the inspector in your browser (if not, open the URL it prints). Connect to the server, list its tools, select `geocode_city`, and run it with `Madrid`. You should see coordinates and the `Europe/Madrid` time zone. Stop the inspector with `Ctrl+C`.

> On Windows PowerShell use `npm.cmd exec --` instead of `npm exec --`.

## Step 4 — Add the weather tools

A server with one tool is a demo; the interesting part is giving the agent tools that build on each other. Add the weather code table and three more tools **above** the `if __name__ == "__main__":` block:

```python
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
```

Run the inspector again, list the tools, and check that the four tools appear. Try `forecast` with `days = 10` to see the `ToolError` message, and `geocode_city` with a nonsense name.

> The complete file is available in [`part-2/weather_server.py`](../../part-2/weather_server.py) to compare with yours.

## Step 5 — Connect it to the agent

Create `.mcp.json` in the project folder:

```json
{
	"mcpServers": {
		"weather": {
			"type": "stdio",
			"command": "uv",
			"args": ["run", "--frozen", "weather_server.py"],
			"env": {
				"UV_DEFAULT_INDEX": "https://pypi.org/simple"
			},
			"tools": ["*"]
		}
	}
}
```

No token is needed. VS Code starts the server from the project folder, so `uv run` finds `pyproject.toml` and uses its `.venv`; `--frozen` stops `uv` from re-resolving the dependencies, so the lockfile stays untouched. `UV_DEFAULT_INDEX` points `uv` to the public PyPI. Then:

1. Open the Command Palette and run **MCP: List Servers**.
2. Start `weather`. The first start can take a few seconds.
3. If it fails, select the server and choose **Show Output**.

<details>
<summary><strong>Codex</strong></summary>

Codex does not read `.mcp.json`. Append this to `.codex/config.toml`:

```toml
[mcp_servers.weather]
command = "uv"
args = ["run", "--frozen", "weather_server.py"]
env = { UV_DEFAULT_INDEX = "https://pypi.org/simple" }
startup_timeout_sec = 60
```

Start a new conversation so Codex loads it.

</details>

## Step 6 — Use it from the chat

In **Agent** mode, check the tools with `#` (type `#weather`) and ask:

```text
What is the weather in Madrid right now? Use the weather MCP.
```

```text
Compare Sevilla and Oslo and tell me where I should wear a coat tomorrow.
```

```text
I travel to Barcelona on Friday. Give me the forecast for 5 days and recommend what to pack.
```

Notice how the agent chooses the tool by itself, fills the arguments from your sentence, and combines `forecast` or `compare_cities` results into a natural answer. Open **MCP: List Servers → weather → Show Output** to see each call the server received.

## Checkpoint

- [ ] The inspector lists `geocode_city`, `current_weather`, `forecast`, and `compare_cities`.
- [ ] An invalid input (`days = 10`, an unknown city) returns a readable error instead of crashing.
- [ ] The `weather` server shows **Running** in **MCP: List Servers**.
- [ ] The agent answers the three prompts using the tools.

## Extra challenges

1. Add a tool `air_quality(city)` using `https://air-quality-api.open-meteo.com/v1/air-quality` with `current=european_aqi,pm10,pm2_5`.
2. Add a `units` argument (`metric` or `imperial`) to `current_weather` and validate it.
3. Cache the geocoding result so the same city is not requested twice.
4. Expose the weather code table as an MCP **resource** with `@mcp.resource("weather://codes")`.
