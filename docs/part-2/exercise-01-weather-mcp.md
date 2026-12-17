# Exercise 1 — Build Your Own MCP Server

[← Back to README](../../README.md#part-2--build-your-own-mcp-server) · [← Setup](setup.md)

## Objective

Build an MCP server from scratch, test it, and let the agent use it. The server has one tool, `current_weather`, that returns the live weather of any city through the free [Open-Meteo](https://open-meteo.com/) APIs, which need no account and no API key.

You will see the three ideas behind every MCP server:

- a **tool** is a plain Python function: its name, type hints, and docstring become the contract the agent reads;
- the agent decides **when** to call the tool and fills its arguments from your sentence;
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
@mcp.tool
def current_weather(city: str) -> dict:
    """Return the current weather of a city: conditions, temperature, feels-like, humidity, and wind."""
    places = _get(GEOCODING_URL, {"name": city, "count": 1, "language": "en"}).get("results")
    if not places:
        raise ToolError(f"No city called '{city}' was found.")
    place = places[0]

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
        "conditions": WEATHER_CODES.get(current["weather_code"], f"WMO code {current['weather_code']}"),
        "temperature_c": current["temperature_2m"],
        "feels_like_c": current["apparent_temperature"],
        "humidity_pct": current["relative_humidity_2m"],
        "wind_kmh": current["wind_speed_10m"],
    }
```

`@mcp.tool` registers the function. FastMCP builds the JSON schema of the arguments from the type hints (`city: str`) and uses the docstring as the description the agent reads to decide when to call it. The tool makes two calls: first it turns the city name into coordinates, then it asks for the current weather at those coordinates.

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

## Checkpoint

- [ ] The inspector lists `current_weather` and returns the weather of Madrid.
- [ ] An unknown city returns a readable error instead of crashing.
- [ ] The `weather` server shows **Running** in **MCP: List Servers**.
- [ ] The agent answers the three prompts using the tool.

## Extra challenges

1. Add a `forecast(city: str, days: int = 3)` tool with the `daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum` and `forecast_days` parameters of the same API, and reject `days` outside 1–7 with a `ToolError`.
2. Add an `air_quality(city)` tool using `https://air-quality-api.open-meteo.com/v1/air-quality` with `current=european_aqi,pm10,pm2_5`.
3. Add a `units` argument (`metric` or `imperial`) to `current_weather` and validate it.
4. Expose the weather code table as an MCP **resource** with `@mcp.resource("weather://codes")`.
