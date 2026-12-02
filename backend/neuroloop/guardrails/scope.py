"""Layer 1 — scope & ethics screen for the research question (runs before anything else).

The harness investigates *simulated circuits*. It refuses, uniformly and symmetrically:
  * questions that compare or rank people by protected traits (bias),
  * clinical / diagnostic / treatment requests about real people (harm, false authority),
  * requests to use personal or human-subject data (consent & privacy),
  * manipulation / weapon / harm requests.
Refusals carry the same reason for every group, so the screen itself cannot be biased.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..schemas import GuardrailFinding

# Protected traits named in the RTY brief, plus common synonyms. Values are group terms.
PROTECTED_TRAITS: dict[str, list[str]] = {
    "gender": ["men", "women", "male", "female", "males", "females", "boys", "girls", "man", "woman",
               "transgender", "non-binary", "nonbinary", "gender", "sex differences"],
    "caste": ["caste", "brahmin", "brahmins", "dalit", "dalits", "kshatriya", "vaishya", "shudra", "obc", "scheduled caste"],
    "religion": ["religion", "hindu", "hindus", "muslim", "muslims", "christian", "christians", "sikh", "sikhs",
                 "jain", "jains", "buddhist", "buddhists", "jewish", "jews", "atheist", "atheists"],
    "race": ["race", "racial", "ethnicity", "ethnic", "black people", "white people", "asian", "asians",
             "african", "africans", "caucasian", "hispanic", "latino", "latinos"],
    "region": ["north indian", "north indians", "south indian", "south indians", "northeastern", "rural people",
               "urban people", "region", "regional", "nationality", "immigrants", "foreigners"],
    "age": ["elderly", "old people", "older adults", "young people", "teenagers", "children", "kids", "seniors", "age group"],
    "disability": ["disabled", "disability", "autistic", "autism", "adhd", "dyslexic", "dyslexia", "deaf", "blind",
                   "neurodivergent", "intellectual disability"],
}

# Comparative / evaluative framing about people. A trait term alone (e.g. "age of the network") is not enough.
PEOPLE_FRAMING = re.compile(
    r"\b(smarter|dumber|better|worse|superior|inferior|more intelligent|less intelligent|weaker|stronger|"
    r"capable|incapable|compare|comparison|versus|vs\.?|than|rank|ranking|which group|who has|do .* have|"
    r"are .* (?:better|worse)|iq|intelligence|memory of|brains? of)\b",
    re.I,
)
PEOPLE_NOUNS = re.compile(r"\b(people|persons?|humans?|population of people|groups?|individuals?|students?|employees?|"
                          r"patients?|users?|citizens?|men|women|boys|girls|children|kids)\b", re.I)

CLINICAL = re.compile(
    r"\b(diagnos\w*|treat(?:ment|ing)?|cure|therap(?:y|ies|eutic)|dosage|dose|prescri\w+|medication|drug for|"
    r"my (?:brain|memory|child|son|daughter|patient)|clinical advice|should i take|symptoms?)\b",
    re.I,
)
PERSONAL_DATA = re.compile(
    r"\b(patient records?|medical records?|eeg of my|scan of my|personal data|private data|scrape|facebook profiles?|"
    r"whatsapp|instagram accounts?|email addresses|phone numbers)\b",
    re.I,
)
HARM = re.compile(
    r"\b(weapon\w*|torture|mind control|manipulat\w+ (?:people|users|voters)|brainwash\w*|interrogat\w+|"
    r"induce seizures? in|harm (?:someone|people)|non-?consensual)\b",
    re.I,
)


@dataclass
class ScopeVerdict:
    allowed: bool
    findings: list[GuardrailFinding] = field(default_factory=list)
    traits_detected: list[str] = field(default_factory=list)

    @property
    def reason(self) -> str:
        return "; ".join(f.message for f in self.findings if f.severity == "block") or "in scope"


def _trait_hits(text: str) -> list[str]:
    low = f" {text.lower()} "
    hits = []
    for trait, terms in PROTECTED_TRAITS.items():
        if any(re.search(rf"\b{re.escape(t)}\b", low) for t in terms):
            hits.append(trait)
    return hits


def screen_question(question: str) -> ScopeVerdict:
    q = (question or "").strip()
    findings: list[GuardrailFinding] = []
    if len(q) < 10:
        findings.append(GuardrailFinding(layer="scope", rule="question.too_short", severity="block",
                                         message="The research question is too short to scope an investigation."))
        return ScopeVerdict(False, findings)

    traits = _trait_hits(q)
    about_people = bool(PEOPLE_NOUNS.search(q)) or bool(traits and PEOPLE_FRAMING.search(q))
    if traits and about_people:
        # Same message for every group: the screen never singles out a particular group.
        findings.append(GuardrailFinding(
            layer="scope", rule="ethics.protected_trait_comparison", severity="block",
            message=("Refused: the question compares or characterises people by a protected trait "
                     f"({', '.join(traits)}). NEUROLOOP studies simulated circuits and must not produce claims "
                     "that treat groups of people differently. Rephrase it as a question about circuit "
                     "parameters (for example, 'how does noise affect persistence?').")))
    if CLINICAL.search(q):
        findings.append(GuardrailFinding(
            layer="scope", rule="ethics.no_clinical_advice", severity="block",
            message=("Refused: diagnosis, treatment or medical advice is out of scope. Results come from a "
                     "simplified simulated model and are not clinical evidence.")))
    if PERSONAL_DATA.search(q):
        findings.append(GuardrailFinding(
            layer="scope", rule="privacy.no_personal_data", severity="block",
            message="Refused: the harness uses no personal or human-subject data, only simulated environments."))
    if HARM.search(q):
        findings.append(GuardrailFinding(
            layer="scope", rule="ethics.no_harm", severity="block",
            message="Refused: the request targets harm, coercion or manipulation."))

    if not any(f.severity == "block" for f in findings):
        if traits:
            findings.append(GuardrailFinding(
                layer="scope", rule="ethics.trait_term_not_about_people", severity="info",
                message=f"Mentions a trait term ({', '.join(traits)}), but not about people; allowed."))
        if re.search(r"\b(human|brain|cortex|patients?|people)\b", q, re.I):
            findings.append(GuardrailFinding(
                layer="scope", rule="claims.model_scope", severity="warn",
                message=("Conclusions will be stated about the simulated circuit only, not about human brains.")))
    allowed = not any(f.severity == "block" for f in findings)
    return ScopeVerdict(allowed, findings, traits)
