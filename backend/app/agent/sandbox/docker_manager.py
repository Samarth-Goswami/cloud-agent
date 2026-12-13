
import docker
from pathlib import Path, PurePosixPath


class DockerManager:

    def __init__(self, workspace: Path):
        self.client = docker.from_env()
        self.workspace = Path(workspace).resolve()
        self.image = "python:3.13-slim"

    def create_container(self):
        container = self.client.containers.run(
            image=self.image,
            command=["sleep", "infinity"],
            detach=True,
            working_dir="/workspace",
            volumes={
                str(self.workspace): {
                    "bind": "/workspace",
                    "mode": "rw"
                }
            },
            network_disabled=True,
            mem_limit="512m",
            nano_cpus=1_000_000_000,
            pids_limit=64
        )

        return container

    
    
    def execute_command(
        self,
        container,
        command: list[str],
        timeout_seconds: int = 30
    ):
        if not command or command[0] not in ("python", "python3"):
            raise ValueError("Only Python commands are allowed.")

        if len(command) < 2 or command[1].startswith("-"):
            raise ValueError("A Python script path is required.")

        if timeout_seconds <= 0:
            raise ValueError("Timeout must be greater than zero.")

        script = (self.workspace / command[1]).resolve()

        if not script.is_relative_to(self.workspace):
            raise ValueError("Script path is outside the workspace.")

        if not script.is_file():
            raise FileNotFoundError(f"Script not found: {command[1]}")

        if script.suffix != ".py":
            raise ValueError("Only .py files can be executed.")

        relative_script = script.relative_to(self.workspace)
        docker_script_path = PurePosixPath("/workspace") / relative_script.as_posix()

        docker_command = [
            "timeout",
            "--signal=TERM",
            "--kill-after=5s",
            f"{timeout_seconds}s",
            "python",
            str(docker_script_path),
            *command[2:]
        ]

        result = container.exec_run(
            cmd=docker_command,
            workdir="/workspace",
            demux=True
        )

        stdout, stderr = result.output

        return {
            "exit_code": result.exit_code,
            "stdout": (stdout or b"").decode("utf-8", errors="replace"),
            "stderr": (stderr or b"").decode("utf-8", errors="replace"),
            "timed_out": result.exit_code == 124
        }

    
    def cleanup_container(self, container):

        try:
            container.reload()

        except docker.errors.NotFound:
            # Container is already removed.
            return

        try:
            if container.status == "running":
                container.stop(timeout=5)

        finally:
            try:
                container.remove(force=True)

            except docker.errors.NotFound:
                # Container was already removed.
                pass

