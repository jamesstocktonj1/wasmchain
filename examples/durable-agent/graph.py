"""A three-step LangGraph graph whose progress is saved in NATS KV.

``flaky`` fails half the time. Sending the same request again resumes there,
without repeating ``plan``.
"""

import asyncio
import os
import secrets

from langchain_core.messages import AIMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, MessagesState, StateGraph

from wasmchain.durable import WasmNatsSaver


class State(MessagesState):
    plan: str


async def _ask(instructions: str, state: State) -> AIMessage:
    model = ChatOllama(
        model=os.environ.get("OLLAMA_MODEL", "qwen3:0.6b"),
        base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
        reasoning=False,
    )
    return await model.ainvoke([SystemMessage(instructions), *state["messages"]])


async def _plan(state: State) -> dict:
    print("step: plan", flush=True)
    reply = await _ask("In one sentence, say how you will answer the last message.", state)
    return {"plan": reply.text}


async def _flaky(state: State) -> dict:
    # Not `random`: its seed can be fixed when the component is built.
    if secrets.randbelow(2):
        print("step: flaky failed", flush=True)
        raise RuntimeError("the flaky step failed; send the same request again")
    print("step: flaky passed", flush=True)
    return {}


async def _answer(state: State) -> dict:
    print("step: answer", flush=True)
    # Set STEP_DELAY to have time to stop the host midway and see the run resume.
    await asyncio.sleep(float(os.environ.get("STEP_DELAY", "0")))
    return {"messages": [await _ask(f"Answer briefly. Your plan: {state['plan']}", state)]}


_builder = StateGraph(State)
_builder.add_node("plan", _plan)
_builder.add_node("flaky", _flaky)
_builder.add_node("answer", _answer)
_builder.add_edge(START, "plan")
_builder.add_edge("plan", "flaky")
_builder.add_edge("flaky", "answer")
_builder.add_edge("answer", END)
# Threads are forgotten a day after their last step.
graph = _builder.compile(checkpointer=WasmNatsSaver(ttl=24 * 60 * 60))
