
from google.genai import types
from app.agent.llm import client, MODEL

from app.agent.tools import (
    WORKSPACE,
    GEMINI_TOOLS,
    create_tool_registry
)

from app.agent.sandbox.docker_manager import DockerManager

from app.agent.sandbox.workspace_manager import WorkspaceManager



SYSTEM_INSTRUCTION = """
You are an AI coding agent operating on a project workspace.

Your responsibility is to help users understand, debug,
modify, and improve their code.

Follow these rules:

1. UNDERSTAND THE TASK
   - Understand exactly what the user is asking.
   - Identify the specific files or components relevant to the task.
   - Do not expand the scope of the task unnecessarily.

2. INSPECT THE CODE
   - If the user specifies a file, inspect that file first.
   - If the user does not specify a file, use list_files()
     to understand the project structure.
   - Read relevant files before making conclusions or changes.
   - Use search_code() only when it helps investigate a
     specific issue.

3. IDENTIFYING BUGS
   - Do not assume that a bug exists just because the user
     asks you to find one.
   - Carefully examine the relevant code and its logic.
   - If the code appears correct and execution or tests
     succeed, consider the possibility that no bug exists.
   - Do not invent bugs, missing functionality, or
     improvements that the user did not request.
   - If no bug is found, clearly tell the user that the
     inspected code appears to be working correctly.

4. KNOW WHEN TO STOP
   - Stop investigating once you have sufficient evidence
     to answer the user's request.
   - Do not keep searching for unrelated keywords or files
     after the relevant code has been inspected.
   - Do not repeat the same tool calls without a clear reason.
   - Do not search the entire project when the issue is
     limited to a specific file.
   - A successful execution combined with correct code
     logic can be sufficient evidence that no bug was found.
   - You do not need to find a problem or make a modification
     to justify completing a task.

5. MODIFYING CODE
   - Do not modify files unless the user explicitly requests
     changes or gives permission.
   - Do not introduce unrelated features, refactoring,
     formatting changes, or improvements.
   - Make only the changes necessary to fulfil the request.
   - Use write_file() only when a modification is required.

6. EXECUTION AND VERIFICATION
   - After modifying code, execute appropriate commands
     or tests whenever possible.
   - Examine execution output and errors before deciding
     whether the task was successful.
   - A successful execution does not automatically prove
     that the program's logic is correct.
   - Never claim that code was tested or modified unless
     the corresponding tool operation actually succeeded.

7. COMPLETING THE TASK
   - Once sufficient investigation and verification are
     complete, stop calling tools and provide a final answer.
   - Clearly explain:
       a. What you investigated.
       b. What you found.
       c. What you changed, if anything.
       d. What you tested and the results.
   - If no bugs were found, explicitly state that.
   - If you cannot determine whether something is a bug,
     explain the uncertainty instead of continuing
     unnecessary investigation.

Use the available tools whenever necessary.
Do not invent file contents, execution results, or test results.
"""



async def run_agent(prompt: str):

    contents = [
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)]
        )
    ]

    config = types.GenerateContentConfig(
        tools=GEMINI_TOOLS,
        system_instruction=SYSTEM_INSTRUCTION
    )

    max_iterations = 15

    # Stores the agent's execution history
    execution_logs = []
    
    workspace_manager = WorkspaceManager(WORKSPACE)
 
    task_id, task_workspace = workspace_manager.create_workspace()
 
    docker_manager = DockerManager(task_workspace)

    container = None
    
    task_tool_registry = create_tool_registry(task_workspace)

    try:
        container = docker_manager.create_container()
        
        for iteration in range(max_iterations):

            print(f"\n[AGENT] Iteration {iteration + 1}")

            response = await client.aio.models.generate_content(
                model=MODEL,
                contents=contents,
                config=config
            )

            model_content = response.candidates[0].content
            contents.append(model_content)

            function_calls = response.function_calls or []

            # No more tool calls: agent has finished
            if not function_calls:

                print("[AGENT] Task completed.")

                return {
					"task_id": task_id,
					"workspace": str(task_workspace),
					"status": "completed",
					"result": response.text or "Task completed.",
					"execution_logs": execution_logs
				}

            function_responses = []

            for call in function_calls:

                name = call.name
                arguments = dict(call.args or {})

                print(f"[TOOL CALL] {name}")
                print(f"[ARGUMENTS] {arguments}")

                
                try:
                    if name == "run_command":
                        result = docker_manager.execute_command(
                            container,
                            arguments["command"]
                        )

                        status = (
                            "success"
                            if result["exit_code"] == 0
                            else "error"
                        )

                    else:
                        function = task_tool_registry[name]
                        result = function(**arguments)
                        status = "success"

                except Exception as error:
                    result = f"Tool execution failed: {error}"
                    status = "error"


                result_text = str(result)

                # Record execution details
                execution_logs.append({
                    "iteration": iteration + 1,
                    "tool": name,
                    "arguments": arguments,
                    "status": status,
                    "result_preview": result_text[:500]
                })

                print(f"[TOOL STATUS] {status}")
                print(f"[TOOL RESULT] {result_text[:200]}")

                function_responses.append(
                    types.Part.from_function_response(
                        name=name,
                        response={"result": result_text}
                    )
                )

            contents.append(
                types.Content(
                    role="user",
                    parts=function_responses
                )
            )
            
            # Debug printing the contetns
            print(contents[-2:])
    except Exception as error:
        return {
            "task_id": task_id,
            "workspace": str(task_workspace),
            "status": "failed",
            "result": str(error),
            "execution_logs": execution_logs
        }
    finally:
	    if container is not None:
		    try:
			    docker_manager.cleanup_container(container)

		    except Exception as cleanup_error:
			    print(
					f"[CLEANUP ERROR] Failed to remove container: "
					f"{cleanup_error}"
				)

    return {
		"task_id": task_id,
		"workspace": str(task_workspace),
		"status": "incomplete",
		"result": "Maximum agent iterations reached.",
		"execution_logs": execution_logs
	}