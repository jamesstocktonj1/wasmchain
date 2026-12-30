"""A one-node LangGraph graph that answers a question with an Ollama model.

Each run is traced to LangSmith over ``wasi:otel``.
"""

import os

from langchain_ollama import ChatOllama
from langgraph.graph import END, START, MessagesState, StateGraph

from wasmchain.tracing import LangSmithTracer


async def _call_model(state: MessagesState) -> dict:
    model = ChatOllama(
        model="qwen3:0.6b",
        base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
    )
    messages = [("system", "You are a helpful assistant"), *state["messages"]]
    return {"messages": [await model.ainvoke(messages)]}


_builder = StateGraph(MessagesState)
_builder.add_node("model", _call_model)
_builder.add_edge(START, "model")
_builder.add_edge("model", END)
graph = _builder.compile()


async def ask(question: str) -> str:
    """Run the graph and return the reply as plain text."""
    result = await graph.ainvoke(
        {"messages": [{"role": "user", "content": question}]},
        config={"callbacks": [LangSmithTracer()], "run_name": "basic-graph"},
    )
    content = result["messages"][-1].content
    if isinstance(content, str):
        return content
    # Some providers return a list of content blocks.
    return "".join(b if isinstance(b, str) else b.get("text", "") for b in content)
