
from google.adk.agents import Agent
from google.adk.models import LiteLlm



#tool
def get_course_price(course_name:str) -> dict:
    """return price of a course"""
    print("executing tool")

    return {
        "course":course_name,
        "fee":"9999"
    }
# agent callback

def before_agent(callback_context):
    print("before agent callback")
    return None

def after_agent(callback_context):
    print("after model context")
    return None

# model callbacks

def before_model(callback_context, llm_request):
    print("before model ")
    return None

def after_model(callback_context, llm_request):
    print("after model callback")
    return None


# tools callback

def before_tool(tool, args, tool_context):
    print("before tool")
    print("tools", tool.name)
    print("args", args)
    return None

def after_tool(tool, args, tool_context, tool_response):
    print("after tool callback")
    print("response", tool_response)
    return None


# -----------------------------------
# AGENT
# -----------------------------------

root_agent = Agent(
    name="course_agent",
    model=LiteLlm(model = "groq/openai/gpt-oss-120b"),
    instruction=(
        "You are a course pricing assistant. "
        "Always call get_course_price when asked "
        "about the price or availability of a course. "
        "Use the tool result to answer the user. "
        "Do not invent prices."
    ),
    tools=[get_course_price],
    before_agent_callback= before_agent,
    after_agent_callback= after_agent,
    before_model_callback=before_model,
    after_model_callback=after_model,
    before_tool_callback=before_tool,
    after_tool_callback=after_tool
)