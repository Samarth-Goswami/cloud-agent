
from pathlib import Path
import os

from google.genai import types

WORKSPACE = Path(__file__).resolve().parents[2] / "workspace"

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache"
}

EXCLUDED_FILES = {
    "uv.lock",
    ".env",
}


class WorkspaceTools:

    def __init__(self, workspace: Path):
        self.workspace = Path(workspace).resolve()

    def resolve_path(self, path: str) -> Path:
        """Resolve a path while preventing access outside this workspace."""

        target = (self.workspace / path).resolve()

        if not target.is_relative_to(self.workspace):
            raise ValueError("Access outside workspace is not allowed")

        return target

    def read_file(self, path: str) -> str:
        """Read a file from this task's workspace."""

        target = self.resolve_path(path)

        if target.name in EXCLUDED_FILES:
            raise ValueError("Access to this file is not allowed.")

        if not target.is_file():
            return f"Error: File not found: {path}"

        if target.stat().st_size > 1_000_000:
            return "Error: File is too large to read."

        return target.read_text(encoding="utf-8")

    def search_code(self, query: str) -> str:
        """Search for text across this task's workspace."""

        results = []

        for current_dir, directories, filenames in os.walk(
            self.workspace,
            followlinks=False
        ):
            directories[:] = [
                name for name in directories
                if name not in EXCLUDED_DIRS
                and not (Path(current_dir) / name).is_symlink()
            ]

            for filename in filenames:
                file = Path(current_dir) / filename

                if file.is_symlink() or file.name in EXCLUDED_FILES:
                    continue

                try:
                    if file.stat().st_size > 500_000:
                        continue

                    content = file.read_text(encoding="utf-8")

                    for line_number, line in enumerate(
                        content.splitlines(), start=1
                    ):
                        if query.lower() in line.lower():
                            relative_path = file.relative_to(self.workspace)

                            results.append(
                                f"{relative_path}:{line_number}: {line.strip()}"
                            )

                            if len(results) >= 50:
                                return "\n".join(results)

                except (UnicodeDecodeError, OSError):
                    continue

        return "\n".join(results) if results else "No matches found."

    def write_file(self, path: str, content: str) -> str:
        """Create or overwrite a file in this task's workspace."""

        target = self.resolve_path(path)

        if target.name in EXCLUDED_FILES:
            raise ValueError("Writing to this file is not allowed.")

        if len(content.encode("utf-8")) > 1_000_000:
            return "Error: Content is too large."

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

        return f"Successfully wrote file: {path}"

    def list_files(self, directory: str = ".", max_files: int = 200):
        """List files inside this task's workspace."""

        root = self.resolve_path(directory)

        if not root.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")

        if not root.is_dir():
            raise NotADirectoryError(f"Not a directory: {directory}")

        max_files = max(1, min(int(max_files), 500))
        files = []

        for current_dir, directories, filenames in os.walk(
            root,
            followlinks=False
        ):
            directories[:] = [
                name for name in directories
                if name not in EXCLUDED_DIRS
                and not (Path(current_dir) / name).is_symlink()
            ]

            for filename in sorted(filenames):
                file_path = Path(current_dir) / filename

                if file_path.is_symlink():
                    continue

                relative_path = file_path.relative_to(self.workspace)
                files.append(relative_path.as_posix())

                if len(files) > max_files:
                    break

            if len(files) > max_files:
                break

        return {
            "directory": (
                root.relative_to(self.workspace).as_posix()
                if root != self.workspace else "."
            ),
            "files": files[:max_files],
            "total_returned": min(len(files), max_files),
            "truncated": len(files) > max_files
        }


def create_tool_registry(workspace: Path):
    """Create tools bound to one specific task workspace."""

    task_tools = WorkspaceTools(workspace)

    return {
        "read_file": task_tools.read_file,
        "search_code": task_tools.search_code,
        "write_file": task_tools.write_file,
        "list_files": task_tools.list_files
    }




# Tell Gemini what tools are available
TOOL_DECLARATIONS = [
    types.FunctionDeclaration(
        name="read_file",
        description="Read the contents of a file in the project workspace.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path of the file to read."
                }
            },
            "required": ["path"]
        }
    ),

    types.FunctionDeclaration(
        name="search_code",
        description="Search for a text pattern across project files.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Text to search for."
                }
            },
            "required": ["query"]
        }
    ),

    types.FunctionDeclaration(
        name="write_file",
        description="Create a file or overwrite an existing file in the workspace.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path of the file."
                },
                "content": {
                    "type": "string",
                    "description": "Complete content to write."
                }
            },
            "required": ["path", "content"]
        }
    ),

    types.FunctionDeclaration(
        name="run_command",
        description="Execute a Python script inside the project workspace and return its output and exit code.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "command": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Command arguments, for example ['python', 'app.py']."
                },
                "timeout": {
                    "type": "integer",
                    "description": "Maximum execution time in seconds."
                }
            },
            "required": ["command"]
        }
    ),
    
    
    types.FunctionDeclaration(
        name="list_files",
        description=(
            "List files in the project workspace or a specific "
            "directory. Use this to understand the project structure "
            "and discover filenames before reading files."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": (
                        "Workspace-relative directory to inspect. "
                        "Use '.' for the entire workspace."
                    )
                },
                "max_files": {
                    "type": "integer",
                    "description": "Maximum number of files to return."
                }
            },
            "required": []
        }
    )

]

# Package declarations into a Gemini tool
GEMINI_TOOLS = [
    types.Tool(function_declarations=TOOL_DECLARATIONS)
]
