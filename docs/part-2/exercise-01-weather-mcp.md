# Exercise 1 — Build Your Own MCP Server

[← Back to README](../../README.md#part-2--build-your-own-mcp-server) · [← Setup](setup.md)

## Objective

Build an MCP server from scratch, test it, and let the agent use it. It starts with one tool, `current_weather`, that returns the live weather of any city through the free [Open-Meteo](https://open-meteo.com/) APIs, which need no account and no API key. Then you grow it into a complete local server with more tools, **resources**, a **resource template**, a **prompt**, and progress reporting, so you see every piece an MCP server can expose.

You will see the ideas behind every MCP server:

- a **tool** is a plain Python function: its name, type hints, and docstring become the contract the agent reads;
- the agent decides **when** to call the tool and fills its arguments from your sentence;
- a **resource** is read-only data identified by a URI, and a **prompt** is a reusable instruction the user chooses;
- the server is a normal program that talks to the outside world, so **errors are your responsibility**.

## Step 1 — Create the server

Open your project folder, `agentsdata-workshop-part2`, in VS Code. It already has a Python virtual environment (`.venv`) with FastMCP, `httpx`, and `truststore`; `uv run` always uses it, so you never activate anything. Open a terminal in VS Code (**Terminal → New Terminal**) and check it:

```bash
uv run python -c "import fastmcp; print(fastmcp.__version__)"
```

Create `weather_server.py` in the project folder with the server object, a helper that calls Open-Meteo, and the start-up code:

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
    instructions="Check the current weather of any city using Open-Meteo.",
)


def _get(url: str, params: dict) -> dict:
    try:
        response = httpx.get(url, params=params, timeout=10, verify=SSL_CONTEXT)
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise ToolError(f"Open-Meteo is not available: {error}") from error
    return response.json()


if __name__ == "__main__":
    mcp.run()
```

What each part does:

- `FastMCP(...)` creates the server. Its `instructions` tell the agent what the server is for.
- `_get` calls the API and turns any network failure into a `ToolError`, the way to report an expected problem. The message reaches the agent, which can explain it to the user.
- `WEATHER_CODES` translates the numeric weather codes of Open-Meteo into words.
- `mcp.run()` starts the server on **stdio**, the transport VS Code uses to launch local servers.

> `truststore` is only needed when your network inspects HTTPS traffic. Without it, requests fail with `CERTIFICATE_VERIFY_FAILED`.

## Step 2 — Write the tool

Add the tool **above** the `if __name__ == "__main__":` block:

```python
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
```

`@mcp.tool` registers the function. FastMCP builds the JSON schema of the arguments from the type hints (`city: str`) and uses the docstring as the description the agent reads to decide when to call it. The tool makes two calls: first `_find_city` turns the city name into coordinates, then it asks for the current weather at those coordinates. The coordinates are returned too: together with the time they identify a location without ambiguity.

Save the file.

> The complete file is available in [`part-2/weather_server.py`](../../part-2/weather_server.py) to compare with yours.

## Step 3 — Test it with MCP Inspector

Before connecting any agent, check the server with the official MCP Inspector, which is already installed in your project folder:

```bash
npm exec -- mcp-inspector uv run weather_server.py
```

It opens the inspector in your browser (if not, open the URL it prints). Connect to the server, list its tools, select `current_weather`, and run it with `Madrid`. You should see the conditions, temperature, humidity, and wind. Run it again with a made-up name such as `Zzzqqq` to see the `ToolError` message. Stop the inspector with `Ctrl+C`.

> On Windows PowerShell use `npm.cmd exec --` instead of `npm exec --`.

## Step 4 — Connect it to the agent

Make sure `weather_server.py` is saved first: VS Code may start the server as soon as the configuration file exists. Then create `.mcp.json` in the project folder:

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

No token is needed. VS Code starts the server from the project folder, so `uv run` finds `pyproject.toml` and uses its `.venv`; `--frozen` stops `uv` from re-resolving the dependencies. `UV_DEFAULT_INDEX` points `uv` to the public PyPI. Then:

1. Open the Command Palette and run **MCP: List Servers**.
2. Start `weather`, or restart it if it is already listed. The first start can take a few seconds.
3. If it fails, select the server and choose **Show Output**. `Failed to spawn: weather_server.py` means the file did not exist or was not saved when the server started: save it and restart the server.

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

## Step 5 — Use it from the chat

In **Agent** mode, check the tool with `#` (type `#weather`) and ask:

```text
What is the weather in Madrid right now? Use the weather MCP.
```

```text
Is it warmer in Sevilla or in Oslo right now?
```

```text
I am going out for a walk in London. Do I need an umbrella or a coat?
```

Notice how the agent chooses the tool by itself, fills `city` from your sentence, calls the tool twice when you mention two cities, and turns the JSON result into a natural answer. Open **MCP: List Servers → weather → Show Output** to see each call the server received.

## Step 6 — Add more tools

A server rarely has a single tool. Add a second data source and two more tools. First add the air quality URL next to the other constants:

```python
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
```

Then add these tools **above** the `if __name__ == "__main__":` block:

```python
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
```

`forecast` returns several rows in one call and validates its argument, and `air_quality` comes from a different API. Every response carries `latitude` and `longitude`, so results from different tools can be joined by location and time.

Now add a tool that reports **progress and logs** while it works. Change the import to `from fastmcp import Context, FastMCP` and add:

```python
@mcp.tool
async def forecast_many(cities: list[str], days: int, ctx: Context) -> list[dict]:
    """Return the daily forecast of several cities in one call, reporting progress after each city."""
    if not cities:
        raise ToolError("Provide at least one city.")
    results = []
    for index, city in enumerate(cities, start=1):
        await ctx.info(f"Fetching forecast for {city} ({index}/{len(cities)})")
        results.append(forecast(city, days))
        await ctx.report_progress(index, len(cities))
    return results
```

FastMCP injects the `Context` by its type hint; it is not an argument the agent fills. `ctx.info` sends a log message and `ctx.report_progress` tells the client how far a long call is.

## Step 7 — Add resources and a prompt

Tools are called by the agent. The other pieces are offered to the user or the application. Add `import json` at the top of the file and these pieces above the `if __name__ == "__main__":` block:

```python
@mcp.resource("weather://codes", mime_type="application/json")
def weather_codes() -> dict:
    """Table that translates the WMO weather codes into words."""
    return {str(code): text for code, text in WEATHER_CODES.items()}


@mcp.resource("weather://schema", mime_type="application/json")
def output_schema() -> dict:
    """Fields and units returned by each tool, to design a table before ingesting."""
    location = {"city": "text", "latitude": "degrees", "longitude": "degrees"}
    return {
        "current_weather": {
            **location,
            "observed_at": "local ISO time",
            "conditions": "text",
            "temperature_c": "°C",
            "feels_like_c": "°C",
            "humidity_pct": "%",
            "wind_kmh": "km/h",
        },
        "forecast": {
            **location,
            "days": {
                "date": "YYYY-MM-DD",
                "conditions": "text",
                "temperature_max_c": "°C",
                "temperature_min_c": "°C",
                "precipitation_mm": "mm",
            },
        },
        "air_quality": {**location, "observed_at": "local ISO time", "european_aqi": "index", "pm10": "µg/m³", "pm2_5": "µg/m³"},
        "natural_keys": {"current_weather": "latitude, longitude, observed_at", "forecast": "latitude, longitude, date", "air_quality": "latitude, longitude, observed_at"},
    }


@mcp.resource("weather://city/{city}/profile", mime_type="application/json")
def city_profile(city: str) -> str:
    """Location data of a city: coordinates, country, and time zone."""
    place = _find_city(city)
    return json.dumps(
        {
            "city": _label(place),
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "timezone": place.get("timezone"),
            "population": place.get("population"),
        }
    )


@mcp.prompt
def ingest_report(cities: str, days: int = 7) -> str:
    """Guide the agent to collect forecast and air quality for several cities into one table."""
    return (
        f"Using the weather MCP, collect the {days}-day forecast and the current air quality for: {cities}.\n"
        "1. Read the weather://schema resource to know the fields, units, and natural keys.\n"
        "2. Call forecast_many for the forecast and air_quality for each city.\n"
        "3. Join both sources by latitude, longitude, and date, with one row per city and day.\n"
        "4. Remove duplicates by the natural keys and report any city that failed."
    )
```

What each piece is:

- `weather://codes` and `weather://schema` are **resources**: fixed, read-only data with a URI. The schema lists fields, units, and the natural key of each tool, so whoever designs a table does not have to read the code.
- `weather://city/{city}/profile` is a **resource template**: the `{city}` part of the URI becomes the function argument, so one function serves any city.
- `ingest_report` is a **prompt**: a reusable instruction with arguments that the user picks, instead of one the agent decides to run.

Save the file and restart the server (**MCP: List Servers → weather → Restart**) so the client reloads its tools, resources, and prompt.

> The complete file, with every step of this exercise, is in [`part-2/weather_server.py`](../../part-2/weather_server.py).

## Step 8 — Try every piece

Run the inspector again (Step 3) and look at its **Tools**, **Resources**, and **Prompts** tabs. List the tools, read `weather://codes`, read `weather://city/Madrid/profile`, run `forecast_many` with `["Madrid", "Oslo"]` and `2` days and watch the progress, and get the `ingest_report` prompt.

In VS Code chat:

- **Resources:** use **Add Context… → MCP Resources**, choose `weather://schema`, and ask: `Which columns would a table need to store the forecast?`
- **Prompt:** type `/` and pick the `ingest_report` prompt of the `weather` server. Fill in `cities` (for example `Madrid, Sevilla, Oslo`) and `days`.
- **Tools:** ask `Give me the 5-day forecast of Madrid and Oslo and tell me which one has the better air quality.`

> This server only **reads** data. Where the results are stored belongs to a different exercise; the schema and natural keys give you what you need to design it.

## Checkpoint

- [ ] The inspector lists `current_weather` and returns the weather of Madrid.
- [ ] An unknown city returns a readable error instead of crashing.
- [ ] The `weather` server shows **Running** in **MCP: List Servers**.
- [ ] The agent answers the three prompts using the tool.
- [ ] `forecast` rejects `days=9` with a readable error, and `forecast_many` shows progress for two cities.
- [ ] The inspector lists the resources `weather://codes` and `weather://schema`, the template `weather://city/{city}/profile`, and the prompt `ingest_report`.

## Extra challenges

1. Add a `units` argument (`metric` or `imperial`) to `current_weather` and validate it.
2. Add a `weather://city/{city}/summary` resource template that returns today's forecast of a city.
3. Add a prompt `compare_cities(city_a, city_b)` that tells the agent how to compare their weather and air quality.
4. Make `forecast_many` return the cities that failed next to the ones that worked instead of stopping at the first error.
