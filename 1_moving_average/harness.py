"""ハーネス：エージェントを呼び出して，コードを改良するループを回す

使い方：このフォルダで  python3 harness.py

  課題と仕様   CLAUDE.md            全員に毎回渡す（変えない）
  各役の指示   .claude/agents/*.md
  テスト       tests/run_tests.py   エージェントは使わない
  共有知識     PROGRESS.md          aggregatorが毎ループ「書き直す」
  最終成果物   best.py              より良い案が出るたびに上書きする
  各ループの記録   runs/round1/ など    人が後から見る用．エージェントには渡さない
"""
import json
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

GROUPS = ["generator-a", "generator-b"]   # 観点の違う2グループ
PER_GROUP = 5                             # 1グループの人数
ROUNDS = 10                               # ループの最大回数


# ---------- エージェントを呼ぶ（汎用） ----------

def call_agent(agent: str, instruction: str) -> str:
    """エージェントを1体呼び出し，返事の文章を受け取る．

    シェルで次のコマンドを打つのと同じ．指示文は標準入力で渡す．
      --agent                      .claude/agents/<agent>.mdの役になる
      --append-system-prompt-file  全員共通の課題と仕様（CLAUDE.md）を渡す
      --tools ""                   コマンド実行やファイル操作をさせない（文章で答えるだけ）
    """
    command = f'claude -p --agent {agent} --append-system-prompt-file CLAUDE.md --model haiku --tools ""'
    result = subprocess.run(command, shell=True, input=instruction, capture_output=True, text=True)
    return result.stdout.strip()


def run_in_parallel(function, proposals: list) -> None:
    """proposalsのそれぞれにfunctionを同時に実行する（10体を同時に呼ぶ）"""
    with ThreadPoolExecutor(max_workers=len(proposals)) as pool:
        list(pool.map(function, proposals))


# ---------- 役ごとの関数（中ではcall_agentを呼ぶだけ） ----------

def ask_generator(proposal: dict) -> None:
    """1. generator：方針とコードを書かせる"""
    # proposalは1体分の案をまとめた辞書（指示文・方針・コード・テスト結果・指摘が入る）
    reply = call_agent(proposal["group"], proposal["instruction"])
    # replyは返事の文章（文字列）．例："方針：累積和で…\n```python …```"
    plan, code = split_reply(reply)   # 返事を方針と，実装したコードに分ける
    proposal["plan"] = plan           # 方針：どんな工夫をしたかの1文（aggregatorが読む）
    proposal["code"] = code           # コード：書いたmoving_average関数（テストにかける）


def test_proposal(proposal: dict) -> None:
    """2. テスト：コードをファイルに書き，tests/run_tests.pyでテストと時間を測る（エージェントは使わない）"""
    write(proposal["file"], proposal["code"])
    proposal["result"] = run_tests(proposal["file"])


def ask_evaluator(proposal: dict) -> None:
    """3. evaluator：テストでは見えない問題を指摘させる"""
    request = "## テスト結果\n" + describe(proposal["result"]) + "\n\n"
    request += "## コード\n" + proposal["code"]
    proposal["review"] = call_agent("evaluator", request)


def ask_aggregator(progress: str, proposals: list) -> str:
    """4. aggregator：このループの結果を踏まえてPROGRESS.mdを書き直させる"""
    request = "## 現在のPROGRESS.md\n" + progress + "\n\n"
    request += "## このループの全員の結果\n" + format_results(proposals)
    new_progress = call_agent("aggregator", request)
    write("PROGRESS.md", new_progress)
    return new_progress


def pick_best(best: dict, proposals: list) -> tuple:
    """最良を選ぶ（プログラムが測った数値で比べる）．更新されたらbest.pyに上書きする"""
    improved = False
    for proposal in proposals:
        if is_better(proposal["result"], best["result"]):
            best = proposal
            improved = True
    if improved:
        write("best.py", best["code"])
    return best, improved


# ---------- テストの補助 ----------

def run_tests(file: str) -> dict:
    """tests/run_tests.pyでテストし，結果を受け取る．60秒で打ち切り

    返すもの：{"passed": 通ったテストの数, "total": テストの数, "seconds": かかった秒数}
    """
    command = f"python3 tests/run_tests.py {file}"
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
        return json.loads(result.stdout)
    except Exception:
        return {"passed": 0, "total": 8, "seconds": 999}   # エラーや時間切れ


def is_better(a: dict, b: dict) -> bool:
    """テストに多く通った方を，同じなら速い方を良いとする"""
    if a["passed"] != b["passed"]:
        return a["passed"] > b["passed"]
    return a["seconds"] < b["seconds"]


# ---------- 文章を組み立てる・取り出す ----------

def describe(result: dict) -> str:
    return f"テスト {result['passed']}/{result['total']}，{result['seconds']}秒"


def make_proposals(r: int, best: dict, progress: str) -> list:
    """このループの10体分の「案」（辞書）を用意する．中身はまだ名前・保存先・指示文だけ

    PROGRESS.mdとbest.pyは，ここで指示文に貼り付けてgeneratorに渡す
    （CLAUDE.mdはcall_agentの --append-system-prompt-fileで渡している）
    """
    proposals = []
    for group in GROUPS:
        for number in range(1, PER_GROUP + 1):
            instruction = f"あなたは {group} の {number} 番です．\n\n"
            instruction += "## 現在の最良のコード（best.py，" + describe(best["result"]) + "）\n"
            instruction += best["code"] + "\n\n"                                # ← best.pyを指示文に貼る
            instruction += "## 共有知識（PROGRESS.md）\n" + progress             # ← PROGRESS.mdを指示文に貼る
            name = f"{group}-{number}"
            proposals.append({"group": group, "name": name,
                               "file": f"runs/round{r}/{name}.py", "instruction": instruction})
    return proposals


def split_reply(reply: str) -> tuple:
    """generatorの返事を「方針」と「コード」に分ける"""
    plan = re.search(r"方針[:：](.*)", reply)
    code = re.search(r"```python\n(.*?)```", reply, re.DOTALL)
    if plan:
        plan = plan.group(1).strip()
    else:
        plan = "（方針なし）"
    if code:
        code = code.group(1)
    else:
        code = ""
    return plan, code


def format_results(proposals: list) -> str:
    """全員の方針・テスト結果・指摘を，1人ずつ箇条書きにする"""
    text = ""
    for proposal in proposals:
        text += f"- {proposal['name']}：{proposal['plan']}\n"
        text += f"  結果：{describe(proposal['result'])}\n"
        text += f"  指摘：{proposal['review']}\n"
    return text


# ---------- ファイル ----------

def read(path) -> str:
    return Path(path).read_text(encoding="utf-8")


def write(path, text: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8")


def save_round_log(r: int, proposals: list, progress: str, best: dict) -> None:
    """人が後から見る記録を残す（エージェントには渡さない）"""
    write(f"runs/round{r}/results.md", format_results(proposals))
    write(f"runs/round{r}/PROGRESS.md", progress)
    print(f"{r}ループ目：最良は", describe(best["result"]))


# ---------- 本体 ----------

def main():
    # 初期状態のコードを，最初のbest.pyとする
    shutil.copy("task.py", "best.py")
    best = {"code": read("best.py"), "result": run_tests("best.py")}
    progress = "（まだありません）"
    write("PROGRESS.md", progress)
    print("初期状態：", describe(best["result"]))

    for r in range(1, ROUNDS + 1):   # r：何ループ目か
        proposals = make_proposals(r, best, progress)   # 10体分の指示文（best.pyとPROGRESS.mdを貼る）

        run_in_parallel(ask_generator, proposals)        # 1. generator 10体を同時に呼ぶ
        for proposal in proposals:                      # 2. テストする（プログラム，1つずつ）
            test_proposal(proposal)
        run_in_parallel(ask_evaluator, proposals)        # 3. evaluator 10体を同時に呼ぶ

        best, improved = pick_best(best, proposals)      # 最良を選ぶ（プログラム）
        progress = ask_aggregator(progress, proposals)   # 4. aggregatorを呼ぶ

        save_round_log(r, proposals, progress, best)     # 記録を残す（人が見る用）
        if not improved:                                  # 伸びなくなったら止める
            print("最良が更新されなかったので終了します")
            break

    print("最終成果物：best.py（" + describe(best["result"]) + "）")


if __name__ == "__main__":
    main()
