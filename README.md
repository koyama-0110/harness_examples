# 実行方法

Claude Codeにログインした環境で，フォルダに入って`python3 harness.py`を実行する．

## 1_moving_averageの構成

```
1_moving_average/
├── CLAUDE.md              # 課題・仕様・共通ルール（全員に毎回渡す）
├── .claude/agents/
│   ├── generator-a.md     # グループA：アルゴリズム（計算の手順）に着目するよう指示
│   ├── generator-b.md     # グループB：ライブラリ（numpyなど）で工夫するよう指示
│   ├── evaluator.md       # テストで見えない問題を指摘するよう指示
│   └── aggregator.md      # このループの結果を要約してPROGRESS.mdに書くよう指示
├── tests/run_tests.py     # テストプログラム（LLMは使わない）
├── task.py                # 初期状態のコード
├── harness.py             # ループ本体
└── sample_output/         # 終了条件を外して10ループ回した記録（Claude Haiku）
    ├── PROGRESS.md        #   共有知識（毎ループ書き直される）
    ├── best.py            #   最終成果物
    └── runs/round1/ …     #   各ループの全記録（人が見る用）
```

実行すると，このフォルダに`PROGRESS.md`，`best.py`，`runs/`ができる．