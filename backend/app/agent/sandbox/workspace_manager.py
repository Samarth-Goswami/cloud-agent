
import shutil
import uuid

from pathlib import Path


class WorkspaceManager:

    def __init__(self, source_workspace: Path):
        self.source_workspace = Path(source_workspace).resolve()

        self.task_root = (
            self.source_workspace.parent / "task_workspaces"
        )

        self.task_root.mkdir(parents=True, exist_ok=True)

    def create_workspace(self) -> tuple[str, Path]:

        task_id = uuid.uuid4().hex

        task_workspace = self.task_root / task_id

        shutil.copytree(
            self.source_workspace,
            task_workspace,
            ignore=shutil.ignore_patterns(
                ".env",
                ".venv",
                "venv",
                ".git",
                "__pycache__",
                ".pytest_cache",
                "node_modules"
            )
        )

        return task_id, task_workspace
    
    
    def delete_workspace(self, task_id: str):

        # Prevent invalid task IDs or directory traversal.
        if not task_id or Path(task_id).name != task_id:
            raise ValueError("Invalid task ID.")

        task_workspace = (self.task_root / task_id).resolve()

        if not task_workspace.is_relative_to(self.task_root):
            raise ValueError("Workspace path is outside task root.")

        if not task_workspace.exists():
            raise FileNotFoundError(
                f"Task workspace not found: {task_id}"
            )

        shutil.rmtree(task_workspace)

