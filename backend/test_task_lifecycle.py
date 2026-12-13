
from app.agent.sandbox.workspace_manager import WorkspaceManager
from app.agent.sandbox.docker_manager import DockerManager
from app.agent.tools import WORKSPACE, create_tool_registry

import docker


def test_task_lifecycle():

    task_workspace = None
    container = None
    docker_manager = None

    try:
        # --------------------------------------
        # 1. Create task-specific workspace
        # --------------------------------------

        print("\n1. Creating task workspace...")

        workspace_manager = WorkspaceManager(WORKSPACE)
        task_id, task_workspace = workspace_manager.create_workspace()

        print("Task ID:", task_id)
        print("Workspace:", task_workspace)

        assert task_workspace.exists()

        print("PASS: Task workspace created.")

        # --------------------------------------
        # 2. Create task-specific tool registry
        # --------------------------------------

        print("\n2. Creating task tool registry...")

        task_tools = create_tool_registry(task_workspace)

        print("PASS: Task tool registry created.")

        # --------------------------------------
        # 3. Create docker_test.py dynamically
        # --------------------------------------

        print("\n3. Creating docker_test.py...")

        docker_test_code = """
from pathlib import Path

print("Running inside Docker!")
print("Working directory:", Path.cwd())

test_file = Path("/workspace/docker_test.txt")

test_file.write_text(
    "Created inside Docker",
    encoding="utf-8"
)

print("File created successfully:", test_file)

content = test_file.read_text(encoding="utf-8")

print("File content:", content)
print("Docker test completed successfully!")
"""

        write_result = task_tools["write_file"](
            "docker_test.py",
            docker_test_code
        )

        print(write_result)

        assert (task_workspace / "docker_test.py").exists()

        print("PASS: docker_test.py created.")

        # --------------------------------------
        # 4. Create Docker container
        # --------------------------------------

        print("\n4. Creating Docker container...")

        docker_manager = DockerManager(task_workspace)

        container = docker_manager.create_container()
        container_id = container.id

        container.reload()

        assert container.status == "running"

        print("Container ID:", container.short_id)
        print("PASS: Container created and running.")

        # --------------------------------------
        # 5. Execute calculator.py
        # --------------------------------------

        print("\n5. Executing calculator.py...")

        result = docker_manager.execute_command(
            container,
            ["python", "calculator.py"]
        )

        print("Execution result:", result)

        assert result["exit_code"] == 0
        assert "Addition: 30" in result["stdout"]
        assert "Multiplication: 200" in result["stdout"]

        print("PASS: calculator.py executed successfully.")

        # --------------------------------------
        # 6. Execute docker_test.py
        # --------------------------------------

        print("\n6. Executing docker_test.py...")

        result = docker_manager.execute_command(
            container,
            ["python", "docker_test.py"]
        )

        print("Execution result:", result)

        assert result["exit_code"] == 0
        assert "Running inside Docker!" in result["stdout"]
        assert "Docker test completed successfully!" in result["stdout"]

        print("PASS: docker_test.py executed successfully.")

        # --------------------------------------
        # 7. Verify host-side file
        # --------------------------------------

        print("\n7. Verifying host-side file...")

        test_file = task_workspace / "docker_test.txt"

        assert test_file.exists()

        content = test_file.read_text(encoding="utf-8")

        assert content == "Created inside Docker"

        print("File content:", content)
        print("PASS: Docker changes reflected on host.")

        # --------------------------------------
        # 8. Remove Docker container
        # --------------------------------------

        print("\n8. Removing Docker container...")

        docker_manager.cleanup_container(container)
        container = None

        try:
            docker_manager.client.containers.get(container_id)
            raise AssertionError("Container still exists.")

        except docker.errors.NotFound:
            print("PASS: Container removed.")

        # --------------------------------------
        # 9. Verify workspace persistence
        # --------------------------------------

        print("\n9. Verifying workspace persistence...")

        assert task_workspace.exists()
        assert test_file.exists()

        content = test_file.read_text(encoding="utf-8")

        assert content == "Created inside Docker"

        print("File still exists:", test_file)
        print("File content:", content)

        print("PASS: Workspace survived container removal.")

        print("\n================================")
        print("ALL LIFECYCLE TESTS PASSED")
        print("================================")

    finally:

        # Clean up the container if an earlier test fails.
        if container is not None and docker_manager is not None:

            try:
                docker_manager.cleanup_container(container)
                print("\nContainer cleaned up after test failure.")

            except Exception as error:
                print("\nCleanup warning:", error)


if __name__ == "__main__":
    test_task_lifecycle()
