from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., description="The user's message")
    server: str = Field("weather", description="Which MCP server to use")


class ChatResponse(BaseModel):
    answer: str
    tools_used: list[str] = Field(default_factory=list)
