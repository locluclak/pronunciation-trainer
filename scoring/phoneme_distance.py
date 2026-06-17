def phoneme_edit_distance(reference: list, hypothesis: list) -> int:
    size_x = len(reference) + 1
    size_y = len(hypothesis) + 1

    matrix = [[0] * size_y for _ in range(size_x)]

    for x in range(size_x):
        matrix[x][0] = x
    for y in range(size_y):
        matrix[0][y] = y

    for x in range(1, size_x):
        for y in range(1, size_y):
            if reference[x - 1] == hypothesis[y - 1]:
                matrix[x][y] = min(
                    matrix[x - 1][y] + 1,
                    matrix[x - 1][y - 1],
                    matrix[x][y - 1] + 1
                )
            else:
                matrix[x][y] = min(
                    matrix[x - 1][y] + 1,
                    matrix[x - 1][y - 1] + 1,
                    matrix[x][y - 1] + 1
                )

    return matrix[size_x - 1][size_y - 1]


def word_pronunciation_score(reference: list, hypothesis: list) -> dict:
    if len(reference) == 0:
        return {"distance": 0, "score": 100.0}

    distance = phoneme_edit_distance(reference, hypothesis)
    score = max(0.0, (len(reference) - distance) / len(reference) * 100)

    return {"distance": distance, "score": score}
