# v1.1.2 移行

1.1.2 は、`grift me` 対話端末時の 15 行ヘッドライン＋再スキャンなしの掘り下げメニュー、`grift output` の保存 UX 改善と変更粒度・既存改修率列の同期、そして `grift contribute` のオンザフライ `tep-contribution-v2` 標準化・新指標バケット追加・任意の 1 問実感ラベル（`--observation-match`）を導入するパッチリリースです。非対話（パイプ・CI・`-o`・`--yes`）の挙動および既存の `report-v2` / `person-v1` JSON スキーマ契約・`grift verify` 独立検算互換性は維持されます。

## 入れ方・アップグレード方法

```bash
uv tool install --force --refresh grift-cli
grift --version   # grift 1.1.2
```

## 定義版と contribution-v2 ダイジェストが変わります

- `DEFINITION_VERSION`: `tep-v1.1.1-2026-12-26` → `tep-v1.1.2-2026-12-29`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22`（`1.1.1` と同一）
- `contribution-v2` `transformation_spec_digest`（`change_granularity` / `rework` / `production_test_cochange` バケット追加による更新）:
  - `aggregate`: `sha256:72d2285b646c64d74d40791d8cd7b7bd019bb1e496169bb590f98d04e3f371f7`
  - `named-public`: `sha256:391e13f8ad8645e19b72c80e6492e48f42e353867f7a1d0e48e25807362e5738`
  - 受け皿リポジトリ（`Cor-Incorporated/tep-contributions`）は v0.6.0〜v1.1.1 の旧 SHA と v1.1.2 の新 SHA の双方を受理する後方互換設計です。

- `1.1.1` 以前に保存した report は、1.1.2 の `grift verify` で `CANNOT_VERIFY`（終了コード 2）になります。
- 古い report を検算するときは、記録した版の CLI を使ってください。

## 主な変更点（1.1.1 → 1.1.2）

- **`grift me` 対話端末（TTY）での 15 行ヘッドライン ＋ `[1]〜[4]` 掘り下げメニュー（`--full` 追加）**:
  - 対話端末で `grift me` を実行すると、まず約 15 行のヘッドライン要約を表示し、メモリ上の解析結果を再利用して git 再走査ゼロで `[1]` 行動特性の根拠と確認観点、`[2]` 全プロジェクト比較表の表示／保存（md/csv/json）、`[3]` 匿名統計プレビュー＆提供、`[4]` 45 行フルファクトシートへ進めます。
  - パイプ・リダイレクト・CI・`-o`・`--yes`・`--full`・`--detail`・JSON 出力では従来どおり 45 行フルファクトシートをそのまま出力します。
- **`grift output` の UX 改善と粒度・改修率列の同期**:
  - 同意・開示プロンプトのコマンド名を `grift output` に統一しました。
  - `--save` フラグを追加し、`-o` 未指定でも定型ファイル名（`grift-projects.md` / `grift-projects.csv` 等）へ保存できます。保存時は絶対パスとサイズを stderr へ明示し、画面表示のみのときは未保存である旨を案内します。
  - 比較表（Markdown）に「変更粒度（中央値・IQR）」「既存改修 / 新規追加」列を追加し、CSV に 9 列（行数/ファイル数の中央値・IQR、既存改修・新規追加の件数と割合）を同期しました（母数 20 未満は ADR-0007 準拠で率・中央値を抑制）。
- **`grift contribute` の v2 標準化・新指標バケット・1 問実感ラベル**:
  - `.grift/report.json` が無い単一リポジトリでも `--dry-run` の有無にかかわらずオンザフライで `report-v2` 解析を行い、`tep-contribution-v2`（`aggregate`）ペイロードを生成します（`.grift/` は自動作成しません）。明示的な `report-v1` ファイル指定の後方互換も維持します。
  - 複数リポジトリの親フォルダでは、対話 TTY でリポジトリ番号選択が可能になり、非 TTY では終了コード 2 と具体コマンド例を表示します。
  - `change_granularity`・`rework`・`production_test_cochange` 等の新指標をバケット匿名化して提出対象へ含め、任意 1 問の `--observation-match`（`matches_practice` / `partial_mismatch` / `team_workflow_driven`）に対応しました。

## 固定revisionと公開Forge証跡

GitHub・GitLabの公開履歴を取得する `--fetch-public` はprovider-neutral形式で記録します。PARTIAL（exit 3）の場合は `--resume-public-evidence` で再開し、保存済み証拠を `--public-evidence` で検証します。CIで `fetch-depth: 1` の場合、計測できる履歴は取得済みの範囲です。出力に `history_incomplete` があれば、全履歴を取り直して比較してください。

## contribution-v2

report-v1に許される `--purpose` は既定の `reference-distributions` です。別用途にはreport-v2を使用します。report-v1で `outcome-linkage` を指定すると、投稿・ファイル出力の前に終了コード2を返します。contribution-v2で選べる情報量はaggregate / named-public / masked / raw、送付先はlocal / controlled / public-prです。共有前に `--dry-run` 等で出力を確認してください。

## attest / portfolio

`grift attest` の署名方式は `ssh|cosign` です。受領時はsignature・report hash・repository recomputationの結果を個別に確認します。`grift portfolio` はeligibleとincludedの件数を表示し、個人のemail/handleによるscoreやrankを作りません。`library_context`、`outcome`、`align --team` の利用条件は[使い方](usage.md)を参照してください。
