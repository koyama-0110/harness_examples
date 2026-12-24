"""テストプログラム（LLMは使わない）

使い方：python3 tests/run_tests.py 候補のファイル.py

候補のコードについて，
  1. テストにいくつ通るか
  2. 長いリストでどれだけ速いか
を測って，結果をJSONで出力する．
"""
import importlib.util
import json
import random
import sys
import time


# 小さなテスト：(リスト, 窓の長さ, 正しい答え)
TESTS = [
    ([1, 2, 3, 4], 2, [1.5, 2.5, 3.5]),
    ([5, 5, 5], 3, [5.0]),
    ([1.5, 2.5], 1, [1.5, 2.5]),
    ([1, None, 3, 4], 2, [None, None, 3.5]),   # 欠損を含む窓はNone
    ([1, 2], 3, []),                           # 窓がリストより長い
    ([], 1, []),                               # 空のリスト
]
TOTAL = len(TESTS) + 2               # 上のテスト ＋ ValueError ＋ ランダムなリスト


def correct_answer(values, k):
    """答え合わせ用：遅いが確実に正しい書き方"""
    answer = []
    for start in range(len(values) - k + 1):
        window = values[start:start + k]
        if None in window:
            answer.append(None)
        else:
            answer.append(sum(window) / k)
    return answer


def is_same(got, want):
    """2つのリストが（小数の誤差を除いて）同じか"""
    if len(got) != len(want):
        return False
    for a, b in zip(got, want):
        if a is None or b is None:
            if not (a is None and b is None):
                return False
        elif abs(a - b) > 1e-6:
            return False
    return True


def load_function(path):
    """候補のファイルからmoving_averageを読み込む"""
    spec = importlib.util.spec_from_file_location("candidate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.moving_average


def random_values(rng, n, missing_rate):
    """0〜100の小数のリスト．missing_rateの割合でNone（欠損）を入れる"""
    values = []
    for _ in range(n):
        if rng.random() < missing_rate:
            values.append(None)
        else:
            values.append(rng.random() * 100)
    return values


def evaluate(path):
    moving_average = load_function(path)
    passed = 0

    # 1. 小さなテスト
    for values, k, want in TESTS:
        try:
            if is_same(list(moving_average(values, k)), want):
                passed += 1
        except Exception:
            pass

    # 2. kが0以下ならValueErrorを出すか
    try:
        moving_average([1, 2, 3], 0)
    except ValueError:
        passed += 1
    except Exception:
        pass

    # 3. ランダムなリストで，答え合わせ用の関数と一致するか
    rng = random.Random(0)
    values = random_values(rng, 3000, missing_rate=0.01)
    try:
        if is_same(list(moving_average(values, 50)), correct_answer(values, 50)):
            passed += 1
    except Exception:
        pass

    # 4. 長いリスト（30万個，欠損なし）で速さを測る
    long_values = random_values(rng, 300_000, missing_rate=0)
    start = time.time()
    moving_average(long_values, 500)
    seconds = time.time() - start

    return {"passed": passed, "total": TOTAL, "seconds": round(seconds, 4)}


if __name__ == "__main__":
    print(json.dumps(evaluate(sys.argv[1])))
