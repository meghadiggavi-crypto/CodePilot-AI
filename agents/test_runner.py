
import ast
import os
import sys
import traceback


def run_syntax_checks(project_path):
    """
    Check all Python files in a generated project
    for syntax errors.
    """

    results = []

    for root, dirs, files in os.walk(project_path):

        # Ignore virtual environments and cache folders
        dirs[:] = [
            d for d in dirs
            if d not in [".venv", "__pycache__", ".git"]
        ]

        for file in files:

            if file.endswith(".py"):

                file_path = os.path.join(root, file)

                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        source_code = f.read()

                    ast.parse(source_code)

                    results.append({
                        "file": file_path,
                        "status": "PASS",
                        "message": "No syntax errors found."
                    })

                except SyntaxError as e:

                    results.append({
                        "file": file_path,
                        "status": "FAIL",
                        "message": str(e)
                    })

                except Exception as e:

                    results.append({
                        "file": file_path,
                        "status": "ERROR",
                        "message": str(e)
                    })

    return results


def run_project_tests(project_path):

    if not os.path.isdir(project_path):
        return {
            "status": "ERROR",
            "message": f"Project folder not found: {project_path}",
            "results": []
        }

    results = run_syntax_checks(project_path)

    failed_tests = [
        result for result in results
        if result["status"] != "PASS"
    ]

    return {
        "status": "FAIL" if failed_tests else "PASS",
        "total_files": len(results),
        "failed_files": len(failed_tests),
        "results": results
    }
