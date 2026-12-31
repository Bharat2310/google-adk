def initialise_student(callback_context):
    print("BEFORE AGENT CALLBACK")
    state = callback_context.state

    if not state.get("initialized"):
        state["student_name"] = "student1"
        state["student_email"] = "student1@example.com"

        state["ticket_count"] = 0
        state["last_ticket_id"] = None

        state["initialised"] = True

        print(">>> STUDENT STATE INITIALIZED")
    return None

def give_info(callback_context, llm_request):
    print("BEFORE MODEL CALLBACK")
    state = callback_context.state
    name = state.get("student_name", "Student")
    email = state.get("student_email", "unknown")
    llm_request.append_instructions([
        f"current student name:{name}",
        f"current student email:{email}"
    ])

    return None

def authorisation(tool, args, tool_context):
    if tool.name == "get_enrollement_stat":
        email = args.get("email").lower().strip()
        input_email = tool_context.state.get("student_email", "").lower().strip()
        if input_email!=email:
            print("Authorisation error")
            return {
                "status":"error",
                "message": "you are only allowed to access your own data"
            }
        print("ATHORISATION SUCCESSFULL")
    return None


def save_cache(tool, args, tool_context, tool_reponse):
    if tool.name == "get_courses":
        tool_context.state["cached_courses"] = tool_reponse
        print('CACHED COURSE INFORMATION')
    return None



def check_cache(tool, args, tool_context):
    if tool.name == "get_courses":
        cache = tool_context.state.get("cached_courses")
        if cache is not None:
            print('CACHED DATA FOUND')
            return cache
        print("NOT CACHED YET")
    return None
            


def update_ticket_count(tool, args, tool_context, tool_response ):
    if tool.name == "create_support_ticket":
        if tool_response.get("status") == "success":
            ticket_count = tool_context.state.get('ticket_count',0)
            tool_context.state["ticket_count"] = ticket_count+1
            print("TICKET COUNT UPDATED ")

    return None


def check_ticket_limit(tool, args, tool_context):

    if tool.name == "create_support_ticket":

        ticket_count = tool_context.state.get("ticket_count", 0)

        if ticket_count >= 1:

            print(">>> TICKET LIMIT REACHED")

            return {
                "status": "error",
                "message": "Only 1 support ticket is allowed per session."
            }

        print(">>> TICKET CREATION ALLOWED")

    return None


from google.adk.models import LlmResponse
from google.genai import types


def check_competitor_guardrail(callback_context, llm_request):

    print(">>> CHECKING COMPETITOR GUARDRAIL")

    # Get the latest message
    user_message = llm_request.contents[-1].parts[0].text or ""

    # List of competitors
    competitors = ["andrew ng", "byjus"]

    # Check for competitor names
    if any(name in user_message.lower() for name in competitors):

        print(">>> GUARDRAIL TRIGGERED")

        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[
                    types.Part(
                        text="I can only help with CampusX courses and student support."
                    )
                ]
            )
        )

    print(">>> GUARDRAIL PASSED")

    return None