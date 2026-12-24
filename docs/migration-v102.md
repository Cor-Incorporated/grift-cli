# v1.0.2 移行

1.0.2 は 1.0 系初の安定版正式リリースです。`1.0.0a1` / `1.0.2a1` / `1.0.2a2` で段階的に整備した全機能・修正に加え、`grift me` の親フォルダ自動横断探索・`--single`（`-s`）・フィードバックシート既定有効化を取り込んでいます。

## 入れ方・アップグレード方法

安定版として公開されるため、版指定なしでインストールできます。

```bash
uv tool install grift-cli
# または
pipx install grift-cli
# または仮想環境内で
pip install grift-cli
```

- **旧版（`0.9.x` や `1.0.0a1` / `1.0.2a1` / `1.0.2a2` のように版をピン固定して入れた環境）から更新するとき**は、ピン固定やキャッシュを確実に上書きするため次を実行してください:
  ```bash
  uv tool install --force --refresh grift-cli
  grift --version   # grift 1.0.2
  ```

## 定義版が変わります

- `DEFINITION_VERSION`: `tep-v1.0.2a2-2026-12-22` → `tep-v1.0.2-2026-12-24`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22`（`1.0.2a2` と同一）

- `1.0.2a2` 以前に保存した report は、1.0.2 の `grift verify` で `CANNOT_VERIFY`（終了コード 2）になります。
- 古い report を検算するときは、記録した版の CLI を使ってください。

## 主な変更点（1.0.2a2 → 1.0.2）

- **`grift me` の親フォルダ自動横断探索**: `~/Developer` のように複数リポジトリや worktree をまとめた親フォルダ（そのフォルダ自体に `.git` が無くても可）で `grift me` または `grift me ~/Developer` を実行すると、配下の git 作業木を自動で再帰探索し、あなたのコミットがある履歴をまとめて横断分析します。従来の `--all` フラグも互換維持されます。
- **リポジトリのサブディレクトリ実行対応**: `repo/src` のようなサブディレクトリで `grift me` を実行した場合でも、`git rev-parse --show-toplevel` でリポジトリルートを解決して動作します。
- **単一リポジトリ固定オプション `--single`（`-s`）の追加**: 特定のリポジトリ 1 つだけに絞って実行したい場合は `grift me --single` を使用します（非 git フォルダや複数パス指定時は終了コード 2 で拒否）。
- **同一履歴でのメイン作業木優先**: worktree とメイン作業木が共存するフォルダを探索する際、同一ルートコミットの代表として linked worktree（`.git` がファイルまたは `.worktrees` 配下）よりメイン作業木を優先します。
- **ローカル `user.email` フォールバック**: 親フォルダ自動探索時にグローバル `git config user.email` が空であっても、発見した配下リポジトリのローカル `user.email` を収集して本人候補に用います。
- **フィードバックシート（自己評価チェックリスト）の既定有効化**: `grift me` の Markdown 出力末尾に既定で自己評価チェックリストを付加します。省略したい場合は `--no-feedback-sheet` を指定してください（従来の `--feedback-sheet` も互換維持。JSON 出力および `grift verify` には影響しません）。

## 0.9.6 から直接移行する方へ

1.0.2 には 1.0.0a1〜1.0.2a2 の変更がすべて含まれています。

- `grift me` による本人向け 1 枚（横軸＋縦軸テーブル＋複合観測「見られる傾向」＋単一観測仮説＋自己評価チェックリスト）
- 構造化ファクトシート（「〜型」表記・推量文体の廃止、`[複合観測]`/`[単一観測]`/`[横断観測]` 形式）
- `--anonymize`（匿名化出力＋`grift verify` 検算対応）・`--disclosure-level` の JSON 連動・`change_granularity`（行数/ファイル数の中央値・IQR）・`grift contribute --dry-run`
- `production_test_cochange`（本番コード変更分母の同一コミットテスト併修率）への定義統一
- 未信頼リポジトリの `git config` コマンド実行防止（`READ_ONLY_GIT_CONFIG`）

## 固定revisionと公開Forge証跡

GitHub・GitLabの公開履歴を取得する `--fetch-public` はprovider-neutral形式で記録します。PARTIAL（exit 3）の場合は `--resume-public-evidence` で再開し、保存済み証拠を `--public-evidence` で検証します。CIで `fetch-depth: 1` の場合、計測できる履歴は取得済みの範囲です。出力に `history_incomplete` があれば、全履歴を取り直して比較してください。

## contribution-v2

report-v1に許される `--purpose` は既定の `reference-distributions` です。別用途にはreport-v2を使用します。report-v1で `outcome-linkage` を指定すると、投稿・ファイル出力の前に終了コード2を返します。contribution-v2で選べる情報量はaggregate / named-public / masked / raw、送付先はlocal / controlled / public-prです。共有前に `--dry-run` 等で出力を確認してください。

## attest / portfolio

`grift attest` の署名方式は `ssh|cosign` です。受領時はsignature・report hash・repository recomputationの結果を個別に確認します。`grift portfolio` はeligibleとincludedの件数を表示し、個人のemail/handleによるscoreやrankを作りません。`library_context`、`outcome`、`align --team` の利用条件は[使い方](usage.md)を参照してください。
