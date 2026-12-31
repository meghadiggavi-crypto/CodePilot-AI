
import os
import json
from pathlib import Path

from agents.gemini_retry import generate_with_retry
from google.genai import types
from json_repair import repair_json


MODEL_NAME = "gemini-3.5-flash-lite"


TEST_GENERATION_INSTRUCTION = """
You are an expert Python software test engineer.

Your task is to generate functional unit tests for a software project.

Rules:
1. Generate tests using Python unittest.
2. Analyse the supplied requirements and source code.
3. Cover important business logic and expected behaviour.
4. Include positive and negative test cases.
5. Do not modify the original source code.
6. Do not generate placeholder or empty tests.
7. Use imports that match the supplied project structure.
8. Return complete executable test code.
9. Return only valid JSON in this format:

{
    "test_files": [
        {
            "file_path": "test_example.py",
            "test_code": "complete Python test code"
        }
    ]
}
"""


def generate_project_tests(
    client,
    project_path,
    approved_requirements=None
):
    """Generate functional tests for a Python project."""

    project_path = Path(project_path).resolve()

    if not project_path.is_dir():
        raise ValueError("Project folder does not exist.")

    source_files = []

    excluded_dirs = {
        "__pycache__",
        ".venv",
        "venv",
        ".git",
        "tests",
        "generated_code"
    }

    for root, dirs, files in os.walk(project_path):

        dirs[:] = [
            directory for directory in dirs
            if directory not in excluded_dirs
        ]

        for filename in files:

            if not filename.endswith(".py"):
                continue

            file_path = Path(root) / filename

            try:
                source_code = file_path.read_text(
                    encoding="utf-8"
                )

                source_files.append({
                    "file_path": str(
                        file_path.relative_to(project_path)
                    ),
                    "source_code": source_code
                })

            except OSError:
                continue

    if not source_files:
        raise ValueError("No Python source files found.")

    prompt = f"""
PROJECT PATH:
{project_path}

APPROVED REQUIREMENTS:
{json.dumps(approved_requirements or {}, indent=2)}

SOURCE FILES:
{json.dumps(source_files, indent=2)}

Generate meaningful functional tests for this project.

Use unittest and return complete executable test files.
"""

    response = generate_with_retry(
        client,
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=TEST_GENERATION_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.2
        )
    )

    if not response.text:
        raise ValueError(
            "Gemini returned an empty test generation response."
        )

    try:
        result = json.loads(response.text)

    except json.JSONDecodeError:
        result = repair_json(
            response.text,
            return_objects=True
        )

    if not isinstance(result, dict):
        raise ValueError("Invalid test generation response.")

    test_files = result.get("test_files")

    if not isinstance(test_files, list) or not test_files:
        raise ValueError("No test files were generated.")

    tests_dir = project_path / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)

    generated_paths = []

    for item in test_files:

        if not isinstance(item, dict):
            continue

        filename = item.get("file_path", "")
        test_code = item.get("test_code", "")

        if not filename or not test_code:
            continue

        # Only allow test files inside the tests folder.
        safe_filename = Path(filename).name

        if not safe_filename.startswith("test_"):
            raise ValueError(
                f"Invalid test filename: {safe_filename}"
            )

        if not safe_filename.endswith(".py"):
            raise ValueError(
                f"Test file must be a Python file: {safe_filename}"
            )

        target_path = (tests_dir / safe_filename).resolve()

        if not target_path.is_relative_to(tests_dir.resolve()):
            raise ValueError("Invalid test file location.")

        target_path.write_text(
            test_code,
            encoding="utf-8"
        )

        generated_paths.append(str(target_path))

    if not generated_paths:
        raise ValueError("No valid test files were saved.")

    return {
        "status": "SUCCESS",
        "message": "Functional tests generated successfully.",
        "test_files": generated_paths,
        "total_test_files": len(generated_paths)
    }
