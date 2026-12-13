
from app.agent.tools import read_file, search_code, write_file, run_command, list_files

# 1. Create a file
# print("\n--- WRITE FILE ---")
# print(write_file("hello.py", "print('Hello World')"))

# # 2. Read the file
# print("\n--- READ FILE ---")
# print(read_file("hello.py"))

# # 3. Search for code
# print("\n--- SEARCH CODE ---")
# print(search_code("Hello World"))

# # 4. Run Command 
# print("\n---RUN COMMAND---")
# print(run_command(["python", "hello.py"]))

print(list_files())

print(list_files(directory="app/agent"))