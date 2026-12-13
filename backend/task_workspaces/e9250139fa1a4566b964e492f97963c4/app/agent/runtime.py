
from google.genai import types

from app.agent.llm import client, MODEL
from app.agent.tools import GEMINI_TOOLS, TOOL_REGISTRY


async def run_agent(prompt: str):

    contents = [
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt)]
        )
    ]

    config = types.GenerateContentConfig(
        tools=GEMINI_TOOLS
    )

    max_iterations = 15

    # Stores the agent's execution history
    execution_logs = []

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
                function = TOOL_REGISTRY[name]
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
        if (contents[-1]):
            print(contents[-1])

    return {
        "result": "Maximum agent iterations reached.",
        "execution_logs": execution_logs
    }
