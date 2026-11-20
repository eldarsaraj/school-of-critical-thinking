# ---------------------------------------------------------------------------
# SHSAT Scoring
# ---------------------------------------------------------------------------
#
# Two scoring systems:
#
# 1. scale_score(raw)  — legacy, used for manual score logging only.
#    Maps 0-47 correct to a section score. Intentionally conservative.
#
# 2. scale_score_adaptive(raw, module)  — used for adaptive tests.
#    Maps 0-57 correct → section score (200-400), with two separate curves:
#      'hard' module: more generous (harder questions deserve more credit)
#      'easy' module: more conservative
#
# Calibration targets (2026 admissions cutoffs):
#   Stuyvesant:    561 composite → 280.5/section avg
#   Bronx Science: 525 composite → 262.5/section avg
#   Brooklyn Tech: 506 composite → 253.0/section avg
#   Brooklyn Latin:495 composite → 247.5/section avg
#
#   Hard path: ~42/57 (74%) correct ≈ 281/section (Stuyvesant territory)
#   Hard path: ~35/57 (61%) correct ≈ 264/section (Bronx Science territory)
#   Easy path: ~40/57 (70%) correct ≈ 253/section (Brooklyn Tech territory)
#   Easy path: ~35/57 (61%) correct ≈ 248/section (Brooklyn Latin territory)
#
#   Ceiling: 57/57 → 350/section → 700 composite max
#     The all-time SHSAT record is 689; 800 is statistically impossible.
#     Average test-taker scores ~400 composite (200/section) = our floor.
#
#   Random guessing (14/57, 25% on 4-choice MC):
#     → ~208/section easy, ~216/section hard → ~416-432 composite
#     (well below the 495 Brooklyn Latin floor, as expected)
#
#   Intentionally conservative — students should not overestimate readiness.
#   These are piecewise-linear approximations; the DOE does not publish tables.
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Legacy: manual score logging (pre-adaptive, 47 scored questions)
# ---------------------------------------------------------------------------

_LEGACY_SCALE = {
    0: 100, 1: 103, 2: 107, 3: 111, 4: 115, 5: 119, 6: 123, 7: 127, 8: 131, 9: 135,
    10: 139, 11: 143, 12: 147, 13: 151, 14: 155, 15: 159, 16: 163, 17: 167, 18: 171, 19: 175,
    20: 179, 21: 183, 22: 187, 23: 191, 24: 195, 25: 200, 26: 205, 27: 210, 28: 215, 29: 220,
    30: 225, 31: 230, 32: 237, 33: 244, 34: 251, 35: 258, 36: 265, 37: 272, 38: 279, 39: 286,
    40: 293, 41: 300, 42: 307, 43: 314, 44: 320, 45: 330, 46: 342, 47: 355,
}


def scale_score(raw: int) -> int:
    """Legacy: scaled section score for manually logged scores (0–47 correct)."""
    raw = max(0, min(raw, 47))
    return _LEGACY_SCALE[raw]


# ---------------------------------------------------------------------------
# Adaptive: 57 scored questions per section (routing + one module)
# ---------------------------------------------------------------------------

def _build_table(anchors: list[tuple[int, int]]) -> dict[int, int]:
    """Piecewise-linear interpolation over anchor points → full lookup dict."""
    table = {}
    for i in range(len(anchors) - 1):
        x0, y0 = anchors[i]
        x1, y1 = anchors[i + 1]
        for x in range(x0, x1):
            t = (x - x0) / (x1 - x0)
            table[x] = round(y0 + t * (y1 - y0))
    table[anchors[-1][0]] = anchors[-1][1]
    return table


# Easy-module path: conservative — easier questions earn less per correct answer
# ~40/57 (70%) needed for Brooklyn Latin territory (~248/section)
# ~35/57 (61%) → ~242/section (below Brooklyn Latin)
# Flattened in the 21-40 range to prevent overconfidence on easy-module scores
# Ceiling: 57/57 → 350/section (composite 700) — all-time record is 689
_EASY_ANCHORS = [
    (0, 200), (7, 203), (14, 208), (21, 212), (28, 224),
    (35, 242), (40, 248), (46, 280), (50, 310), (57, 350),
]

# Hard-module path: more generous — harder questions earn more per correct answer
# ~42/57 (74%) needed for Stuyvesant territory (~281/section)
# ~35/57 (61%) needed for Bronx Science territory (~264/section)
# Ceiling: 57/57 → 350/section (composite 700) — all-time record is 689
_HARD_ANCHORS = [
    (0, 200), (7, 207), (14, 216), (21, 229), (28, 249),
    (35, 264), (42, 281), (50, 320), (57, 350),
]

_EASY_TABLE = _build_table(_EASY_ANCHORS)
_HARD_TABLE = _build_table(_HARD_ANCHORS)


def scale_score_adaptive(raw: int, module: str) -> int:
    """
    Scaled section score for adaptive tests.
    raw    — correct answers on routing + assigned module combined (0–57)
    module — 'easy' or 'hard'
    """
    raw = max(0, min(raw, 57))
    table = _HARD_TABLE if module == 'hard' else _EASY_TABLE
    return table[raw]


# ---------------------------------------------------------------------------
# School placement
# ---------------------------------------------------------------------------

def compute_placement(composite: int | None, cutoffs) -> list[dict]:
    """
    Return placement info for each school relative to current composite.
    """
    if composite is None:
        return []
    result = []
    for c in cutoffs:
        gap = composite - c.cutoff_score
        if gap >= 0:
            status, heat_bg = "above", "#1a7f3c"
        elif gap >= -30:
            status, heat_bg = "close", "#52796f"
        elif gap >= -60:
            status, heat_bg = "below", "#8a6700"
        elif gap >= -100:
            status, heat_bg = "below", "#b5540a"
        else:
            status, heat_bg = "below", "#a4161a"
        result.append({
            "school_short": c.school_short,
            "school_name": c.school_name,
            "cutoff": c.cutoff_score,
            "seats": c.approximate_seats,
            "gap": gap,
            "status": status,
            "heat_bg": heat_bg,
        })
    return result


# ---------------------------------------------------------------------------
# IRT (Bayesian Rasch) scoring — used for adaptive tests
# ---------------------------------------------------------------------------

import math
from scipy.optimize import minimize_scalar

IRT_CONFIG = {
    "difficulty_map": {"easy": -0.5, "medium": 0.0, "hard": 0.6},
    "prior_mean": 0.0,
    "prior_sd": 1.0,
    "routing_threshold": 0.0,
    # Sigmoid mapping params
    "k": 1.0,
    "c": 1.0,
    "theta_L": -3.0,
    "theta_U": 4.0,
    "score_min": 200,
    "score_max": 650,
}


def irt_estimate_theta(responses):
    """
    MAP estimate of ability (theta) via Bayesian Rasch model.
    responses: list of (is_correct: bool, b: float) tuples
    Returns float theta in [-4, 4].
    """
    cfg = IRT_CONFIG
    if not responses:
        return cfg["prior_mean"]

    def neg_log_posterior(theta):
        # Prior: N(prior_mean, prior_sd)
        prior = 0.5 * ((theta - cfg["prior_mean"]) / cfg["prior_sd"]) ** 2
        # Likelihood: product of Rasch P(correct | theta, b)
        ll = 0.0
        for correct, b in responses:
            logit = theta - b
            # Numerically stable log-likelihood
            if logit > 20:
                log_p = 0.0 if correct else -logit
            elif logit < -20:
                log_p = logit if correct else 0.0
            else:
                log_p = math.log(1 / (1 + math.exp(-logit))) if correct else math.log(1 / (1 + math.exp(logit)))
            ll -= log_p
        return prior + ll

    result = minimize_scalar(neg_log_posterior, bounds=(-4, 4), method="bounded")
    return result.x


def irt_route_module(responses):
    """
    Route to easy or hard module based on IRT theta from routing answers.
    responses: list of (is_correct: bool, b: float) tuples
    Returns (module: str, theta: float).
    """
    theta = irt_estimate_theta(responses)
    module = "hard" if theta >= IRT_CONFIG["routing_threshold"] else "easy"
    return module, theta


def _irt_normalized(theta):
    """Normalized sigmoid of theta → value in [0.0, 1.0]."""
    cfg = IRT_CONFIG
    k, c = cfg["k"], cfg["c"]
    theta_L, theta_U = cfg["theta_L"], cfg["theta_U"]

    def _sigmoid(x):
        return 1 / (1 + math.exp(-(k * (x - c))))

    sig = _sigmoid(theta)
    sig_L = _sigmoid(theta_L)
    sig_U = _sigmoid(theta_U)

    return max(0.0, min(1.0, (sig - sig_L) / (sig_U - sig_L)))


def irt_theta_to_scaled(theta):
    """
    Map theta to scaled score in [score_min, score_max] via normalized sigmoid.
    """
    s_min, s_max = IRT_CONFIG["score_min"], IRT_CONFIG["score_max"]
    return round(s_min + _irt_normalized(theta) * (s_max - s_min))


def irt_theta_to_percent(theta):
    """Map theta to 0–100 percentage score."""
    return round(_irt_normalized(theta) * 100)


def irt_score_attempt(attempt):
    """
    Score a completed adaptive TestAttempt using IRT.
    Returns dict with ela_scaled, math_scaled, composite.
    """
    from .models import Answer

    cfg = IRT_CONFIG
    diff_map = cfg["difficulty_map"]

    answers = (
        Answer.objects
        .filter(attempt=attempt, is_correct__isnull=False)
        .select_related("question")
    )

    ela_responses = []
    math_responses = []
    for a in answers:
        b = diff_map.get(a.question.difficulty, 0.0)
        pair = (a.is_correct, b)
        if a.question.section == "ELA":
            ela_responses.append(pair)
        elif a.question.section == "Math":
            math_responses.append(pair)

    theta_ela = irt_estimate_theta(ela_responses)
    theta_math = irt_estimate_theta(math_responses)

    ela_scaled = irt_theta_to_scaled(theta_ela)
    math_scaled = irt_theta_to_scaled(theta_math)
    composite = irt_theta_to_scaled((theta_ela + theta_math) / 2)

    return {
        "ela_scaled": ela_scaled,
        "math_scaled": math_scaled,
        "composite": composite,
    }


def irt_score_hunter_attempt(attempt):
    """
    Score a completed Hunter TestAttempt using IRT.
    Returns dict with ela_scaled (0–100), math_scaled (0–100), composite (0–100).
    """
    from .models import Answer

    diff_map = IRT_CONFIG["difficulty_map"]

    answers = (
        Answer.objects
        .filter(attempt=attempt, is_correct__isnull=False)
        .select_related("question")
    )

    rc_responses = []
    math_responses = []  # QR + MA pooled
    for a in answers:
        b = diff_map.get(a.question.difficulty, 0.0)
        pair = (a.is_correct, b)
        if a.question.section == "reading_comprehension":
            rc_responses.append(pair)
        elif a.question.section in ("quantitative_reasoning", "math_achievement"):
            math_responses.append(pair)

    theta_rc = irt_estimate_theta(rc_responses)
    theta_math = irt_estimate_theta(math_responses)

    ela_scaled = irt_theta_to_percent(theta_rc)
    math_scaled = irt_theta_to_percent(theta_math)
    composite = irt_theta_to_percent((theta_rc + theta_math) / 2)

    return {
        "ela_scaled": ela_scaled,
        "math_scaled": math_scaled,
        "composite": composite,
    }
