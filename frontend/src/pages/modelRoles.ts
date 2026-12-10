// MKC-612 (the user, 09.12.2026): what each model role does, shown under its name on the Roles
// tab. The roles are `Role` in backend/src/mkc/models/types.py and `roles:` in models.yaml; a
// role with no entry here is shown by its name alone.

export const ROLES_HINT =
  'A role is one job in the app that calls a model. The code asks for the role, never for a model, so you can ' +
  'change the model of a job here without touching the code. The prompts are what the role sends to its model.'

export const ROLE_NOTES: Record<string, string> = {
  extract_vision: "Reads the operator's PDF pages and diagrams and drafts a Messkonzept record for review.",
  facts: "Turns the user's free-text site description into structured site facts for the advisor.",
  explain: 'Answers "why?" questions about a record or a recommendation, citing the sources it was given.',
  judge: 'The general eval judge of the first design; no check calls it today (the evals use the judges below).',
  gold_draft: 'Drafts the gold records for the extraction eval, with another model family than extract_vision.',
  infer_lbs: 'Writes the reason for each LBS code the code inferred from a draft; it cannot add a code.',
  decide: "The decision layer's model fallback: answers the scope, injection and \"is it stated?\" checks.",
  rule_draft: "Drafts the advisor's rule conditions from the operator's prose.",
  rule_check: 'Checks the drafted rule conditions, with another model family than rule_draft.',
  e3_judge: "Judges the advisor's explanations in the E3 eval (faithfulness, completeness, honesty, clarity).",
  e7_judge: 'Judges the "why?" answers in the E7 eval: faithfulness, answer relevancy and context precision.',
  e6_judge: "Grades the E6 candidates' drafts and LBS reasons, blind, beside the gold scores (Claude Fable 5.2).",
  rerank: 'Reorders the retrieved passages before an answer, when reranking is switched on.',
}
