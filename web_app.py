
from pathlib import Path
import json
import os
import re
import streamlit as st
from dotenv import load_dotenv
from google import genai
from pathlib import Path
import shutil

from agents.requirement_analyst import (
    analyze_requirements,
    refine_requirements
)

from agents.code_generator import (
    create_development_plan,
    generate_module_code,
    save_generated_files
)

from agents.code_reviewer import review_generated_code
from agents.integration_agent import integrate_project
from agents.test_runner import run_project_tests
from agents.test_generator import generate_project_tests
from agents.debugging_agent import analyse_test_failures
approved = False

# ============================================
# PAGE CONFIGURATION
# ============================================

st.set_page_config(
    page_title="CodePilot AI",
    page_icon="🤖",
    layout="wide"
)

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    st.error("Gemini API key not found. Check your .env file.")
    st.stop()

client = genai.Client(api_key=api_key)


# ============================================
# MULTI-PROJECT PERSISTENT STORAGE
# ============================================

BASE_DIR = Path(__file__).resolve().parent
PROJECTS_DIR = BASE_DIR / "generated_projects"
PROJECTS_REGISTRY = PROJECTS_DIR / "projects.json"

# The dashboard is the opening page.
if "page" not in st.session_state:
    st.session_state.page = "dashboard"

if "active_project_id" not in st.session_state:
    st.session_state.active_project_id = "expense_management_system"


def read_project_registry():
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

    if PROJECTS_REGISTRY.exists():
        try:
            return json.loads(PROJECTS_REGISTRY.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            st.error("The project registry is damaged. Please restore projects.json.")
            st.stop()

    # Register the existing Expense Management System without changing its files.
    registry = {
        "expense_management_system": {
            "name": "Expense Management System",
            "created_at": "Existing project",
            "status": "Existing"
        }
    }
    PROJECTS_REGISTRY.write_text(
        json.dumps(registry, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )
    return registry


def write_project_registry(registry):
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_REGISTRY.write_text(
        json.dumps(registry, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )


def get_project_dir(project_id=None):
    if project_id is None:
        project_id = st.session_state.active_project_id

    return PROJECTS_DIR / project_id


def get_modules_file(project_id=None):
    return get_project_dir(project_id) / "generated_modules.json"


def save_modules_to_storage(modules, project_id=None):
    project_dir = get_project_dir(project_id)
    project_dir.mkdir(parents=True, exist_ok=True)

    modules_file = get_modules_file(project_id)
    temporary_file = modules_file.with_suffix(".tmp")

    temporary_file.write_text(
        json.dumps(modules, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    temporary_file.replace(modules_file)


def load_modules_from_storage(project_id=None):
    modules_file = get_modules_file(project_id)

    if modules_file.exists():
        return json.loads(
            modules_file.read_text(encoding="utf-8")
        )

    # Recover the original Expense Management System backup.
    if (
        project_id == "expense_management_system"
        or (
            project_id is None
            and st.session_state.active_project_id
            == "expense_management_system"
        )
    ):
        backup_file = (
            BASE_DIR
            / "backups"
            / "generated_modules_backup.json"
        )

        if backup_file.exists():
            modules = json.loads(
                backup_file.read_text(encoding="utf-8")
            )

            save_modules_to_storage(
                modules,
                "expense_management_system"
            )

            return modules

    return {}


def save_project_json(filename, data, project_id=None):
    project_dir = get_project_dir(project_id)
    project_dir.mkdir(parents=True, exist_ok=True)
    target = project_dir / filename
    temporary = target.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(data, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )
    temporary.replace(target)


def load_project_json(filename, project_id=None, default=None):
    target = get_project_dir(project_id) / filename
    if target.exists():
        return json.loads(target.read_text(encoding="utf-8"))
    return default


def clear_project_session():
    keys = (
        "analysis", "original_requirements", "clarification_answers",
        "development_plan", "generated_modules", "current_module_index",
        "generated_result", "review_result", "saved_files",
        "generated_files", "approve_requirements"
    )
    for key in keys:
        st.session_state.pop(key, None)

    # Clear dynamically keyed form values so one project's answers
    # never appear in another project's workspace.
    for key in list(st.session_state.keys()):
        if (
            key.startswith("clarification_answer_")
            or key == "additional_requirement_input"
        ):
            st.session_state.pop(key, None)



def open_project(project_id):
    clear_project_session()
    st.session_state.active_project_id = project_id

    try:
        st.session_state.generated_modules = load_modules_from_storage(project_id)

        st.session_state.analysis = load_project_json(
            "requirements.json", project_id
        )

        st.session_state.original_requirements = load_project_json(
            "original_requirements.json", project_id
        )

        st.session_state.clarification_answers = load_project_json(
            "clarification_answers.json", project_id, {}
        )

        saved_plan = load_project_json(
            "development_plan.json", project_id
        )

        if saved_plan is not None:
            st.session_state.development_plan = saved_plan

        st.session_state.approve_requirements = load_project_json(
            "requirements_approved.json", project_id, False
        )

        st.session_state.generated_files = load_project_json(
            "generated_files.json", project_id, []
        )

        # Restore saved module position
        saved_index = load_project_json(
            "current_module_index.json", project_id, None
        )

        if saved_index is not None:
            st.session_state.current_module_index = saved_index
        else:
            planned_modules = (
                saved_plan.get("proposed_modules", [])
                if saved_plan else []
            )

            generated_modules = st.session_state.generated_modules

            generated_indexes = [
                i for i, module in enumerate(planned_modules)
                if (
                    module.get("name")
                    if isinstance(module, dict)
                    else str(module)
                ) in generated_modules
            ]

            st.session_state.current_module_index = (
                max(generated_indexes) if generated_indexes else 0
            )

        # Open the project workspace
        st.session_state.page = "workspace"

    except (json.JSONDecodeError, OSError, TypeError, ValueError) as error:
        st.error(f"Could not open this project: {error}")
        st.stop()


# Restore the selected project's saved information on app startup.
if "project_data_loaded" not in st.session_state:
    try:
        project_id = st.session_state.active_project_id
        st.session_state.generated_modules = load_modules_from_storage(project_id)
        st.session_state.analysis = load_project_json("requirements.json", project_id)
        st.session_state.original_requirements = load_project_json(
            "original_requirements.json", project_id
        )
        st.session_state.clarification_answers = load_project_json(
            "clarification_answers.json", project_id, {}
        )
        saved_plan = load_project_json("development_plan.json", project_id)
        if saved_plan is not None:
            st.session_state.development_plan = saved_plan

        st.session_state.approve_requirements = load_project_json(
            "requirements_approved.json", project_id, False
        )
        st.session_state.generated_files = load_project_json(
            "generated_files.json", project_id, []
        )
        st.session_state.project_data_loaded = True
    except (json.JSONDecodeError, OSError) as error:
        st.session_state.generated_modules = {}
        st.warning(f"Could not restore project data: {error}")


# ============================================
# PROJECT DASHBOARD
# ============================================

registry = read_project_registry()

if st.session_state.page == "dashboard":
    st.title("🤖 CodePilot AI")
    st.subheader("Your Software Development Workspace")
    st.caption(
        "Create a new software project or continue working "
        "on an existing one."
    )

    st.divider()

    # Create New Project appears first and spans the page width.
    st.header("Create New Project")

    with st.container(border=True):
        st.write("Start a separate workspace for a new software idea.")

        with st.form("create_project_form", clear_on_submit=True):
            new_project_name = st.text_input(
                "Project name",
                placeholder="e.g. Inventory Management System"
            )
            create_submitted = st.form_submit_button(
                "＋ Create Project",
                type="primary"
            )

        if create_submitted:
            if not new_project_name.strip():
                st.warning("Please enter a project name.")
            else:
                base_id = re.sub(
                    r"[^a-z0-9]+",
                    "_",
                    new_project_name.strip().lower()
                ).strip("_")

                if not base_id:
                    st.warning("Please enter a valid project name.")
                else:
                    project_id = base_id
                    suffix = 2

                    while project_id in registry:
                        project_id = f"{base_id}_{suffix}"
                        suffix += 1

                    registry[project_id] = {
                        "name": new_project_name.strip(),
                        "created_at": "Created in CodePilot AI",
                        "status": "New"
                    }

                    write_project_registry(registry)
                    get_project_dir(project_id).mkdir(
                        parents=True,
                        exist_ok=True
                    )
                    open_project(project_id)
                    st.rerun()

    st.divider()

    # Existing projects appear below the creation area.
    st.header("My Projects")

    if registry:
        for project_id, details in registry.items():
            project_name = details.get("name", project_id)
            modules = load_modules_from_storage(project_id)

            with st.container(border=True):
                project_col, action_col = st.columns(
                    [5, 1],
                    vertical_alignment="center"
                )

                with project_col:
                    st.subheader(project_name)
                    st.caption(
                        f"{len(modules)} saved generated modules"
                        f" · Project ID: {project_id}"
                    )

                with action_col:
                    if st.button(
                        "Open Project →",
                        key=f"open_{project_id}",
                        type="primary",
                        use_container_width=True
                    ):
                        open_project(project_id)
                        st.rerun()
    else:
        st.info("No projects yet. Create your first project above.")

    st.stop()


# ============================================
# ACTIVE PROJECT WORKSPACE
# ============================================

registry = read_project_registry()
active_project_name = registry.get(
    st.session_state.active_project_id, {}
).get("name", st.session_state.active_project_id)

header_left, header_right = st.columns([5, 1], vertical_alignment="center")

with header_left:
    st.title(active_project_name)
    st.caption("CodePilot AI · Project Workspace")

with header_right:
    if st.button("← My Projects", use_container_width=True):
        st.session_state.page = "dashboard"
        st.rerun()

st.divider()


# ============================================
# STEP 1: REQUIREMENT ANALYSIS
# ============================================

st.header("1. Requirement Analyst")

user_requirements = st.text_area(
    "Describe your software requirements:",
    height=180,
    value=st.session_state.get("original_requirements") or "",
    placeholder=(

        "Example: Build an expense management application "
        "that allows users to record expenses, categorize "
        "transactions and generate monthly reports."
    )
)

if (
    st.session_state.get("analysis") is not None
    and not st.session_state.get("original_requirements")
):
    st.info(
        "The original requirement prompt was not found in this project's "
        "saved files. Your saved requirement analysis and generated modules "
        "are still available. Enter the original prompt here once if you "
        "want it saved for future sessions."
    )

if st.button("Analyse Requirements", type="primary"):

    if not user_requirements.strip():
        st.warning("Please enter your software requirements.")

    else:
        with st.spinner("Analysing software requirements..."):

            try:
                analysis = analyze_requirements(
                    client,
                    user_requirements
                )

                st.session_state.analysis = analysis
                st.session_state.original_requirements = user_requirements
                save_project_json("requirements.json", analysis)
                save_project_json("original_requirements.json", user_requirements)

                # Clear results from any previous project
                for key in (
                    "generated_result",
                    "review_result",
                    "saved_files",
                    "development_plan"
                ):
                    st.session_state.pop(key, None)

                st.success("Requirement analysis completed!")

            except Exception as error:
                st.error(f"Requirement analysis failed: {error}")


# ============================================
# DISPLAY REQUIREMENT ANALYSIS
# ============================================

analysis = st.session_state.get("analysis")

if analysis is not None:

    st.divider()
    st.header("2. Software Requirement Analysis")

    st.subheader("Project Summary")
    st.write(analysis.get("project_summary", "Not available"))

    st.subheader("Problem Statement")
    st.write(analysis.get("problem_statement", "Not available"))

    st.subheader("Project Objectives")
    st.write(analysis.get("objectives", []))

    st.subheader("Functional Requirements")

    for item in analysis.get("functional_requirements", []):

        if isinstance(item, dict):
            with st.expander(
                f"{item.get('id', 'Requirement')} - "
                f"{item.get('requirement', 'Untitled')}"
            ):
                st.write(item.get("description", ""))
                st.write(
                    f"Priority: {item.get('priority', 'Not specified')}"
                )
        else:
            st.write(item)

    st.subheader("Non-Functional Requirements")
    st.write(analysis.get("non_functional_requirements", []))

    

    st.subheader("Assumptions")
    st.write(analysis.get("assumptions", []))

    st.subheader("Constraints")
    st.write(analysis.get("constraints", []))

    st.subheader("Technology Recommendations")
    st.write(analysis.get("technology_recommendations", []))

    st.subheader("Dependencies")
    st.write(analysis.get("dependencies", []))


    # ========================================
    # STEP 2: REQUIREMENT CLARIFICATION
    # ========================================

    st.divider()
    st.header("3. Requirement Clarification")

    clarification_questions = analysis.get(
        "clarification_questions", []
    )

    if clarification_questions:

        st.write(
            "Please answer these questions to improve "
            "the accuracy of your project requirements."
        )

        with st.form("requirement_clarification_form"):

            clarification_answers = {}

            for index, question in enumerate(clarification_questions):

                if isinstance(question, dict):
                    question_text = question.get(
                        "question", str(question)
                    )
                else:
                    question_text = str(question)

                answer = st.text_area(
                    question_text,
                    value=st.session_state.get(
                        "clarification_answers", {}
                    ).get(question_text, ""),
                    key=f"clarification_answer_{index}"
                )

                if answer.strip():
                    clarification_answers[question_text] = answer.strip()

            submit_clarifications = st.form_submit_button(
                "Submit Answers & Refine Requirements",
                type="primary"
            )

        if submit_clarifications:

            if not clarification_answers:
                st.warning("Please answer at least one question.")

            else:
                st.session_state.clarification_answers = clarification_answers
                save_project_json(
                    "clarification_answers.json", clarification_answers
                )
                with st.spinner("Refining requirements..."):

                    try:
                        refined_analysis = refine_requirements(
                            client=client,
                            original_requirements=(
                                st.session_state.original_requirements
                            ),
                            previous_analysis=analysis,
                            clarification_answers=clarification_answers
                        )
                        st.session_state.clarification_answers = clarification_answers
                        st.session_state.analysis = refined_analysis
                        save_project_json("requirements.json", refined_analysis)
                        save_project_json(
                            "clarification_answers.json", clarification_answers
                        )

                        for key in (
                                "generated_result",
                                "review_result",
                                "saved_files",
                                "development_plan"
                        ):
                                st.session_state.pop(key, None)

                        st.success("Requirements successfully refined!")
                        st.rerun()

                    except Exception as error:
                        st.error(
                            f"Requirement refinement failed: {error}"
                        )

    else:
        st.success(
            "No additional clarification questions at this stage."
        )

    # ========================================
    # SHOW CONFIRMED CLARIFICATIONS
    # ========================================

    clarification_answers = st.session_state.get(
        "clarification_answers", {}
    )

    if clarification_answers:
        st.divider()
        st.subheader("Confirmed Clarifications")

        for question, answer in clarification_answers.items():
            st.markdown(f"**{question}**")
            st.write(answer)

    # ========================================
    # SHOW ROADMAP AND CODE GENERATION
    # ONLY AFTER CLARIFICATIONS ARE COMPLETE
    # ========================================

    clarification_completed = (
        not clarification_questions or bool(clarification_answers)
    )
    approved = False
    if clarification_completed:

        with st.expander("View Complete Structured Requirements"):
            st.json(analysis)

        
        # ADD ADDITIONAL FUNCTIONAL REQUIREMENTS

        st.divider()
        st.subheader("Add Additional Requirements")

        additional_requirement = st.text_area(
            "Enter an additional functional requirement:",
            placeholder="Enter a requirement here...",
            key="additional_requirement_input"
        )

        
        if st.button("Add Requirement"):

            if additional_requirement.strip():

                requirement_text = additional_requirement.strip()

                if "functional_requirements" not in analysis:
                    analysis["functional_requirements"] = []

                # Remove duplicate functional requirements
                unique_requirements = []
                seen_requirements = set()

                for item in analysis["functional_requirements"]:
                    if isinstance(item, dict):
                        existing_text = item.get("requirement", "").strip()
                    else:
                        existing_text = str(item).strip()

                    normalized_text = existing_text.casefold()

                    if normalized_text not in seen_requirements:
                        seen_requirements.add(normalized_text)
                        unique_requirements.append(item)

                analysis["functional_requirements"] = unique_requirements

                # Add only if the requirement does not already exist
                if requirement_text.casefold() not in seen_requirements:

                    analysis["functional_requirements"].append({
                        "id": f"FR-{len(unique_requirements) + 1}",
                        "requirement": requirement_text,
                        "description": requirement_text,
                        "priority": "High"
                    })

                st.session_state.analysis = analysis
                save_project_json("requirements.json", analysis)

                st.success("Requirements updated successfully!")

            else:
                st.warning("Please enter a requirement.")


        # ========================================
        # STEP 3: REQUIREMENT APPROVAL
        # ========================================

        st.divider()
        st.subheader("Approve Requirements")

        approved = st.checkbox(
            "I approve the analysed requirements for code generation.",
            key="approve_requirements"
        )
        save_project_json("requirements_approved.json", approved)

        # ========================================
        # STEP 4: MODULE-BY-MODULE CODE GENERATION
        # ========================================

        
        
if approved:

    st.success(
        "Requirements approved. Creating the development plan..."
    )

    st.header("5. Code Generation")

    # Create the development plan only once
    if "development_plan" not in st.session_state:

        with st.spinner("Creating development roadmap and module plan..."):

            try:
                development_plan = create_development_plan(
                    client=client,
                    approved_requirements=analysis
                )

                st.session_state.development_plan = development_plan
                save_project_json("development_plan.json", development_plan)

            except Exception as error:
                st.error(f"Development planning failed: {error}")
                st.stop()

    development_plan = st.session_state.development_plan

    # Display development roadmap
    st.subheader("Development Roadmap")

    for phase in development_plan.get("development_roadmap", []):

        with st.expander(phase.get("phase", "Development Phase")):
            st.write("Tasks:")
            st.write(phase.get("tasks", []))
            st.write("Dependencies:")
            st.write(phase.get("dependencies", []))

    # Display planned modules
    st.subheader("Planned Application Modules")

    modules = development_plan.get("proposed_modules", [])

    for module in modules:
        with st.expander(module.get("name", "Application Module")):
            st.write(module.get("purpose", ""))
            st.write("Features:")
            st.write(module.get("features", []))

    module_names = [
module.get("name", "Unnamed Module")
if isinstance(module, dict)
else str(module)
for module in modules
]


    if "current_module_index" not in st.session_state:
        st.session_state.current_module_index = 0

    if "generated_modules" not in st.session_state:
        st.session_state.generated_modules = {}

    current_index = st.session_state.current_module_index

    if current_index < len(module_names):

        current_module = module_names[current_index]

        st.subheader(
            f"Module {current_index + 1} of "
            f"{len(module_names)}: {current_module}"
        )

        if current_module not in st.session_state.generated_modules:

            if st.button(
                "Generate This Module",
                type="primary"
            ):

                with st.spinner(
                    f"Generating {current_module}..."
                ):

                    try:
                        current_module_details = next(
                                (item for item in modules
                                if isinstance(item, dict)
                                and item.get("name") == current_module),
                                {}
                            )

                        result = generate_module_code(
                                client=client,
                                approved_requirements=analysis,
                                module_name=current_module,
                                module_details=current_module_details
                            ) 

                         
                        st.session_state.generated_modules[current_module] = result

                        # Save generated module data
                        save_modules_to_storage(
                            st.session_state.generated_modules
                        )
                        newly_saved_files = save_generated_files(
                            result,
                            active_project_name,
                            project_id=st.session_state.active_project_id
                        )

                        st.session_state.generated_files = (
                            st.session_state.get("generated_files", [])
                            + newly_saved_files
                        )

                        save_project_json(
                            "generated_files.json",
                            st.session_state.generated_files
                        )

                        # Save the actual source code files
                        newly_saved_files = save_generated_files(
                            result,
                            active_project_name,
                            project_id=st.session_state.active_project_id
                        )

                        # Update the saved source-file list
                        existing_files = st.session_state.get("generated_files", [])
                        st.session_state.generated_files = existing_files + newly_saved_files

                        save_project_json(
                            "generated_files.json",
                            st.session_state.generated_files
                        )

                        st.success(f"{current_module} saved successfully!")

                        st.rerun()


                    except Exception as error:
                        st.error(
                            f"Code generation failed: {error}"
                        )

        
        else:
            st.success(
                f"{current_module} has already been generated."
            )

            if st.button(
                "Generate Next Module",
                key=f"next_module_{current_index}",
                type="primary"
            ):
                next_index = current_index + 1

                if next_index < len(module_names):

                    next_module = module_names[next_index]

                    with st.spinner(
                        f"Generating {next_module}..."
                    ):
                        try:
                            next_module_details = next(
                                    (item for item in modules
                                    if isinstance(item, dict)
                                    and item.get("name") == next_module),
                                    {}
                        )       

                            result = generate_module_code(
                                client=client,
                                approved_requirements=analysis,
                                module_name=next_module,
                                module_details=next_module_details
                            )

                            st.session_state.generated_modules[
                                next_module
                            ] = result

                            save_modules_to_storage(
                                st.session_state.generated_modules
                            )

                            newly_saved_files = save_generated_files(
                                result,
                                active_project_name,
                                project_id=st.session_state.active_project_id
                            )
                            st.session_state.generated_files = (
                                st.session_state.get("generated_files", [])
                                + newly_saved_files
                            )
                            save_project_json(
                                "generated_files.json",
                                st.session_state.generated_files
                            )

                            st.session_state.current_module_index = (
                                next_index
                            )
                            save_project_json(
                            "current_module_index.json",
                                st.session_state.current_module_index
                            )

                            st.rerun()

                        except Exception as error:
                            st.error(
                                f"Code generation failed: {error}"
                            )
                else:
                    st.success(
                        "All project modules have been generated!"
                    )

    else:
        st.success("All project modules have been generated!")
# ============================================
# STEP 5: SOFTWARE INTEGRATION
# ============================================

if (
    module_names
    and all(
        name in st.session_state.generated_modules
        for name in module_names
    )
):

    st.divider()
    st.header("6. Software Integration")

    st.write(
        "All modules are generated. Prepare the main application."
    )

    if st.button("Integrate Project", type="primary"):

        generated_files = st.session_state.get(
            "generated_files", []
        )

        if not generated_files:
            st.error(
                "No generated source files found. "
                "Please check module file generation."
            )

        else:
            with st.spinner("Integrating project modules..."):

                try:
                    integration_result = integrate_project(
                        client=client,
                        project_name=active_project_name,
                        approved_requirements=analysis,
                        generated_files=generated_files
                    )

                    project_dir = get_project_dir()
                    project_dir.mkdir(
                        parents=True,
                        exist_ok=True
                    )

                    app_file = (
                        project_dir
                        / integration_result["main_application"]["file_name"]
                    )

                    app_file.write_text(
                        integration_result["main_application"]["code"],
                        encoding="utf-8"
                    )
                    # Automatically generate functional tests
                    test_generation_result = generate_project_tests(
                        client=client,
                        project_path=str(project_dir),
                        approved_requirements=analysis
                    )

                    st.success(
                        f"Generated {test_generation_result['total_test_files']} "
                        "functional test file(s)."
                )      
                    # Run automatic syntax tests
                    test_result = run_project_tests(
                        str(project_dir)
                    )

                    # Save test results
                    save_project_json(
                        "test_results.json",
                        test_result
                    )

                    st.session_state.test_result = test_result

                    # Display test summary
                    st.subheader("Automatic Test Results")

                    if test_result["status"] == "PASS":
                        st.success(
                            f"All {test_result['total_files']} Python "
                            "files passed the syntax checks."
                        )
                    else:
                        st.warning(
                            f"{test_result['failed_files']} file(s) "
                            "failed or had errors."
                        )

                    # Display individual file results
                    for item in test_result["results"]:
                        if item["status"] == "PASS":
                            st.success(
                                f"{item['file']}: PASS"
                            )
                        else:
                            st.error(
                                f"{item['file']}: "
                                f"{item['status']} - {item['message']}"
                            )

                    # Analyse failures using Debugging Agent
                    if test_result["status"] == "FAIL":

                        debugging_result = analyse_test_failures(
                            client=client,
                            project_path=str(project_dir),
                            test_results=test_result
                        )

                        save_project_json(
                            "debugging_result.json",
                            debugging_result
                        )

                        st.session_state.debugging_result = (
                            debugging_result
                        )

                        st.subheader("Debugging Analysis")

                        st.write(
                            debugging_result.get(
                                "debugging_summary", ""
                            )
                        )

                        st.subheader("Proposed Fixes")

                        for fix in debugging_result.get(
                            "proposed_fixes", []
                        ):
                            st.write("File:", fix.get("file_path"))
                            st.write("Issue:", fix.get("issue"))
                            st.write(
                                "Explanation:",
                                fix.get("explanation")
                            )

                            st.code(
                                fix.get("corrected_code", ""),
                                language="python"
                            )

                        st.info(
                            "Review the proposed corrections before "
                            "making any changes to project files."
                        )


                    save_project_json(
                        "integration_result.json",
                        integration_result
                    )

                    st.session_state.integration_result = (
                        integration_result
                    )

                    st.success(
                        f"Integration entry point created: {app_file}"
                    )

                except Exception as error:
                    st.error(f"Integration failed: {error}")


if st.session_state.get("integration_result"):

    result = st.session_state.integration_result

    st.subheader("Integration Summary")
    st.write(result.get("integration_summary", ""))

    st.subheader("Integration Issues")
    st.write(result.get("integration_issues", []))

    st.subheader("Integration Notes")
    st.write(result.get("integration_notes", []))
 
# Human approval and application of debugging fixes
if st.session_state.get("debugging_result"):

    debugging_result = st.session_state.debugging_result
    proposed_fixes = debugging_result.get("proposed_fixes", [])

    st.divider()
    st.subheader("Human Review and Code Fix Approval")

    if not proposed_fixes:
        st.info("No code corrections are currently pending.")
    else:
        project_root = Path(get_project_dir()).resolve()

        for index, fix in enumerate(proposed_fixes):

            st.markdown(f"### Proposed Fix {index + 1}")

            file_path = fix.get("file_path", "")
            corrected_code = fix.get("corrected_code", "")

            st.write("**File:**", file_path)
            st.write("**Issue:**", fix.get("issue", ""))
            st.write("**Explanation:**", fix.get("explanation", ""))

            st.code(corrected_code, language="python")

            if st.button(
                f"Approve & Apply Fix {index + 1}",
                key=f"approve_fix_{index}"
            ):

                try:
                    if not file_path or not corrected_code:
                        raise ValueError(
                            "File path or corrected code is missing."
                        )

                    target = Path(file_path)

                    if not target.is_absolute():
                        target = target.resolve()

                        if not target.is_relative_to(project_root):
                            target = (project_root / file_path).resolve()

                    if not target.is_relative_to(project_root):
                        raise ValueError(
                            "The proposed file is outside the project folder."
                        )

                    if not target.is_file():
                        raise FileNotFoundError(
                            f"Target file not found: {target}"
                        )

                    backup_path = target.with_name(
                        target.name + ".before_fix.bak"
                    )

                    shutil.copy2(target, backup_path)

                    target.write_text(
                        corrected_code,
                        encoding="utf-8"
                    )

                    st.success(
                        f"Approved fix applied to {target.name}. "
                        f"Backup saved as {backup_path.name}."
                    )

                    debugging_result["proposed_fixes"].pop(index)

                    st.session_state.debugging_result = debugging_result

                    save_project_json(
                        "debugging_result.json",
                        debugging_result
                    )

                    st.rerun()

                except Exception as error:
                    st.error(f"Could not apply fix: {error}")
            if st.button(
                f"Reject Fix {index + 1}",
                key=f"reject_fix_{index}"
            ):

                debugging_result["proposed_fixes"].pop(index)

                st.session_state.debugging_result = debugging_result

                save_project_json(
                    "debugging_result.json",
                    debugging_result
                )

                st.info("Proposed fix rejected. No project files were changed.")

                st.rerun()
       
    
# ============================================
# DISPLAY GENERATED MODULES IN HORIZONTAL TABS
# ============================================

st.divider()
st.subheader("Generated Project Modules")

# Load saved modules if session state is empty
if not st.session_state.get("generated_modules"):

    try:
        st.session_state.generated_modules = (
            load_modules_from_storage()
        )

    except (json.JSONDecodeError, OSError) as error:
        st.error(f"Could not load generated modules: {error}")


if st.session_state.generated_modules:

    st.download_button(
        label="Download All Generated Modules",
        data=json.dumps(
            st.session_state.generated_modules,
            indent=4,
            ensure_ascii=False
        ),
        file_name="codepilot_generated_modules.json",
        mime="application/json"
    )

    module_items = list(
        st.session_state.generated_modules.items()
    )

    module_tabs = st.tabs(
        [name for name, result in module_items]
    )

    for tab, (module_name, module_result) in zip(
        module_tabs, module_items
    ):
        with tab:
            st.subheader(module_name)
            st.write(
                module_result.get("description", "")
            )
            st.json(module_result)

else:
    st.info("No modules have been generated yet.")

generated_file_list = st.session_state.get("generated_files", [])
if generated_file_list:
    with st.expander("Generated source files saved for this project"):
        for generated_file in generated_file_list:
            st.code(generated_file, language="text")

