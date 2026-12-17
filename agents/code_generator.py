from agents.gemini_retry import generate_with_retry
import json
import re
from pathlib import Path
from json_repair import repair_json
from google.genai import types


MODEL_NAME = "gemini-3.5-flash-lite"


CODE_GENERATOR_INSTRUCTION = """
You are CodePilot AI's Code Generation Agent.

Your responsibility is to generate software code based on
approved software requirements and development plans.

Follow these rules:

1. Generate code only from the requirements provided.
2. Follow the proposed technology recommendations.
3. Generate clean, modular, maintainable code.
4. Use appropriate file and folder structures.
5. Include necessary comments and error handling.
6. Do not invent additional features.
7. If essential information is missing, ask for clarification.
8. Generate code one module at a time.
9. Do not execute code or modify existing project files.
10. For Streamlit applications, use current Streamlit APIs.
11. Use st.rerun() instead of the deprecated st.experimental_rerun().
12. Do not use deprecated APIs when a current replacement exists.
13. Return valid JSON only.

Your response must follow this JSON structure:

{
    "module_name": "Name of the module",
    "description": "Purpose of the module",
    "files": [
        {
            "file_name": "example.py",
            "file_path": "path/to/example.py",
            "code": "Generated source code"
        }
    ],
    "dependencies": [],
    "implementation_notes": [],
    "clarification_questions": []
}
"""


def create_development_plan(client, approved_requirements):
    """
    Create the development roadmap and module sequence
    from approved software requirements.
    """

    if isinstance(approved_requirements, dict):
        requirements_text = json.dumps(approved_requirements, indent=2)
    else:
        requirements_text = str(approved_requirements)

    planning_instruction = """
You are CodePilot AI's Software Development Planning Agent.

Your responsibility is to convert approved software requirements
into a practical development roadmap and an ordered module plan.

Do not generate application source code.

RULES:
1. Use only the approved requirements.
2. Follow the recommended technology stack.
3. Identify the necessary application modules.
4. Arrange modules in a logical implementation sequence.
5. Identify dependencies between modules.
6. Avoid unnecessary or duplicate modules.
7. Do not invent additional features.
8. Return valid JSON only.

OUTPUT STRUCTURE:

{
    "development_roadmap": [
        {
            "phase": "Phase name",
            "tasks": [],
            "dependencies": []
        }
    ],
    "proposed_modules": [
        {
            "name": "Module name",
            "purpose": "Module purpose",
            "features": []
        }
    ]
}

Return empty arrays if information is unavailable.
"""

    prompt = f"""
Create a development roadmap and module plan
for the following approved software requirements.

APPROVED REQUIREMENTS:
{requirements_text}

Return the roadmap and modules in the specified JSON structure.
"""

    response = generate_with_retry(
        client,
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=planning_instruction,
            response_mime_type="application/json",
            temperature=0.2
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty development plan.")

    try:
        plan = json.loads(response.text)
    except json.JSONDecodeError:
        plan = repair_json(response.text, return_objects=True)

    if not isinstance(plan, dict):
        raise ValueError("Gemini did not return a valid development plan.")

    if not isinstance(plan.get("development_roadmap"), list):
        raise ValueError("Development roadmap is missing or invalid.")

    if not isinstance(plan.get("proposed_modules"), list):
        raise ValueError("Proposed modules are missing or invalid.")

    return plan


def generate_module_code(
    client,
    approved_requirements,
    module_name,
    module_details=None
):
    if isinstance(approved_requirements, dict):
        requirements_text = json.dumps(approved_requirements, indent=2)
    else:
        requirements_text = str(approved_requirements)

    module_details_text = json.dumps(module_details or {}, indent=2)

    prompt = f"""
Generate code for the following software module.

MODULE TO GENERATE:
{module_name}

PLANNED MODULE DETAILS:
{module_details_text}

APPROVED SOFTWARE REQUIREMENTS:
{requirements_text}

Instructions:
- Generate only the requested module.
- Follow the module purpose and features in the development plan.
- Follow the software requirements and technology recommendations.
- Include all necessary files for this module.
- Provide complete, executable source code.
- Do not generate unrelated modules.
- Do not duplicate functionality already assigned to other modules.
- If essential information is missing, ask clarification questions.
"""

    response = generate_with_retry(
        client,
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=CODE_GENERATOR_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.2
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    try:
        generated_result = json.loads(response.text)
    except json.JSONDecodeError:
        try:
            generated_result = repair_json(
                response.text,
                return_objects=True
            )
        except Exception as error:
            raise ValueError(
                f"Unable to repair Gemini's JSON response: {error}"
            )

    if not isinstance(generated_result, dict):
        raise ValueError("Gemini did not return a valid JSON object.")

    return generated_result


def save_generated_files(generated_result, project_name, project_id=None):
    """
    Save generated source files inside the selected project's own folder.

    New call:
        save_generated_files(result, project_name, project_id="inventory_management")

    Backward-compatible call:
        save_generated_files(result, project_name)
    """

    folder_id = project_id or project_name
    safe_project_id = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        str(folder_id)
    ).strip("_")

    if not safe_project_id:
        raise ValueError("Invalid project identifier.")

    base_projects_dir = (
        Path(__file__).resolve().parent.parent / "generated_projects"
    ).resolve()

    project_directory = (
        base_projects_dir / safe_project_id / "generated_code"
    ).resolve()

    if not project_directory.is_relative_to(base_projects_dir):
        raise ValueError("Project directory is outside generated_projects.")

    project_directory.mkdir(parents=True, exist_ok=True)

    saved_files = []
    files = generated_result.get("files", [])

    if not isinstance(files, list):
        raise ValueError("Generated files must be a list.")

    module_name = generated_result.get("module_name", "module")
    safe_module_name = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        str(module_name)
    ).strip("_") or "module"

    # Each module gets its own folder to prevent files such as app.py
    # from different modules overwriting one another.
    module_directory = (project_directory / safe_module_name).resolve()
    if not module_directory.is_relative_to(project_directory):
        raise ValueError("Module directory is outside the project directory.")
    module_directory.mkdir(parents=True, exist_ok=True)

    for file_data in files:
        if not isinstance(file_data, dict):
            raise ValueError("Invalid generated file entry.")

        file_path = file_data.get("file_path") or file_data.get("file_name")
        source_code = file_data.get("code")

        if not file_path or not isinstance(source_code, str):
            raise ValueError("Generated file is missing file_path or code.")

        relative_path = Path(file_path)

        if relative_path.is_absolute() or ".." in relative_path.parts:
            raise ValueError(f"Unsafe file path rejected: {relative_path}")

        destination = (module_directory / relative_path).resolve()

        if not destination.is_relative_to(module_directory):
            raise ValueError(
                f"File path is outside the project directory: {relative_path}"
            )

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(source_code, encoding="utf-8")
        saved_files.append(str(destination))

    return saved_files
