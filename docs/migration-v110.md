# v1.1.0 移行

1.1.0 は、`grift me` を数十〜百件規模の実ワークスペースで実行した際の端末出力肥大化（数千行化）を解消し、日常の 1 画面サマリ確認と表・CSV・詳細書き出しの役割を分離する UX 刷新リリースです。既存の `person-v1` / `report-v2` JSON スキーマ契約および `grift verify` 独立検算互換性は完全に維持されます。

## 入れ方・アップグレード方法

```bash
uv tool install --force --refresh grift-cli
grift --version   # grift 1.1.0
```

## 定義版が変わります

- `DEFINITION_VERSION`: `tep-v1.0.3-2026-12-25` → `tep-v1.1.0-2026-12-26`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22`（`1.0.3` と同一）

- `1.0.3` 以前に保存した report は、1.1.0 の `grift verify` で `CANNOT_VERIFY`（終了コード 2）になります。
- 古い report を検算するときは、記録した版の CLI を使ってください。

## 主な変更点（1.0.3 → 1.1.0）

- **`grift me` 既定出力を 1 画面（40〜70 行目安）のコンパクトサマリへ刷新**:
  - ヘッダー・横断観測（複合/横断・合算テスト併修・主要作業領域トップ 3）・主要プロジェクト上位 5 件抜粋（残りと 20 件未満の小規模リポは 1〜2 行に集約）・最小限の注意書き・次ステップ案内（`grift output` / `grift contribute --dry-run`）に整理しました。
  - プロジェクト別の詳細セクションを出したい場合は `grift me --detail` または `grift output --style detail` を使ってください。
- **`grift output` サブコマンドを新設**:
  - 全プロジェクト比較表（既定 `--style table`）、コンパクトサマリ（`--style summary`）、ボイラープレートを全体で 1 回に集約した詳細レポート（`--style detail`、20 件未満は既定で「小規模プロジェクト一覧表」に集約し `--include-small-details` で個別展開）を出力できます。
  - `--format {markdown,csv,json}`、`-o / --out <FILE_OR_DIR>`、および保存済み `person-v1` / `report-v2` JSON からの再整形（`--from <FILE>`）に対応します。
- **対象選択・除外・worktree 制御の整理**:
  - `-x / --exclude <PATTERN>` が複数回指定・カンマ区切り glob（例: `-x "work*,*-archived,.github"`）と従来のパス指定の両方に対応し、走査ルート直下の `.griftignore` も自動読み込みします。
  - 親ディレクトリ走査時、linked git worktree（`.git` がファイルのものや `.worktrees` 配下）を既定で自動除外し、`--include-worktrees` 指定時のみ含めるよう変更しました。
  - `--min-commits <N>` で本人コミット数未満のリポジトリを除外できます。
- **浅い clone 時の `## TEP 証拠レポート` 噴出バグを修正**:
  - 浅い clone（shallow history）が混ざった場合でも内部詳細レポート（英語警告等約 120 行）を噴出せず、1 行注記（`git fetch --unshallow` 案内）のみを表示します。
- **作業領域要約で `other`（未分類ファイル）を主語にしない改善**:
  - `other` が最多でも実質的な作業領域（文書・サーバー側の処理・画面など 1 件以上の最大区分）を主語にし、未分類ファイルが多い旨は補足文（`なお、分類規則外のファイルを含む変更が N 件あります。`）として添えます。
- **`--feedback-sheet` の 15 項目上限キャップと既定 OFF 化**:
  - `grift me` 既定では 1 画面維持のためフィードバックシートを付けず、`--feedback-sheet` 指定時に「横断傾向・仮説 ＋ コミット数上位 3 プロジェクトの主要観測 ＋ 全般所感」の最大 15 項目へ自動キャップします（全件展開は `--feedback-all`）。
- **`grift help` サブコマンドと `grift contribute --dry-run` 導線の強化**:
  - `grift help [COMMAND]` を追加し、`grift me --help` / `grift output --help` を Examples 先頭＋4 グループ（対象選択・除外 / 本人・期間 / プライバシー・開示 / 出力形式）へ整理しました。
  - `grift contribute <repo> --dry-run` で `.grift/report.json` 未作成でもディスク無副作用で送信内容を確認でき、親フォルダでの誤実行や `person-v1` 指定時にも具体的な次コマンド例を案内します。

## 固定revisionと公開Forge証跡

GitHub・GitLabの公開履歴を取得する `--fetch-public` はprovider-neutral形式で記録します。PARTIAL（exit 3）の場合は `--resume-public-evidence` で再開し、保存済み証拠を `--public-evidence` で検証します。CIで `fetch-depth: 1` の場合、計測できる履歴は取得済みの範囲です。出力に `history_incomplete` があれば、全履歴を取り直して比較してください。

## contribution-v2

report-v1に許される `--purpose` は既定の `reference-distributions` です。別用途にはreport-v2を使用します。report-v1で `outcome-linkage` を指定すると、投稿・ファイル出力の前に終了コード2を返します。contribution-v2で選べる情報量はaggregate / named-public / masked / raw、送付先はlocal / controlled / public-prです。共有前に `--dry-run` 等で出力を確認してください。

## attest / portfolio

`grift attest` の署名方式は `ssh|cosign` です。受領時はsignature・report hash・repository recomputationの結果を個別に確認します。`grift portfolio` はeligibleとincludedの件数を表示し、個人のemail/handleによるscoreやrankを作りません。`library_context`、`outcome`、`align --team` の利用条件は[使い方](usage.md)を参照してください。
