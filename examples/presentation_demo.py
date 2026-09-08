import subprocess
for args in [["tasks", "grade", "ce-add", "--response", "def add(a, b): return a + b"], ["report", "examples/deepseek-v4-flash_results.json"]]:
    result = subprocess.run([".venv/bin/python", "-m", "cliffmap.cli", *args], text=True, capture_output=True, check=True)
    print(result.stdout.strip())
