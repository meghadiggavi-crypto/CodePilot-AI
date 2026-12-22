
import json

from agents.gemini_retry import generate_with_retry
from google.genai import types
from json_repair import repair_json


MODEL_NAME = "gemini-3.5-flash-lite"


DEBUGGING_INSTRUCTION = """
You are CodePilot AI's Debugging Agent.

Your responsibility is to analyse software test failures
and propose precise code corrections.

Rules:
1. Use only the supplied source code and error details.
2. Identify the root cause of each error.
3. Explain why the error occurred.
4. Propose corrected, complete code for affected files.
5. Preserve existing functionality.
6. Do not invent features.
7. Do not claim that proposed code has been executed or tested.
8. Do not modify files directly.
9. Return valid JSON only.

Return this JSON structure:

{
    "debugging_summary": "Summary of findings",
    "errors_identified": [],
    "root_causes": [],
    "proposed_fixes": [
        {
            "file_path": "path/to/file.py",
            "issue": "Description of issue",
            "explanation": "Why it occurred",
            "corrected_code": "Complete corrected file code"
        }
    ],
    "requires_human_approval": true
}
"""


def analyse_test_failures(
    client,
    project_path,
    test_results
):
    """Analyse failed tests and propose code corrections."""

    if not isinstance(test_results, dict):
        raise ValueError("Invalid test results.")

    if test_results.get("status") == "PASS":
        return {
            "debugging_summary": "No test failures found.",
            "errors_identified": [],
            "root_causes": [],
            "proposed_fixes": [],
            "requires_human_approval": False
        }

    failed_results = [
        item for item in test_results.get("results", [])
        if item.get("status") != "PASS"
    ]

    if not failed_results:
        raise ValueError("No failure details were provided.")

    source_files = []

    for item in failed_results:

        file_path = item.get("file")

        if not file_path:
            continue

        try:
            with open(file_path, "r", encoding="utf-8") as file:
                source_code = file.read()

            source_files.append({
                "file_path": file_path,
                "source_code": source_code
            })

        except OSError as error:
            source_files.append({
                "file_path": file_path,
                "read_error": str(error)
            })

    if not source_files:
        raise ValueError("Could not read any failed source files.")

    prompt = f"""
PROJECT PATH:
{project_path}

TEST RESULTS:
{json.dumps(failed_results, indent=2)}

SOURCE FILES:
{json.dumps(source_files, indent=2)}

Analyse the failures and propose precise corrections.
Return complete corrected code for every affected file.
Do not modify files.
"""

    response = generate_with_retry(
        client,
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=DEBUGGING_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.2
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty debugging response.")

    try:
        result = json.loads(response.text)

    except json.JSONDecodeError:
        result = repair_json(
            response.text,
            return_objects=True
        )

    if not isinstance(result, dict):
        raise ValueError("Invalid debugging response.")

    if not isinstance(result.get("proposed_fixes"), list):
        raise ValueError("Proposed fixes are missing.")

    result["requires_human_approval"] = True

    return result
