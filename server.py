from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Weather Server")


@mcp.tool()
def get_weather(city: str) -> str:
    """Get sample weather information for a city."""
    weather_data = {
        "hyderabad": "Sunny, 28°C",
        "bangalore": "Cloudy, 24°C",
        "chennai": "Hot, 32°C",
    }
    return weather_data.get(city.lower(), "Weather information not available")


@mcp.tool()
def get_capital(country: str) -> str:
    """Get the capital of a country."""
    capitals = {
        "india": "New Delhi",
        "usa": "Washington DC",
        "uk": "London",
    }
    return capitals.get(country.lower(), "Capital not found")


if __name__ == "__main__":
    mcp.run(transport="stdio")
