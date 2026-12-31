
import json
from agents.gemini_retry import generate_with_retry
from google.genai import types
from json_repair import repair_json


MODEL_NAME = "gemini-3.5-flash-lite"


INTEGRATION_INSTRUCTION = """
You are CodePilot AI's Software Integration Agent.

Your responsibility is to integrate independently generated
software modules into one coherent application.

Follow these rules:

1. Use only the supplied project requirements and source code.
2. Preserve the existing module functionality.
3. Identify missing imports, inconsistent function names,
   database interfaces and dependencies.
4. Identify duplicate or conflicting files.
5. Create a main application entry point.
6. Connect the modules using their actual functions and interfaces.
7. Do not invent features.
8. Do not claim that code has been executed or tested.
9. Return valid JSON only.

Return this JSON structure:

{
    "project_name": "Project name",
    "integration_summary": "Summary of integration",
    "integration_issues": [],
    "required_changes": [],
    "main_application": {
        "file_name": "app.py",
        "code": "Complete application entry-point code"
    },
    "dependencies": [],
    "integration_notes": []
}
"""


def integrate_project(
    client,
    project_name,
    approved_requirements,
    generated_files
):
    """
    Analyse generated source files and prepare
    an integrated application entry point.
    """

    if not generated_files:
        raise ValueError("No generated source files were provided.")

    project_code = []

    for file_path in generated_files:

        try:
            with open(file_path, "r", encoding="utf-8") as file:
                source_code = file.read()

            project_code.append({
                "file_path": file_path,
                "code": source_code
            })

        except OSError as error:
            raise ValueError(
                f"Could not read generated file {file_path}: {error}"
            )

    requirements_text = json.dumps(
        approved_requirements,
        indent=2,
        ensure_ascii=False
    )

    source_text = json.dumps(
        project_code,
        indent=2,
        ensure_ascii=False
    )

    prompt = f"""
Integrate the following software project.

PROJECT NAME:
{project_name}

APPROVED REQUIREMENTS:
{requirements_text}

GENERATED SOURCE FILES:
{source_text}

Analyse the modules and prepare the main application entry point.

Ensure that imports and function calls match the supplied source code.
Report unresolved integration issues instead of guessing.
"""

    response = generate_with_retry(
        client,
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=INTEGRATION_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.2
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty integration response.")

    try:
        result = json.loads(response.text)

    except json.JSONDecodeError:
        result = repair_json(
            response.text,
            return_objects=True
        )

    if not isinstance(result, dict):
        raise ValueError("Invalid integration response.")

    if not isinstance(result.get("main_application"), dict):
        raise ValueError("Main application code is missing.")

    if not result["main_application"].get("code"):
        raise ValueError("Main application source code is empty.")

    return result
