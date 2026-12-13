
from pathlib import Path

print("Running inside Docker!")

# Display the current working directory
print("Working directory:", Path.cwd())

# Create a file inside the mounted workspace
test_file = Path("/workspace/docker_test.txt")

test_file.write_text(
    "Created inside Docker",
    encoding="utf-8"
)

print("File created successfully:", test_file)

# Read the file back
content = test_file.read_text(encoding="utf-8")

print("File content:", content)

print("Docker test completed successfully!")
