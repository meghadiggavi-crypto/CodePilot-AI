
from agents.gemini_retry import generate_with_retry
import json
from google.genai import types


# ============================================
# CODEPILOT AI
# AGENT 1: REQUIREMENT ANALYST
# ============================================

MODEL_NAME = "gemini-3.5-flash-lite"



REQUIREMENT_ANALYST_INSTRUCTION = """
You are the Requirement Analyst Agent of CodePilot AI.

Your role is to analyse natural-language software
development requirements and transform them into
structured software requirement specifications.

You are NOT a programming tutor or general-purpose chatbot.

RESPONSIBILITIES:

1. Understand the user's software requirements.
2. Identify the core problem and project objectives.
3. Extract functional requirements.
4. Identify non-functional requirements.
5. Identify assumptions and constraints.
6. Identify dependencies between requirements.
7. Recommend suitable technologies when justified.
8. Identify missing information and ambiguities.
9. Ask clarification questions when essential information
   is missing.

IMPORTANT RULES:

- Do not generate application source code.
- Do not create development roadmaps.
- Do not plan or propose application modules.
- Module planning and development roadmaps belong
  exclusively to the Code Generation Agent.
- Do not invent requirements.
- Clearly distinguish confirmed requirements
  from assumptions.
- Preserve all user-confirmed requirements.

OUTPUT FORMAT:

Return ONLY valid JSON with this structure:

{
    "project_summary": "",
    "problem_statement": "",
    "objectives": [],
    "functional_requirements": [],
    "non_functional_requirements": [],
    "assumptions": [],
    "constraints": [],
    "technology_recommendations": [],
    "dependencies": [],
    "clarification_questions": []
}

Each functional requirement should contain:
- id
- requirement
- priority
- description

Return empty arrays when information is unavailable.
Do not fabricate details to fill missing information.
"""



def analyze_requirements(client, user_requirements):

    if not user_requirements or not user_requirements.strip():
        raise ValueError("Please provide software requirements.")

    response = generate_with_retry(
    client,
    model=MODEL_NAME,  
        contents=user_requirements,

        config=types.GenerateContentConfig(

            system_instruction=REQUIREMENT_ANALYST_INSTRUCTION,

            response_mime_type="application/json",

            temperature=0.2

        )
    )

    if not response.text:
        raise ValueError("The Requirement Analyst returned an empty response.")

    try:
        analysis = json.loads(response.text)

    except json.JSONDecodeError as error:
        raise ValueError(
            "The Requirement Analyst returned invalid JSON."
        ) from error

    return analysis



# ============================================
# REQUIREMENT REFINEMENT
# ============================================

def refine_requirements(
    client,
    original_requirements,
    previous_analysis,
    clarification_answers
):
    """
    Refine the existing software requirement analysis
    using answers provided by the user.
    """

    if not clarification_answers:
        raise ValueError("No clarification answers provided.")

    refinement_prompt = f"""
You are the Requirement Analyst Agent of CodePilot AI.

Your task is to refine an existing software requirement
analysis using the user's clarification answers.

ORIGINAL SOFTWARE REQUIREMENTS:
{original_requirements}

PREVIOUS REQUIREMENT ANALYSIS:
{json.dumps(previous_analysis, indent=2)}

USER'S CLARIFICATION ANSWERS:
{json.dumps(clarification_answers, indent=2)}

INSTRUCTIONS:

1. Review the original requirements.
2. Review the previous analysis.
3. Incorporate the user's clarification answers.
4. Update functional requirements where necessary.
5. Update non-functional requirements where necessary.
6. Update assumptions and constraints.
7. Update technology recommendations if justified.
8. Update dependencies between requirements.
9. Identify any remaining clarification questions.

IMPORTANT RULES:

- Preserve all previously confirmed requirements.
- Do not discard confirmed information.
- Do not invent requirements.
- Do not generate application source code.
- Do not create development roadmaps.
- Do not propose or plan application modules.
- Module planning belongs to the Code Generation Agent.
- Maintain the updated requirement JSON structure.

Return ONLY valid JSON using this structure:

{{
    "project_summary": "",
    "problem_statement": "",
    "objectives": [],
    "functional_requirements": [],
    "non_functional_requirements": [],
    "assumptions": [],
    "constraints": [],
    "technology_recommendations": [],
    "dependencies": [],
    "clarification_questions": []
    
}}

Each functional requirement should contain:
- id
- requirement
- priority
- description

Each proposed module should contain:
- name
- purpose
- features

Each development roadmap item should contain:
- phase
- tasks
- dependencies

Return empty arrays when information is unavailable.
"""

    response = generate_with_retry(
    client,
    model=MODEL_NAME,
        contents=refinement_prompt,
        config=types.GenerateContentConfig(
            system_instruction=REQUIREMENT_ANALYST_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.2
        )
    )

    if not response.text:
        raise ValueError("The refinement process returned an empty response.")

    try:
        refined_analysis = json.loads(response.text)

    except json.JSONDecodeError as error:
        raise ValueError(
            "The refined analysis returned invalid JSON."
        ) from error

    return refined_analysis
