"""
Analytics Agent — LangGraph graph that connects to PostgreSQL and MongoDB via MCP.

MCP servers are initialised lazily on the first request and kept alive for the
server's lifetime (no __aexit__ called), so subprocesses are created once and
reused across all subsequent turns.  Both servers are started as stdio subprocesses
inside LangGraph's own event loop, which eliminates cross-loop transport issues.
"""

import os
from typing import TypedDict, Annotated, Literal

from dotenv import load_dotenv
from langchain_core.messages import AnyMessage, SystemMessage, ToolMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import AzureChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

from analytics_agent.prompts import SYSTEM_PROMPT

load_dotenv()

# ---------------------------------------------------------------------------
# MCP server configuration — stdio subprocesses, started once at first use
# ---------------------------------------------------------------------------

_POSTGRES_URL = os.environ.get(
    "POSTGRES_URL",
    "postgresql://analytics:analytics123@localhost:5433/retail_analytics",
)
_MONGODB_URL = os.environ.get(
    "MONGODB_URL",
    "mongodb://localhost:27018/retail_analytics",
)

MCP_CONFIG: dict = {
    "postgres": {
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-postgres", _POSTGRES_URL],
        "transport": "stdio",
    },
    "mongodb": {
        "command": "npx",
        "args": ["-y", "mongodb-mcp-server"],
        "env": {
            **os.environ,
            "MDB_MCP_CONNECTION_STRING": _MONGODB_URL,
        },
        "transport": "stdio",
    },
}

# Module-level MCP state — initialised lazily on first graph invocation.
# Because __aenter__ is called inside an async node (i.e. inside LangGraph's
# event loop), the subprocess transports are bound to that same loop and all
# subsequent tool calls run on the same loop without cross-loop issues.
_mcp_client: MultiServerMCPClient | None = None
_mcp_tools: list | None = None


async def _get_tools() -> list:
    global _mcp_client, _mcp_tools
    if _mcp_tools is not None:
        return _mcp_tools
    _mcp_client = MultiServerMCPClient(MCP_CONFIG)
    _mcp_tools = await _mcp_client.get_tools()
    return _mcp_tools


# ---------------------------------------------------------------------------
# LLM — lazy so that module import succeeds without credentials present
# ---------------------------------------------------------------------------

_model: AzureChatOpenAI | None = None


def _get_model() -> AzureChatOpenAI:
    global _model
    if _model is None:
        _model = AzureChatOpenAI(
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            azure_deployment=os.environ.get("AZURE_OPENAI_DEPLOYMENT", "gpt-4.1"),
            api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            temperature=0,
            streaming=True,
        )
    return _model


# ---------------------------------------------------------------------------
# Graph state
# ---------------------------------------------------------------------------

class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    schema_context: str   # populated once per conversation thread


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------

async def load_schema_node(state: State) -> dict:
    """Query live schema from both databases and cache it in thread state."""
    import re
    tools = await _get_tools()
    tool_map = {t.name: t for t in tools}
    parts: list[str] = []

    # --- PostgreSQL schema via the `query` tool ---
    if "query" in tool_map:
        try:
            result = await tool_map["query"].ainvoke({
                "sql": (
                    "SELECT t.table_name, c.column_name, c.data_type, c.is_nullable "
                    "FROM information_schema.tables t "
                    "JOIN information_schema.columns c "
                    "  ON t.table_name = c.table_name AND t.table_schema = c.table_schema "
                    "WHERE t.table_schema = 'public' "
                    "ORDER BY t.table_name, c.ordinal_position"
                )
            })
            parts.append(f"### PostgreSQL schema\n{result}")
        except Exception as exc:
            parts.append(f"### PostgreSQL schema\nUnavailable: {exc}")

    # --- MongoDB: list collections then sample schema per collection ---
    # Tool is named "list-collections" (hyphenated) and requires a database argument.
    mongo_db = _MONGODB_URL.rsplit("/", 1)[-1]  # "retail_analytics"
    if "list-collections" in tool_map:
        try:
            collections_result = await tool_map["list-collections"].ainvoke({"database": mongo_db})
            schema_lines = [str(collections_result)]

            if "collection-schema" in tool_map:
                coll_names = re.findall(r'"name":\s*"([^"]+)"', str(collections_result))
                for coll_name in coll_names[:10]:
                    try:
                        coll_schema = await tool_map["collection-schema"].ainvoke(
                            {"database": mongo_db, "collection": coll_name}
                        )
                        schema_lines.append(f"\n  {coll_name} schema:\n  {coll_schema}")
                    except Exception:
                        pass

            parts.append(f"### MongoDB schema (database: {mongo_db})\n" + "\n".join(schema_lines))
        except Exception as exc:
            parts.append(f"### MongoDB collections\nUnavailable: {exc}")

    return {"schema_context": "\n\n".join(parts) or "Schema not available"}


async def analyst_node(state: State) -> dict:
    """LLM node with MCP tools bound.  Streams token-by-token via LangGraph."""
    tools = await _get_tools()
    bound_model = _get_model().bind_tools(tools)

    system_content = SYSTEM_PROMPT
    if state.get("schema_context"):
        system_content += f"\n\n## Live Database Schema\n{state['schema_context']}"

    messages = [SystemMessage(content=system_content)] + list(state["messages"])
    response = await bound_model.ainvoke(messages)
    return {"messages": [response]}


async def tool_executor_node(state: State) -> dict:
    """Execute every tool call emitted by the analyst in one batch."""
    tools = await _get_tools()
    tool_map = {t.name: t for t in tools}

    results: list[ToolMessage] = []
    for call in state["messages"][-1].tool_calls:
        tool_name = call["name"]
        if tool_name in tool_map:
            try:
                output = await tool_map[tool_name].ainvoke(call["args"])
            except Exception as exc:
                output = f"Error running {tool_name}: {exc}"
        else:
            output = (
                f"Tool '{tool_name}' not found. "
                f"Available: {list(tool_map.keys())}"
            )
        results.append(
            ToolMessage(
                content=str(output),
                tool_call_id=call["id"],
                name=tool_name,
            )
        )
    return {"messages": results}


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------

def route_start(state: State) -> Literal["load_schema", "analyst"]:
    """Skip schema loading when it is already cached for this thread."""
    return "analyst" if state.get("schema_context") else "load_schema"


def route_analyst(state: State) -> Literal["tools", "__end__"]:
    last = state["messages"][-1]
    if getattr(last, "tool_calls", None):
        return "tools"
    return END


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------

_builder = StateGraph(State)
_builder.add_node("load_schema", load_schema_node)
_builder.add_node("analyst", analyst_node)
_builder.add_node("tools", tool_executor_node)

_builder.add_conditional_edges(START, route_start)
_builder.add_edge("load_schema", "analyst")
_builder.add_conditional_edges("analyst", route_analyst)
_builder.add_edge("tools", "analyst")

graph = _builder.compile()
