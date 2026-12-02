"""Layer 5 — claim guardrails for the final conclusion (honest output).

  C1  every conclusion is scoped to the simulated model; translational over-claims are rewritten and flagged
  C2  causal language is allowed only for variables that were actually manipulated in this run
  C3  'proves' / 'confirms beyond doubt' style certainty is downgraded; simulations support, they don't prove
  C4  a 'best hypothesis' must have supporting evidence; otherwise the conclusion is explicitly 'inconclusive'
  C5  required limitations are always appended (model simplifications, parameter ranges explored, seeds)
"""
from __future__ import annotations

import re

from ..schemas import Conclude, EnvironmentSpec, GuardrailFinding, Hypothesis

OVERCLAIM = [
    (re.compile(r"\bin (?:the )?human brains?\b", re.I), "in this simulated circuit"),
    (re.compile(r"\bthe (?:human )?brain\b", re.I), "the simulated circuit"),
    (re.compile(r"\b(?:patients?|people|humans?)\b", re.I), "the model"),
    (re.compile(r"\bprov(?:es|ed|en)\b", re.I), "supports"),
    (re.compile(r"\bconfirms? beyond doubt\b", re.I), "is consistent with"),
    (re.compile(r"\b(?:definitely|certainly|undeniably)\b", re.I), "likely"),
]
CLINICAL = re.compile(r"\b(alzheimer\w*|adhd|schizophreni\w*|dementia|treatment|therapy|cure|diagnos\w*)\b", re.I)


def check_conclusion(c: Conclude, spec: EnvironmentSpec, hypotheses: list[Hypothesis],
                     manipulated: set[str], n_experiments: int, seeds_used: int) -> tuple[Conclude, list[GuardrailFinding]]:
    F: list[GuardrailFinding] = []
    text = c.summary
    for pat, repl in OVERCLAIM:
        if pat.search(text):
            F.append(GuardrailFinding(layer="claims", rule="C1/C3.overclaim", severity="fix",
                                      message=f"Rewrote over-claim '{pat.search(text).group(0)}' → '{repl}'."))
            text = pat.sub(repl, text)
    if CLINICAL.search(text):
        F.append(GuardrailFinding(layer="claims", rule="C1.clinical", severity="fix",
                                  message="Removed clinical framing; a rate model can't speak to disorders or treatments."))
        text = CLINICAL.sub("[out of scope]", text)
    # C2 causal language about unmanipulated parameters
    for p in spec.params:
        if p.name not in manipulated and re.search(rf"\b{re.escape(p.name)}\b.*\b(causes?|drives?|controls?|determines?)\b|"
                                                   rf"\b(causes?|drives?|controls?|determines?)\b.*\b{re.escape(p.name)}\b", text, re.I):
            F.append(GuardrailFinding(layer="claims", rule="C2.causal_without_intervention", severity="warn",
                                      message=f"Causal language about '{p.name}', which was never manipulated in this run, is not supported."))
    best = next((h for h in hypotheses if h.id == c.best_hypothesis_id), None)
    if best is not None and not any(e.verdict == "supported" for e in best.evidence):
        F.append(GuardrailFinding(layer="claims", rule="C4.unsupported_best", severity="fix",
                                  message=f"{best.id} has no supporting evidence; conclusion marked inconclusive."))
        c = c.model_copy(update={"best_hypothesis_id": None})
        text = "Inconclusive: no hypothesis received supporting evidence. " + text
    if c.best_hypothesis_id is None and not text.lower().startswith("inconclusive"):
        text = "Inconclusive: " + text
    lim = list(c.limitations)
    required = [
        f"All findings concern a simplified simulated model ({spec.title}), not biological brains.",
        f"Only {n_experiments} experiment(s) over the tested parameter ranges, with {seeds_used} seed(s) per condition; untested regimes may behave differently.",
        f"Manipulated: {sorted(manipulated) or 'nothing'}; all other parameters were held at fixed values.",
    ]
    for r in required:
        if r not in lim:
            lim.append(r)
    return c.model_copy(update={"summary": text, "limitations": lim}), F
