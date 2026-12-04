
import re
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langchain_ollama import ChatOllama
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import create_model

from models import ChatRequest, ChatResponse

# MCP Weather Server Configuration
SERVERS = {
    "weather": StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("server.py"))],
    )
}

sessions = {}


# MCP Server Connection
@asynccontextmanager
async def lifespan(app: FastAPI):
    async with stdio_client(SERVERS["weather"]) as (
        read_stream, write_stream
    ), ClientSession(read_stream, write_stream) as session:
        await session.initialize()
        sessions["weather"] = session
        yield


app = FastAPI(lifespan=lifespan)


# Local Ollama Model
llm = ChatOllama(
    model="llama3.2:3b",
    temperature=0,
    base_url="http://host.docker.internal:11434",
)


# Create Pydantic Model from MCP Tool Schema
def make_args_model(tool):
    properties = tool.inputSchema.get("properties", {})
    required = tool.inputSchema.get("required", [])

    type_map = {
        "string": str,
        "integer": int,
        "number": float,
        "boolean": bool,
    }

    fields = {}

    for name, details in properties.items():
        python_type = type_map.get(
            details.get("type"), str
        )

        fields[name] = (
            python_type,
            ... if name in required else None
        )

    return create_model(
        f"{tool.name.title().replace('_', '')}Args",
        **fields
    )


# MCP Agent Execution
async def run_agent(llm, session, tools, query):

    # STEP 1: Direct Weather Question Routing
#Why we used r"\b(?:in|for)\s+([a-zA-Z][a-zA-Z\s-]*?)(?:\s+(?:today|now|tomorrow))?\s*[?.!,]*$", is below: sometimes ollama might think and provide an answer even for the city we didnt defined  
## Extract the city name from the user's weather question using Regular Expressions (Regex).
# Example: "What is the weather in Hyderabad today?" -> "Hyderabad"
# re.search() looks for the words "in" or "for", followed by the city name.
# It also ignores optional words like today, now, or tomorrow and punctuation.
# re.IGNORECASE allows matching both uppercase and lowercase letters.    
    if "weather" in query.lower():

        match = re.search(
            r"\b(?:in|for)\s+([a-zA-Z][a-zA-Z\s-]*?)(?:\s+(?:today|now|tomorrow))?\s*[?.!,]*$",
            query,
            re.IGNORECASE
        )

        if not match:
            return "Please specify a city to check the weather.", []

        city = match.group(1).strip()

        # Call MCP Weather Tool Directly
        result = await session.call_tool(
            "get_weather",
            arguments={"city": city}
        )

        answer = "\n".join(
            item.text
            for item in result.content
            if hasattr(item, "text")
        )

        return answer, ["get_weather"]

    # STEP 2: Create LangChain Tools from MCP Tools
    langchain_tools = []

    for mcp_tool in tools.tools:

        async def execute_tool(
            _tool_name=mcp_tool.name, **kwargs
        ):
            result = await session.call_tool(
                _tool_name,
                arguments=kwargs
            )

            return "\n".join(
                item.text
                for item in result.content
                if hasattr(item, "text")
            )

        langchain_tools.append(
            StructuredTool.from_function(
                coroutine=execute_tool,
                name=mcp_tool.name,
                description=mcp_tool.description or "",
                args_schema=make_args_model(mcp_tool),
            )
        )

    # STEP 3: Invoke LLM if No Tools Are Available
    if not langchain_tools:
        response = await llm.ainvoke(query)
        return response.content, []

    # STEP 4: Bind MCP Tools to Ollama
    llm_with_tools = llm.bind_tools(langchain_tools)

    messages = [HumanMessage(content=query)]
    tools_used = []

    # STEP 5: Tool Calling Loop
    for _ in range(5):

        response = await llm_with_tools.ainvoke(messages)

        if not response.tool_calls:
            return response.content, tools_used

        messages.append(response)

        # STEP 6: Execute Selected MCP Tool
        for tool_call in response.tool_calls:

            selected_tool = next(
                tool for tool in langchain_tools
                if tool.name == tool_call["name"]
            )

            result = await selected_tool.ainvoke(
                tool_call["args"]
            )

            tools_used.append(selected_tool.name)

            messages.append(
                ToolMessage(
                    content=str(result),
                    tool_call_id=tool_call["id"],
                )
            )

    return (
        "I couldn't complete the tool request. Please try again.",
        tools_used
    )


# FastAPI Chat Endpoint
@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):

    if req.server not in sessions:
        raise HTTPException(
            status_code=400,
            detail=f"MCP server '{req.server}' is not running. Available: weather",
        )

    session = sessions[req.server]

    tools = await session.list_tools()

    answer, tools_used = await run_agent(
        llm,
        session,
        tools,
        req.query
    )

    return ChatResponse(
        answer=answer,
        tools_used=tools_used
    )
