from google.adk.agents.llm_agent import Agent
from google.adk.models import LiteLlm
from google.adk.tools import ToolContext

from .callbacks import initialise_student, give_info, authorisation, check_cache, save_cache

COURSES = [
    {"name":"Machine learning", "price":"9999"},
    {"name":"Evaluation", "price":"799"},
    {"name":"Agentic AI", "price":"8999"},
]

STUDENTS = [
    {"name":"student1", "email":"student1@example.com", "courses_enrolled":["Machine Learning", "Agentic AI"]},
    {"name":"student2", "email":"student2@example.com", "courses_enrolled":["Machine Learning", "Evaluation"]},
    {"name":"student3", "email":"student3@example.com", "courses_enrolled":["Evaluation", "Agentic AI"]},
]
def get_courses()->dict:
    """returns a dictions of courses available at our platform"""
    return {"courses": COURSES}



def get_enrollement_stat(email:str)-> dict:
    """gets the enrollement status of a student given the email of student"""
    print("EXECUTING ENROLLEMENT TOOL")
    email = email.lower().strip()
    student = next((s for s in STUDENTS if s["email"] == email), None) ##next return first item from an iterator

    if not student:
        return {
            "status": "not_found",
            "message": "student not found"
        }
    return {
        "status": "success",
        "student" : student
    }

def create_support_ticket(issue: str,tool_context:ToolContext) -> dict:
    """Create a mock support ticket for an issue."""

    print(">>> CREATE TICKET TOOL EXECUTED")

    count = tool_context.state.get("ticket_count", 0)
    ticket_id = f"TKT-{count + 1:03d}"

    return {
        "status": "success",
        "ticket_id": ticket_id,
        "issue": issue
    }

root_agent = Agent(
    model= LiteLlm(model = "groq/openai/gpt-oss-120b"),
    name='root_agent',
    description="CampusX student support chatbot.",

    instruction="""
    You are a friendly CampusX Student Support Agent.

    Your responsibilities:

    1. Help students explore CampusX courses.
    2. Check student enrollment status.
    3. Create support tickets for student issues.

    Rules:
    - Always use tools for course and enrollment data.
    - Never invent courses, prices or enrollments.
    - Ask for an email if the student hasn't supplied one
      when requesting enrollment information.
    - Ask for the issue before creating a ticket.
    - Use tool results to answer accurately.
    - If a tool returns an error, explain it clearly.
    - Never invent ticket IDs.
    """,

    tools=[
        get_courses,
        get_enrollement_stat,
        create_support_ticket,
    ],
    before_agent_callback=initialise_student,
    before_model_callback= give_info,
    before_tool_callback=[authorisation,check_cache],
    after_tool_callback=save_cache

)
