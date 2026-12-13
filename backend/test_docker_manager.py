
from pathlib import Path

from app.agent.sandbox.docker_manager import DockerManager


workspace = Path(__file__).parent / "workspace"

manager = DockerManager(workspace)

container = None

try:
    container = manager.create_container()

    result = manager.execute_command(
        container,
        ["python", "--version"]
    )

    print("Python version:")
    print(result)

    result = manager.execute_command(
        container,
        ["python", "-c", "print('Hello from Docker!')"]
    )

    print("Execution result:")
    print(result)

finally:
    if container:
        manager.cleanup_container(container)
