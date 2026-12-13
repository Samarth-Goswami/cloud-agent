
from pathlib import Path

from app.agent.sandbox.workspace_manager import WorkspaceManager
from app.agent.tools import create_tool_registry


source = Path(__file__).parent / "workspace"

manager = WorkspaceManager(source)

task_id, task_workspace = manager.create_workspace()

print("Task ID:", task_id)
print("Task workspace:", task_workspace)
print("Files:", [p.name for p in task_workspace.iterdir()])

tool_reg_a = create_tool_registry(task_id)