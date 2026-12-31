"""An agent that finds people at newly funded companies.

pip install langchain-fsome langchain langchain-anthropic
Set FSOME_API_KEY and ANTHROPIC_API_KEY first.
"""

from langchain.agents import create_agent

from langchain_fsome import FSOMEToolkit

agent = create_agent("anthropic:claude-sonnet-5-6", tools=FSOMEToolkit().get_tools())
answer = agent.invoke({"messages": [("user", "Which German companies raised a Series A in the past 30 days? Name the VP Sales of one of them.")]})
print(answer["messages"][-1].content)
