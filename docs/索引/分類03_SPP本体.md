# SPP本体
[学習の入口へ](../01_ファイル一覧と役割.md)

同じ実験のファイルをまとめた。分類は主な読みどころで、入力・出力は工程の単位。関連名はコード中のファイル名の例で、読み込み側も含む。参照は import、型名、スクリプト名の静的な候補を最大4件示す。— はこの範囲で特定できない場合。実行されたことの証明には使わない。


## scripts/dec17

| ファイル・言語 | 実験・用途・優先度 | 役割 / クラス / 主な処理 | 入力 → 出力・関連ファイル | 参照元 → 参照先の候補 |
|---|---|---|---|---|
| [Trial.java](../../study/code/scripts/dec17/Trial.java) Java | dec17 / 本番・関連 / 最重要 | 削除順・要求境界・逆順UF / Trial、UF / simulate、UF.root、UF.add、UF.S、observe | グラフと乱数 → 経路の削除順と要求境界 / 関連 stats.csv、graph.bin、paths.bin | Audit.java、Check.java、Check27.java、Check38.java → ExactFinder.java、MethodOne.java、SimpleGraph.java |
