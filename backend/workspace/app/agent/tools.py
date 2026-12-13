
from pathlib import Path
from google.genai import types
import subprocess
import sys
import os

# Dedicated workspace for the coding agent
WORKSPACE = Path(__file__).resolve().parents[2] / "workspace"

# Directories that should not be searched
EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "__pycache__"
}


def resolve_path(path: str) -> Path:
    """Resolve a path while preventing access outside workspace."""

    target = (WORKSPACE / path).resolve()

    if not target.is_relative_to(WORKSPACE.resolve()):
        raise ValueError("Access outside workspace is not allowed")

    return target


def read_file(path: str) -> str:
    """Read the contents of a file."""

    target = resolve_path(path)

    if not target.is_file():
        return f"Error: File not found: {path}"

    if target.stat().st_size > 1_000_000:
        return "Error: File is too large to read."

    return target.read_text(encoding="utf-8")


def search_code(query: str) -> str:
    """Search for a text pattern across workspace files."""

    results = []

    for file in WORKSPACE.rglob("*"):

        if not file.is_file():
            continue

        if any(part in EXCLUDED_DIRS for part in file.parts):
            continue

        try:
            if file.stat().st_size > 500_000:
                continue

            content = file.read_text(encoding="utf-8")

            for line_number, line in enumerate(
                content.splitlines(), start=1
            ):
                if query.lower() in line.lower():
                    relative_path = file.relative_to(WORKSPACE)

                    results.append(
                        f"{relative_path}:{line_number}: {line.strip()}"
                    )

                    if len(results) >= 50:
                        return "\n".join(results)

        except (UnicodeDecodeError, OSError):
            continue

    if not results:
        return "No matches found."

    return "\n".join(results)


def write_file(path: str, content: str) -> str:
    """Create a new file or overwrite an existing workspace file."""

    target = resolve_path(path)

    if len(content.encode("utf-8")) > 1_000_000:
        return "Error: Content is too large."

    target.parent.mkdir(parents=True, exist_ok=True)

    target.write_text(content, encoding="utf-8")

    return f"Successfully wrote file: {path}"


def run_command(command: list[str], timeout: int = 10):
    """
    Execute a Python script inside the workspace
    and return its output.
    
    This is a temporary local-development tool.
    It is not a security sandbox.
    """

    if not command:
        raise ValueError("Command cannot be empty.")

    # Only allow Python commands for now.
    if command[0] not in ["python", "python3"]:
        raise ValueError("Only Python commands are allowed.")

    if len(command) < 2:
        raise ValueError("Please provide a Python script.")

    # Prevent arbitrary Python command execution such as python -c.
    script_path = command[1]

    if script_path.startswith("-"):
        raise ValueError("Python command flags are not allowed.")

    # Resolve the script path inside the workspace.
    script = resolve_path(script_path)

    if not script.is_file():
        raise FileNotFoundError(f"File not found: {script_path}")

    if script.suffix != ".py":
        raise ValueError("Only Python files can be executed.")

    # Limit execution time.
    timeout = max(1, min(timeout, 30))

    try:
        result = subprocess.run(
            [sys.executable, str(script), *command[2:]],
            cwd=WORKSPACE,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False
        )

        return {
            "exit_code": result.returncode,
            "stdout": result.stdout[:5000],
            "stderr": result.stderr[:5000]
        }

    except subprocess.TimeoutExpired:
        return {
            "exit_code": None,
            "stdout": "",
            "stderr": f"Command timed out after {timeout} seconds."
        }        


def list_files(directory: str = ".", max_files: int = 200):
    """
    List files inside a workspace directory.
    Excludes unnecessary directories.
    """

    root = resolve_path(directory)

    if not root.exists():
        raise FileNotFoundError(f"Directory not found: {directory}")

    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {directory}")

    # Keep the listing within a reasonable limit.
    max_files = max(1, min(int(max_files), 500))

    excluded_dirs = {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__"
    }

    files = []

    for current_dir, directories, filenames in os.walk(
        root,
        followlinks=False
    ):
        # Prevent traversal into unnecessary or linked directories.
        directories[:] = [
            name for name in directories
            if name not in excluded_dirs
            and not (Path(current_dir) / name).is_symlink()
        ]

        for filename in sorted(filenames):
            file_path = Path(current_dir) / filename

            # Skip symbolic links.
            if file_path.is_symlink():
                continue

            relative_path = file_path.relative_to(WORKSPACE)

            files.append(str(relative_path).replace("\\", "/"))

            # Collect one extra item to detect truncation.
            if len(files) > max_files:
                break

        if len(files) > max_files:
            break

    return {
        "directory": str(root.relative_to(WORKSPACE)).replace("\\", "/")
            if root != WORKSPACE else ".",
        "files": files[:max_files],
        "total_returned": min(len(files), max_files),
        "truncated": len(files) > max_files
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


# Map function names to actual Python functions
TOOL_REGISTRY = {
    "read_file": read_file,
    "search_code": search_code,
    "write_file": write_file,
    "run_command": run_command,
    "list_files": list_files
}


# Package declarations into a Gemini tool
GEMINI_TOOLS = [
    types.Tool(function_declarations=TOOL_DECLARATIONS)
]
