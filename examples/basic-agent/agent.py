"""A LangChain agent without tools that answers a question with an Ollama model."""

import os

from langchain.agents import create_agent
from langchain_ollama import ChatOllama


async def ask(question: str) -> str:
    """Run the agent and return the reply as plain text."""
    model = ChatOllama(
        model="qwen3:0.6b",
        base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
    )
    agent = create_agent(model, system_prompt="You are a helpful assistant")
    result = await agent.ainvoke({"messages": [{"role": "user", "content": question}]})
    return result["messages"][-1].text
