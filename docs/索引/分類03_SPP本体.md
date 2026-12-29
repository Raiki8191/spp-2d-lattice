# SPP本体
[学習の入口へ](../01_ファイル一覧と役割.md)

フォルダ別に、代表的な処理と入出力を示す。「読書き例」は入力・出力の両方を含む。右端は import、型名、スクリプト名に基づく参照候補を最大4件ずつ掲載。— は特定できない場合。運用ファイルは読み物として使用し、実行状態は別途ログで確認する。


## scripts/dec17

| ファイル・言語 | 実験・用途・優先度 | 役割 / クラス / 主な処理 | 入力 → 出力・関連ファイル | 参照元 → 参照先の候補 |
|---|---|---|---|---|
| [Trial.java](../../study/code/scripts/dec17/Trial.java) Java | dec17 / 本番・関連 / 最重要 | SPPの経路を削除し、要求境界と逆順の成分を扱う / Trial、UF / simulate、UF.root、UF.add、UF.S、state | 初期辺・要求用seed → order・ends・UFの成分量 | edge25/Edge.java、edge36/Measure36.java、edge27/Volume.java、Check.java → method1/MethodOne.java、ExactFinder.java、共通/SimpleGraph.java |
