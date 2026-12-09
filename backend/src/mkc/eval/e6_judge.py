"""The E6 judge (MKC-620, the user's choices of 09.12.2026): Claude Fable 5.2 grades the E6
candidates' outputs beside the gold scores.

- **Role** `e6_judge` (`models.yaml`): `anthropic:claude-fable-5-2` on the Claude API, with
  its effort and output limit; 30-day retention, accepted by the user for public input only
  (the public Berlin PDF and the candidates' drafts).
- **Family rule:** the judge never grades a candidate of its own family (`check_family`, the
  rule of the E3 and E7 judges, design section 10).
- **Prompt** `prompts/e6_judge.v1.md`: one blind call per concept and role, the candidates
  named A, B, ... in a shuffled order, no model names and no gold.
"""

from collections.abc import Iterable

from mkc.api.models_admin import family
from mkc.eval.e6 import Candidate

PROMPT_VERSION = "e6_judge.v1"
PROMPT_ID = "e6_judge"
ROLE = "e6_judge"


def check_family(judge: tuple[str, str], candidates: Iterable[Candidate]) -> None:
    """Refuse (`ValueError`) any candidate of the judge's (provider, model) family."""
    own = family(*judge)
    same = [c.id for c in candidates if family(c.provider, c.model) == own]
    if same:
        raise ValueError(
            f"the judge {judge[0]}:{judge[1]} is of the {own} family, as are {', '.join(same)}: "
            "a judge never grades its own family"
        )
