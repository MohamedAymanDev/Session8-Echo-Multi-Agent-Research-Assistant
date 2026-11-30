"""swarm.py - the whole Swarm research assistant in ONE file.

3 agents hand the work to each other directly (no supervisor):
research_agent -> analysis_agent -> writer_agent

Run:  python swarm.py
Needs a .env file with GROQ_API_KEY and TAVILY_API_KEY.
"""
import os
import uuid

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph_swarm import create_handoff_tool, create_swarm
from tavily import TavilyClient

# ---------------------------------------------------------------------------
# Settings (API keys come from the .env file, never hardcoded)
# ---------------------------------------------------------------------------
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")


# ---------------------------------------------------------------------------
# Tool used by the Research Agent
# ---------------------------------------------------------------------------
def search_web(topic: str) -> str:
    """Search the web with Tavily and return titles, links and short contents."""
    try:
        client = TavilyClient(api_key=TAVILY_API_KEY)
        results = client.search(query=topic, max_results=5).get("results", [])
        if not results:
            return "No results found."
        return "\n\n".join(f"{r['title']}\n{r['url']}\n{r['content']}" for r in results)
    except Exception as error:
        return f"Search failed: {error}"


# ---------------------------------------------------------------------------
# Build the swarm: 3 agents, each with a handoff tool to the next one
# ---------------------------------------------------------------------------
def build_swarm():
    llm = ChatGroq(model=GROQ_MODEL, api_key=GROQ_API_KEY, temperature=0)

    # Agent 1: searches the web, then hands off to analysis
    research_agent = create_agent(
        llm,
        tools=[
            search_web,
            create_handoff_tool(agent_name="analysis_agent",
                                description="Transfer to the analysis agent after the research is done."),
        ],
        system_prompt=("You are the Research Agent. Use search_web to research the user's topic, "
                       "then transfer to the analysis_agent. Do not write the report."),
        name="research_agent",
    )

    # Agent 2: analyzes the research, then hands off to the writer
    analysis_agent = create_agent(
        llm,
        tools=[
            create_handoff_tool(agent_name="writer_agent",
                                description="Transfer to the writer agent after the analysis is done."),
        ],
        system_prompt=("You are the Analysis Agent. Analyze the research found in the conversation. "
                       "Write: Key Insights, Advantages, Disadvantages, Challenges. "
                       "Then transfer to the writer_agent."),
        name="analysis_agent",
    )

    # Agent 3: writes the final report and talks to the user
    writer_agent = create_agent(
        llm,
        tools=[
            create_handoff_tool(agent_name="research_agent",
                                description="Transfer to the research agent if the user asks for a NEW topic."),
        ],
        system_prompt=("You are the Writer Agent. Write a professional report in Markdown using the "
                       "research and the analysis from the conversation. Use exactly these sections: "
                       "Introduction, Main Findings, Analysis, Conclusion. Start with a title. "
                       "If the user asks to edit the report, edit it. "
                       "For a new topic, transfer to the research_agent."),
        name="writer_agent",
    )

    # The swarm: research_agent answers first. The checkpointer remembers the active agent.
    swarm = create_swarm([research_agent, analysis_agent, writer_agent],
                         default_active_agent="research_agent")
    return swarm.compile(checkpointer=InMemorySaver())


# ---------------------------------------------------------------------------
# Run from the terminal
# ---------------------------------------------------------------------------
def main():
    if not GROQ_API_KEY or not TAVILY_API_KEY:
        print("Please set GROQ_API_KEY and TAVILY_API_KEY in your .env file.")
        return

    topic = input("Research topic: ").strip() or "The Future of Artificial Intelligence"
    swarm = build_swarm()
    config = {"configurable": {"thread_id": str(uuid.uuid4())},
              "recursion_limit": 25}  # stops handoff loops
    message = {"messages": [{"role": "user", "content": f"Write a research report about: {topic}"}]}
    final_report = ""

    try:
        # Each update is named after the agent that just finished its turn
        for update in swarm.stream(message, config, stream_mode="updates"):
            for agent_name, output in update.items():
                print(f"[done] {agent_name}")
                if agent_name == "writer_agent":
                    for msg in output["messages"]:
                        if msg.type == "ai" and msg.content and not msg.tool_calls:
                            final_report = msg.content
    except GraphRecursionError:
        print("The agents kept passing the task to each other. Please try again.")
        return
    except Exception as error:
        print(f"Something went wrong: {error}")
        return

    print("\n" + final_report)


if __name__ == "__main__":
    main()
