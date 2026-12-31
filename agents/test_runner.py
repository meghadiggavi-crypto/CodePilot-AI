
import ast
import os
import subprocess
import sys


def run_syntax_checks(project_path):
    """Check all Python files for syntax errors."""

    results = []

    for root, dirs, files in os.walk(project_path):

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


def run_functional_tests(project_path):
    """Run unittest test cases from the project's tests folder."""
    project_path = os.path.abspath(project_path)

    tests_folder = os.path.join(project_path, "tests")

    if not os.path.isdir(tests_folder):
        return {
            "status": "NOT_RUN",
            "message": "No tests folder found.",
            "results": []
        }

    try:
        process = subprocess.run(
            [
                sys.executable,
                "-m",
                "unittest",
                "discover",
                "-s",
                tests_folder,
                "-p",
                "test_*.py",
                "-v"
            ],
            cwd=project_path,
            capture_output=True,
            text=True,
            timeout=120
        )

        output = process.stdout + process.stderr

        return {
            "status": "PASS" if process.returncode == 0 else "FAIL",
            "message": output,
            "return_code": process.returncode,
            "results": []
        }

    except subprocess.TimeoutExpired:
        return {
            "status": "ERROR",
            "message": "Functional tests exceeded the 120-second limit.",
            "results": []
        }

    except Exception as e:
        return {
            "status": "ERROR",
            "message": str(e),
            "results": []
        }


def run_project_tests(project_path):

    if not os.path.isdir(project_path):
        return {
            "status": "ERROR",
            "message": f"Project folder not found: {project_path}",
            "total_files": 0,
            "failed_files": 0,
            "results": []
        }

    syntax_results = run_syntax_checks(project_path)

    syntax_failures = [
        item for item in syntax_results
        if item["status"] != "PASS"
    ]

    functional_result = run_functional_tests(project_path)

    overall_status = (
        "FAIL"
        if syntax_failures or functional_result["status"] in ["FAIL", "ERROR"]
        else "PASS"
    )

    return {
        "status": overall_status,
        "total_files": len(syntax_results),
        "failed_files": len(syntax_failures),
        "results": syntax_results,
        "functional_tests": functional_result
    }
