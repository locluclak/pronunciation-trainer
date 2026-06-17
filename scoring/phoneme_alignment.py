
from dataclasses import dataclass
from typing import List

from scoring.weighted_distance import get_substitution_cost


@dataclass
class PhonemeOp:
    op: str
    ref: str
    hyp: str
    cost: float


def compute_alignment_path(reference, hypothesis, costs) -> List[PhonemeOp]:
    n = len(reference)
    m = len(hypothesis)

    matrix = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        matrix[i][0] = float(i)
    for j in range(m + 1):
        matrix[0][j] = float(j)

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            sub_cost = get_substitution_cost(reference[i - 1], hypothesis[j - 1], costs)
            matrix[i][j] = min(
                matrix[i - 1][j] + 1.0,
                matrix[i - 1][j - 1] + sub_cost,
                matrix[i][j - 1] + 1.0,
            )

    ops = []
    i, j = n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0:
            sub_cost = get_substitution_cost(reference[i - 1], hypothesis[j - 1], costs)
            current = matrix[i][j]
            diag = matrix[i - 1][j - 1]
            up = matrix[i - 1][j]
            left = matrix[i][j - 1]

            if current == diag + sub_cost:
                if sub_cost == 0.0:
                    ops.append(PhonemeOp("match", reference[i - 1], hypothesis[j - 1], 0.0))
                else:
                    ops.append(PhonemeOp("substitute", reference[i - 1], hypothesis[j - 1], sub_cost))
                i -= 1
                j -= 1
            elif current == up + 1.0:
                ops.append(PhonemeOp("delete", reference[i - 1], "", 1.0))
                i -= 1
            else:
                ops.append(PhonemeOp("insert", "", hypothesis[j - 1], 1.0))
                j -= 1
        elif i > 0:
            ops.append(PhonemeOp("delete", reference[i - 1], "", 1.0))
            i -= 1
        else:
            ops.append(PhonemeOp("insert", "", hypothesis[j - 1], 1.0))
            j -= 1

    ops.reverse()
    return ops
