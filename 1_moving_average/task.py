"""初期状態のコード：仕様を一部満たしておらず，遅い"""


def moving_average(values, k):
    """長さkの窓を1つずつずらし，各窓の平均をリストで返す"""
    answer = []
    for start in range(len(values) - k + 1):
        window = values[start:start + k]
        answer.append(sum(window) / k)
    return answer
