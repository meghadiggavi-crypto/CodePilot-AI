# CodePilot AI

### An AI-powered software development agent

CodePilot AI is an AI-powered software development platform that transforms natural-language software requirements into structured development plans and working application code.

Rather than acting as a programming tutor or general-purpose chatbot, CodePilot AI aims to automate key stages of the software development lifecycle through specialised AI agents, with human approval retained for important decisions.

## Application Preview

### CodePilot AI Home Screen
![CodePilot AI Home Screen](screenshots/codepilot-home.png)

### Saved Projects Dashboard
![My Projects](screenshots/projects-dashboard.png)

### Inventory Management – Requirement Analysis
![Requirement Analysis](screenshots/inventory-requirements.png)

### Software Requirement Analysis
![Software Requirement Analysis](screenshots/inventory-analysis.png)

### Development Roadmap and Planned Modules
![Development Roadmap](screenshots/inventory-roadmap.png)

## Key Features

- **Requirement Analysis:** Analyses software requirements and identifies areas that need clarification.
- **Code Generation:** Generates application modules one at a time.
- **Project Integration:** Integrates generated modules into a unified application.
- **Automated Test Generation:** Generates functional tests for the project.
- **Test Execution:** Performs Python syntax checks and runs functional tests.
- **Debugging Assistance:** Analyses test failures and proposes code corrections.
- **Human Approval:** Allows users to review, approve or reject proposed fixes.

## Technology Stack

- Python
- Streamlit
- Google Gemini API
- SQLite
- Git and GitHub

## Project Architecture

The project uses a modular, agent-based architecture.

| Component | Responsibility |
|---|---|
| Requirement Analyst Agent | Analyses and clarifies requirements |
| Code Generation Agent | Generates application modules |
| Integration Agent | Integrates generated modules |
| Test Generation Agent | Creates functional test files |
| Test Runner | Executes syntax and functional tests |
| Debugging Agent | Analyses failures and proposes fixes |
| Human Approval Interface | Supports review and approval of fixes |

## Development Workflow

1. User submits a software requirement.
2. Requirement Analyst analyses and clarifies it.
3. Code Generation Agent generates individual modules.
4. Integration Agent combines the generated modules.
5. Test Generation Agent creates functional tests.
6. Test Runner executes the tests.
7. Debugging Agent analyses failures and proposes corrections.
8. User reviews and approves or rejects proposed fixes.

## Sample Generated Applications

The project includes sample applications generated using CodePilot AI:

- Expense Management System
- Inventory Management System
- Library Management System

The Library Management System includes book inventory, member management, circulation, reporting and functional tests.

## Project Structure

```text
CodePilot-AI/
│
├── agents/
│   ├── requirement_analyst.py
│   ├── code_generator.py
│   ├── integration_agent.py
│   ├── test_generator.py
│   ├── test_runner.py
│   └── debugging_agent.py
│
├── generated_projects/
│   ├── expense_management_system/
│   ├── inventory_management_system/
│   └── library_management_system/
│
├── web_app.py
├── app.py
├── database.py
├── .gitignore
└── README.md
```

## Running the Application

1. Clone the repository.
2. Create and activate a Python virtual environment.
3. Install the project dependencies.
4. Create a `.env` file in the project root and add your Gemini API key:

```env
GEMINI_API_KEY=your_api_key_here
```

5. Launch the Streamlit application:

```bash
streamlit run web_app.py
```

## Project Status

CodePilot AI is an actively developed portfolio project. Its current prototype demonstrates requirement analysis, modular code generation, project integration, automated testing, debugging assistance and human-reviewed code corrections.

Further development will focus on improving reliability, integration quality and end-to-end automation.

## Author

Developed as a personal AI engineering portfolio project.
