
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


    import os

    failed_results = [
        item for item in test_results.get("results", [])
        if item.get("status") != "PASS"
    ]

    functional_result = test_results.get("functional_tests", {})

    functional_failed = functional_result.get("status") in ["FAIL", "ERROR"]

    if not failed_results and not functional_failed:
        raise ValueError("No failure details were provided.")

    failure_details = {
        "syntax_failures": failed_results,
        "functional_test_failure": functional_result if functional_failed else {}
    }

    source_files = []
    files_to_read = set()

    # Include files that failed syntax checks.
    for item in failed_results:
        file_path = item.get("file")

        if file_path:
            if os.path.isfile(file_path):
                files_to_read.add(os.path.abspath(file_path))
            else:
                candidate = os.path.join(project_path, file_path)
                if os.path.isfile(candidate):
                    files_to_read.add(os.path.abspath(candidate))

    # For functional test failures, inspect project source files.
    if functional_failed:
        for root, dirs, files in os.walk(project_path):
            dirs[:] = [
                d for d in dirs
                if d not in [
                    "__pycache__", ".venv", "venv", ".git", "tests"
                ]
            ]

            for filename in files:
                if filename.endswith(".py"):
                    files_to_read.add(
                        os.path.abspath(os.path.join(root, filename))
                    )

    for file_path in sorted(files_to_read):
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
        raise ValueError("Could not read any project source files.")

    prompt = f"""
PROJECT PATH:
{project_path}

TEST FAILURE DETAILS:
{json.dumps(failure_details, indent=2)}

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
