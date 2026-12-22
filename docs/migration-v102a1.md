# v1.0.2a1 移行

1.0.2a1 は 1.0.0 系のプレリリース版です。AI 要約のように誤読されやすい推量文章体を廃止して構造化ファクトシート形式（検査表スタイル）へ刷新し、`--anonymize` および `--disclosure-level` の JSON 連動、`grift contribute --dry-run`、`change_granularity` 基礎統計、Blind Pilot 予備調査用 `--feedback-sheet` を追加しました。

## 入れ方

pre-release なので、版を指定してインストールします。

```bash
uv tool install grift-cli==1.0.2a1
# または
pip install --pre grift-cli
```

## 定義版が変わります

`DEFINITION_VERSION` を `tep-v1.0.0a1-2026-12-06` から `tep-v1.0.2a1-2026-12-22` に上げました。

- 1.0.0a1 までに保存した report は、1.0.2a1 の `grift verify` で `CANNOT_VERIFY`（終了コード 2）になります。
- 古い report を検算するときは、記録した版の CLI を使ってください。
- `report-v2` には `change_granularity`、`provenance.anonymized`、および `actor_directory.actors[*].display_status = "anonymized"` が追加されました。

## 新しいこと

- **構造化ファクトシート形式（「脱・AI文体」）**: 見られる傾向（5種）・推定される特性仮説（10種）・横断仮説（3種）を `[複合観測]` / `[単一観測]` / `[横断観測]` ラベル＋根拠・統計確度（`n<100` / `n>=100`）・判定条件・確認観点の検査表スタイルへ統一しました。「〜型」のような人物分類ラベルは使いません（ADR-0002 / ADR-0007 / ADR-0008）。
- **`grift me` テーブルの誤読防止**: 「テスト併修（同一コミット）」と「単独テスト変更（`test_only` 件数）」を並記し、母数 20 未満は率を出さず件数のみ表示します。`linear` / `squash_on_forge` 履歴を含む場合は定型注記を出します。
- **`--anonymize` と `--disclosure-level` の JSON 連動**: `repo` / `actor` / `me` に `--anonymize` を追加しました。Markdown・JSON 双方でリポジトリ名・remote URL・ローカルパス・実作者名（`display_name`）を SHA-256 ダイジェスト順の決定論的連番 ID（`repo-01`, `actor-01` 等）に置換し、公開主要パッケージ表以外の依存パッケージ名をマスクして `masked_unlisted_count` に件数のみ記録します。`--disclosure-level minimal|standard` 指定時は JSON からも非開示観測を `not_observed`（`withheld_by_disclosure_level`）へ置換し、`grift verify` は記録された条件で再計算します。
- **`grift contribute --dry-run`**: ファイル書き出し・送信を行わずに提出ペイロード全文と 5 項目の機密非含有チェックリスト（コード本文・ファイルパス・生メール・実リポジトリ名・実作者名）をターミナル表示します。
- **基礎統計 `change_granularity`**: 既存の `git log --numstat` / `--name-status` の範囲内で、変更行数・変更ファイル数の中央値と IQR（inclusive R-7 定義、母数 20 未満は非表示）および新規ファイル追加・既存ファイル改修・混在コミット件数（`file_change_mode`）を出力します。
- **Blind Pilot 予備調査用 `--feedback-sheet`**: `grift me --feedback-sheet` で Markdown 末尾に各観測結果への自己評価チェックボックスと自由記述欄を付加します（JSON 非出力・`grift verify` 非影響）。

## 固定revisionと公開Forge証跡

GitHub・GitLabの公開履歴を取得する `--fetch-public` はprovider-neutral形式で記録します。PARTIAL（exit 3）の場合は `--resume-public-evidence` で再開し、保存済み証拠を `--public-evidence` で検証します。CIで `fetch-depth: 1` の場合、計測できる履歴は取得済みの範囲です。出力に `history_incomplete` があれば、全履歴を取り直して比較してください。

## contribution-v2

report-v1に許される `--purpose` は既定の `reference-distributions` です。別用途にはreport-v2を使用します。report-v1で `outcome-linkage` を指定すると、投稿・ファイル出力の前に終了コード2を返します。contribution-v2で選べる情報量はaggregate / named-public / masked / raw、送付先はlocal / controlled / public-prです。共有前に `--dry-run` 等で出力を確認してください。

## attest / portfolio

`grift attest` の署名方式は `ssh|cosign` です。受領時はsignature・report hash・repository recomputationの結果を個別に確認します。`grift portfolio` はeligibleとincludedの件数を表示し、個人のemail/handleによるscoreやrankを作りません。`library_context`、`outcome`、`align --team` の利用条件は[使い方](usage.md)を参照してください。
