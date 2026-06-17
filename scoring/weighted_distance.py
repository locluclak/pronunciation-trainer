import json
import os

_PHONEME_COSTS = None


def load_phoneme_costs(costs_path=None):
    global _PHONEME_COSTS
    if _PHONEME_COSTS is not None:
        return _PHONEME_COSTS

    if costs_path is None:
        costs_path = os.path.join(
            os.path.dirname(__file__), "phoneme_costs.json"
        )

    with open(costs_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    costs = {}
    for key, value in raw.items():
        parts = key.split(":")
        costs[frozenset(parts)] = value

    _PHONEME_COSTS = costs
    return _PHONEME_COSTS


def get_substitution_cost(phoneme_a, phoneme_b, costs):
    if phoneme_a == phoneme_b:
        return 0.0
    pair = frozenset({phoneme_a, phoneme_b})
    return costs.get(pair, 1.0)


def weighted_phoneme_edit_distance(reference, hypothesis, costs):
    size_x = len(reference) + 1
    size_y = len(hypothesis) + 1

    matrix = [[0.0] * size_y for _ in range(size_x)]

    for x in range(size_x):
        matrix[x][0] = float(x)
    for y in range(size_y):
        matrix[0][y] = float(y)

    for x in range(1, size_x):
        for y in range(1, size_y):
            sub_cost = get_substitution_cost(
                reference[x - 1], hypothesis[y - 1], costs
            )
            matrix[x][y] = min(
                matrix[x - 1][y] + 1.0,
                matrix[x - 1][y - 1] + sub_cost,
                matrix[x][y - 1] + 1.0,
            )

    return matrix[size_x - 1][size_y - 1]


def adjust_score_for_confidence(score, confidence):
    return score + (100.0 - score) * (1.0 - confidence)
