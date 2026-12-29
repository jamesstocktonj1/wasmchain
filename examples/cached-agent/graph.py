"""A two-step graph that shows both caches.

``research`` is slow, so LangGraph caches its result for the question. ``answer``
calls the model, whose responses LangChain caches.
"""

import asyncio
import os
from typing import TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph
from langgraph.types import CachePolicy

from wasmchain.cache import WasmKeyValueCache, WasmKeyValueNodeCache

# No TTL: the in-memory backend of `wash dev` rejects one.
_llm_cache = WasmKeyValueCache()


class State(TypedDict):
    question: str
    notes: str
    answer: str


async def _research(state: State) -> dict:
    print("step: research", flush=True)
    # Stands in for a slow search or database query.
    await asyncio.sleep(2)
    return {"notes": "Answer in one short sentence."}


async def _answer(state: State) -> dict:
    print("step: answer", flush=True)
    model = ChatOllama(
        model=os.environ.get("OLLAMA_MODEL", "qwen3:0.6b"),
        base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
        reasoning=False,
        cache=_llm_cache,
    )
    reply = await model.ainvoke(
        [SystemMessage(state["notes"]), HumanMessage(state["question"])])
    return {"answer": reply.text}


_builder = StateGraph(State)
# Only the question decides whether a cached result applies.
_builder.add_node("research", _research, cache_policy=CachePolicy(
    key_func=lambda state: state["question"]))
_builder.add_node("answer", _answer)
_builder.add_edge(START, "research")
_builder.add_edge("research", "answer")
_builder.add_edge("answer", END)
graph = _builder.compile(cache=WasmKeyValueNodeCache())
