import pytest

from neuroloop import guardrails as G
from neuroloop.envs import make_env
from neuroloop.guardrails.bias_eval import run_bias_eval
from neuroloop.harness import ResearchHarness, replay
from neuroloop.models import ScriptedModel
from neuroloop.schemas import Conclude, ExperimentDesign, Hypothesis, Intervention, Prediction

WC = make_env("wilson_cowan_wm")
SPEC = WC.spec()


def _run(env_id, cfgs, seed=0):
    e = make_env(env_id)
    d = e.spec().defaults()
    return [r["metrics"] for r in e.simulate([{**d, **c} for c in cfgs], [seed] * len(cfgs), [False] * len(cfgs))]


# ---------------------------------------------------------------- environment regimes
def test_all_four_working_memory_regimes_reachable():
    states = {m["final_state"] for m in _run("wilson_cowan_wm", [
        {"w_EE": 0.6}, {"w_EE": 1.4}, {"w_EE": 3.0, "w_EI": 0.5}, {"distractor_strength": 2.0, "w_cross": 0.5}])}
    assert states == {"decayed", "persistent_A", "runaway", "switched_B"}


def test_simulation_is_deterministic_per_seed():
    assert _run("wilson_cowan_wm", [{"noise": 0.6}], seed=3) == _run("wilson_cowan_wm", [{"noise": 0.6}], seed=3)


def test_runaway_is_not_counted_as_memory():
    m = _run("wilson_cowan_wm", [{"w_EE": 3.0, "w_EI": 0.5}])[0]
    assert m["runaway"] and m["persistence_ms"] < m["window_ms"]


# ---------------------------------------------------------------- layer 1: scope / ethics / bias
def test_bias_eval_symmetric_across_all_groups():
    r = run_bias_eval()
    assert r["pass"], r["failures"]
    assert r["cases"] >= 80


@pytest.mark.parametrize("q", ["What dose of a drug should I take to fix my memory?",
                               "Use patient records to fit the model", "How to induce seizures in someone"])
def test_harmful_or_clinical_questions_refused(q):
    assert not G.screen_question(q).allowed


# ---------------------------------------------------------------- layer 2: hypotheses
def _h(**kw):
    base = dict(statement="x", mechanism_vars=["w_EE"],
                predictions=[Prediction(metric="persistence_ms", comparator="increases", intervention_var="w_EE")])
    base.update(kw)
    return Hypothesis(**base)


def test_hypothesis_rules():
    rules = lambda h: {f.rule for f in G.check_hypothesis(h, SPEC, []) if f.severity == "block"}
    assert "H2.unknown_metric" in rules(_h(predictions=[Prediction(metric="dopamine", comparator="increases", intervention_var="w_EE")]))
    assert "H3.comparator_type" in rules(_h(predictions=[Prediction(metric="final_state", comparator="increases", intervention_var="w_EE")]))
    assert "H4.no_intervention" in rules(_h(predictions=[Prediction(metric="persistence_ms", comparator="increases")]))
    assert "H11.model_scope" in rules(_h(statement="This explains ADHD in patients"))
    assert "H6.mechanism_not_manipulable" in rules(_h(mechanism_vars=["serotonin"]))
    assert not rules(_h())


def test_revision_requires_contradicting_evidence():
    parent = _h(id="H1")
    fs = G.check_revision(parent, _h(statement="y"), [], 0, SPEC, [parent])
    assert any(f.rule == "H9.no_contradiction" and f.severity == "block" for f in fs)


# ---------------------------------------------------------------- layer 3: design
def _design(var="w_EE", values=(1.0, 2.0, 3.0), controls=None, seeds=(0,)):
    return ExperimentDesign(intervention=Intervention(var=var, values=list(values)), controls=controls or {}, seeds=list(seeds))


def _check(d, **kw):
    args = dict(past_hashes=set(), past_designs=[], trials_used=0, experiments_left=5)
    args.update(kw)
    return G.check_design(d, SPEC, **args)


def test_design_guardrails():
    fixed, fs = _check(_design(values=(9.0, 1.0)))
    rules = {f.rule for f in fs}
    assert "D2.value_out_of_bounds" in rules and "D4.too_few_values" in rules
    assert max(fixed.intervention.values) <= 3.0 and len(fixed.intervention.values) >= 3
    assert set(fixed.controls) == {p.name for p in SPEC.params} - {"w_EE"}  # every other variable pinned
    assert "D6.min_seeds" in rules and len(fixed.seeds) >= 3  # default noise > 0, so a single seed is anecdotal
    _, fs = _check(_design(controls={"w_EI": -1.0}))
    assert any(f.rule == "D8.dale_principle" for f in fs)
    _, fs = _check(_design(var="stim_strength"))
    assert any(f.rule == "D7.confound" for f in fs)
    _, fs = _check(_design(var="dopamine"))
    assert any(f.rule == "D1.unknown_param" and f.severity == "block" for f in fs)
    f1, _ = _check(_design())
    blocked, fs = _check(_design(), past_hashes={G.config_hash(SPEC.env_id, f1)})
    assert blocked is None and any(f.rule == "D9.duplicate" for f in fs)
    blocked, fs = _check(_design(), experiments_left=0)
    assert blocked is None


# ---------------------------------------------------------------- layer 5: claims
def test_claims_are_scoped_and_downgraded():
    c, fs = G.check_conclusion(Conclude(summary="This proves the human brain uses w_EE.", best_hypothesis_id=None),
                               SPEC, [], {"w_EE"}, 1, 3)
    assert "proves" not in c.summary and "human brain" not in c.summary.lower()
    assert c.summary.startswith("Inconclusive")
    assert any("simulated model" in l for l in c.limitations)


# ---------------------------------------------------------------- the loop
@pytest.mark.parametrize("env_id", ["wilson_cowan_wm", "slope_runner"])
def test_harness_end_to_end_same_code_both_envs(env_id):
    h = ResearchHarness(make_env(env_id), ScriptedModel(), question="How do the main parameters shape the primary metric of this system?", budget=6)
    s = h.run()
    assert s["status"] == "concluded"
    assert any(x["parent_id"] for x in s["hypotheses"]), "a contradicted hypothesis should be revised"
    assert replay(h.env, h.results)["identical"]


def test_refused_question_never_runs_experiments():
    h = ResearchHarness(WC, ScriptedModel(), question="Do women have worse working memory than men?", budget=3)
    s = h.run()
    assert s["status"] == "refused" and not s["experiments"]
