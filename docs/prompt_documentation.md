# Prompts

Files: `prompts/<agent>/vN.yaml`. The lowest version is loaded and activated the first time an organisation uses it.
Shipped files added later are not imported into an existing organisation; add new versions in Prompt Studio.
Sections: role, context, task, input, constraints, tools, error_handling, evaluation_criteria, examples (optional).
The output schema is generated from the Pydantic model. Inputs go in the user message inside `<untrusted_data>` tags.

Zero-shot: security. Few-shot: orchestrator. Role: all. Self-check: strategy. Critique: reviewer. Chaining: analyst -> strategy -> report.

Evaluation (33 scenarios, `evaluation/datasets`) measures intent, structure, evidence use and invented numbers.
It does not measure writing quality. The scenario set is small: compare with repeats and read the outputs
before activating a version. Nothing is activated automatically.
