def initialise_student(callback_context):
    print("BEFORE AGENT CALLBACK")
    state = callback_context.state

    if not state.get("initialized"):
        state["student_name"] = "Rahul"
        state["student_email"] = "rahul@example.com"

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