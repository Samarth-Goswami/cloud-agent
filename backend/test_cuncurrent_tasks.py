
import threading
import time

from app.agent.sandbox.workspace_manager import WorkspaceManager
from app.agent.sandbox.docker_manager import DockerManager
from app.agent.tools import WORKSPACE, create_tool_registry


# Shared results and errors, written by separate threads.
results = {}
errors = {}

# Used to synchronize the two threads before execution.
execution_barrier = threading.Barrier(2)


def run_task(task_name, code, expected_output):

    workspace = None
    container = None
    docker_manager = None

    try:
        print(f"\n[{task_name}] Creating workspace...")

        workspace_manager = WorkspaceManager(WORKSPACE)
        task_id, workspace = workspace_manager.create_workspace()

        print(f"[{task_name}] Task ID: {task_id}")

        # Create task-specific tools.
        task_tools = create_tool_registry(workspace)

        # Write a different calculator.py for each task.
        task_tools["write_file"]("calculator.py", code)

        # Create an independent Docker manager and container.
        docker_manager = DockerManager(workspace)
        container = docker_manager.create_container()

        container.reload()
        assert container.status == "running"

        print(f"[{task_name}] Container running: {container.short_id}")

        # Wait until both tasks are ready.
        print(f"[{task_name}] Waiting for the other task...")

        execution_barrier.wait(timeout=60)

        # Execute both scripts concurrently.
        print(f"[{task_name}] Starting execution...")

        start_time = time.perf_counter()

        result = docker_manager.execute_command(
            container,
            ["python", "calculator.py"],
            timeout_seconds=30
        )

        end_time = time.perf_counter()

        assert result["exit_code"] == 0, result
        assert expected_output in result["stdout"], result

        results[task_name] = {
            "task_id": task_id,
            "container_id": container.short_id,
            "stdout": result["stdout"],
            "start_time": start_time,
            "end_time": end_time
        }

        print(f"[{task_name}] Execution successful.")

    except Exception as error:
        errors[task_name] = repr(error)

        # If one thread fails before reaching the barrier,
        # release the other thread instead of leaving it waiting.
        try:
            execution_barrier.abort()
        except Exception:
            pass

    finally:
        if container is not None and docker_manager is not None:
            try:
                docker_manager.cleanup_container(container)
                print(f"[{task_name}] Container cleaned up.")
            except Exception as error:
                errors[f"{task_name}_cleanup"] = repr(error)


def test_concurrent_tasks():

    code_a = """
import time

print("This is Task A")
print("Addition:", 10 + 20)

time.sleep(5)

print("Task A completed")
"""

    code_b = """
import time

print("This is Task B")
print("Addition:", 100 + 200)

time.sleep(5)

print("Task B completed")
"""

    print("\n================================")
    print("STARTING CONCURRENT TASK TEST")
    print("================================")

    # Create two independent threads.
    thread_a = threading.Thread(
        target=run_task,
        args=("Task A", code_a, "Addition: 30")
    )

    thread_b = threading.Thread(
        target=run_task,
        args=("Task B", code_b, "Addition: 300")
    )

    overall_start = time.perf_counter()

    # Start both threads.
    thread_a.start()
    thread_b.start()

    # Wait for both threads to finish.
    thread_a.join()
    thread_b.join()

    overall_end = time.perf_counter()

    # --------------------------------------
    # Verify results
    # --------------------------------------

    print("\n================================")
    print("VERIFYING RESULTS")
    print("================================")

    if errors:
        print("\nFAILURES:")
        for task, error in errors.items():
            print(f"{task}: {error}")

        raise AssertionError("One or more concurrent tasks failed.")

    assert len(results) == 2

    task_a = results["Task A"]
    task_b = results["Task B"]

    assert task_a["task_id"] != task_b["task_id"]
    assert task_a["container_id"] != task_b["container_id"]

    # Verify that execution intervals overlap.
    overlap = (
        task_a["start_time"] < task_b["end_time"]
        and task_b["start_time"] < task_a["end_time"]
    )

    assert overlap, "Task executions did not overlap."

    print("\nTask A output:")
    print(task_a["stdout"])

    print("Task B output:")
    print(task_b["stdout"])

    print("Total execution time:", round(overall_end - overall_start, 2), "seconds")

    print("\nPASS: Separate workspaces.")
    print("PASS: Separate Docker containers.")
    print("PASS: Both scripts executed successfully.")
    print("PASS: Execution intervals overlapped.")
    print("PASS: Both containers were cleaned up.")

    print("\n================================")
    print("ALL CONCURRENCY TESTS PASSED")
    print("================================")


if __name__ == "__main__":
    test_concurrent_tasks()
