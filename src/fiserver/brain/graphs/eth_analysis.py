"""ETH comprehensive analysis graph.

Flow:
  user_query
      └─> agent_node  (LLM decides which tools to call)
              └─> tool_node  (executes tool calls)
                      └─> agent_node  (LLM reasons over results)
                              └─> END  (final conclusion)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Annotated

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from fiserver.brain.llm import ModelTier, get_llm
from fiserver.brain.tools import ALL_TOOLS


# ---------- State ----------

class GraphState:
    messages: Annotated[list[BaseMessage], add_messages]


# ---------- Input / Output ----------

@dataclass
class ETHAnalysisInput:
    query: str
    symbol: str = "ETHUSDT"
    interval: str = "4h"


@dataclass
class ETHAnalysisOutput:
    conclusion: str
    messages: list[BaseMessage] = field(default_factory=list)


# ---------- Nodes ----------

def build_agent_node(llm_with_tools):  # type: ignore[return]
    async def agent_node(state: dict) -> dict:
        messages = state["messages"]
        response: AIMessage = await llm_with_tools.ainvoke(messages)
        return {"messages": [response]}
    return agent_node


def should_continue(state: dict) -> str:
    """Route: if the last message has tool calls, go to tools; else end."""
    last: BaseMessage = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        return "tools"
    return END


# ---------- Graph builder ----------

def build_eth_analysis_graph() -> StateGraph:
    llm = get_llm(ModelTier.ADVANCED).bind_tools(ALL_TOOLS)

    graph = StateGraph(dict)
    graph.add_node("agent", build_agent_node(llm))
    graph.add_node("tools", ToolNode(ALL_TOOLS))

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")

    return graph.compile()


_compiled_graph = None


def get_eth_analysis_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_eth_analysis_graph()
    return _compiled_graph


# ---------- Public entry point ----------

async def run_eth_analysis(inp: ETHAnalysisInput) -> ETHAnalysisOutput:
    """Run the ETH analysis ReAct loop and return the final LLM conclusion."""
    system_prompt = (
        "You are a professional crypto market analyst specializing in Ethereum (ETH). "
        "Use the available tools to gather data and perform thorough technical analysis. "
        f"Focus on {inp.symbol} on the {inp.interval} timeframe. "
        "Provide a clear, concise conclusion with a directional bias (bullish/bearish/neutral) "
        "and key price levels to watch."
    )

    initial_messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": inp.query},
    ]

    graph = get_eth_analysis_graph()
    final_state = await graph.ainvoke({"messages": initial_messages})

    messages: list[BaseMessage] = final_state["messages"]
    conclusion = messages[-1].content if messages else "No conclusion generated."

    return ETHAnalysisOutput(conclusion=str(conclusion), messages=messages)
