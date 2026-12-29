# Changelog

形式は [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/)。バージョンは SemVer。

タグ・PyPI・リポ public 化は本ファイルの記載対象外（人間ゲート）。

## [1.1.2] — 2026-12-29

1.1.2（パッチリリース）。`grift me` 対話端末（TTY）時の「約 15 行ヘッドライン要約＋git 再走査ゼロの `[1]〜[4]` 掘り下げメニュー（`--full` で従来フル出力）」、`grift output` の UX 改善（コマンド名表示統一・`--save`・保存先絶対パス＆サイズ通知・比較表＆CSV への変更粒度／既存改修率列の同期）、および `grift contribute` のオンザフライ `tep-contribution-v2` 標準化・新指標バケット追加（`change_granularity` / `rework` / `production_test_cochange`）・任意 1 問の `--observation-match` 納得度ラベルを実装。`DEFINITION_VERSION` を `tep-v1.1.1-2026-12-26` → `tep-v1.1.2-2026-12-29` に更新。移行は [docs/migration-v112.md](docs/migration-v112.md)（英語: `docs/en/migration-v112.md`）。

### Added

- `grift me` に `--full` オプションと対話型掘り下げメニュー（`src/tep_cli/me_menu.py`）を追加:
  - 対話端末（TTY かつ `-o` / `--full` / `--detail` / `--yes` / `--feedback-sheet` 未指定、Markdown 出力時）では約 15 行のヘッドライン要約（`render_person_headline`）に続けて `[1] 行動特性の根拠と確認観点` / `[2] 全プロジェクト比較表の表示・保存（md/csv/json）` / `[3] 匿名統計プレビュー＆提供（tep-contribution-v2）` / `[4] 45 行フルファクトシート全文` の対話メニューをメモリ上の走査結果を再利用して提供（git 再走査ゼロ、`Enter`/`q`/`EOF`/`Ctrl+C` で exit 0 終了）
  - パイプ・リダイレクト・CI・`--full`・`--yes`・`-o`・JSON 出力時は従来どおり 45 行フルファクトシートをそのまま出力（非対話互換性を 100% 維持）
- `grift output` に `--save` フラグを追加（`-o` 未指定時に `grift-projects.md` / `grift-summary.md` / `grift-detail.md` / `grift-projects.csv` / `grift-output/` へ定型保存）。保存時は stderr に絶対パスと人間可読サイズ（`✔ ファイルに保存しました: ...`）を表示し、stdout 表示のみのときは未保存の旨と `--save` / `-o` 案内を出力
- `grift contribute` に `--observation-match {matches_practice,partial_mismatch,team_workflow_driven}` オプションと対話 TTY 時の任意 1 問プロンプトを追加（匿名集計 `aggregate` / `named-public` ペイロードへ格納可能、判断語彙非使用）

### Changed

- `grift output` 実行時の開示・同意プロンプト文言を `grift output は、〜` へ統一（`grift me` ハードコードを解消）
- `grift output --style table`（Markdown 比較表）に「変更粒度（中央値・IQR）」「既存改修 / 新規追加」の 2 列を追加し、`--format csv` に 9 列（`lines_median`, `lines_iqr`, `files_median`, `files_iqr`, `file_mode_denominator`, `modify_existing_commits`, `modify_existing_pct`, `new_file_commits`, `new_file_pct`）を追加（母数 20 未満は ADR-0007 に従い `n<20` / 空欄で率・中央値を抑制）
- `grift contribute` の `tep-contribution-v2` 変換仕様（`src/tep_core/contribution_v2.py` / `src/tep_core/schemas/v060-contracts.schema.json`）を拡張:
  - `.grift/report.json` が未作成の単一リポジトリでも `--dry-run` の有無にかかわらずオンザフライで `report-v2` を解析し `tep-contribution-v2` を生成（明示的な `report-v1` ファイル指定の後方互換は維持）
  - 複数リポジトリを含む親フォルダ指定時は、対話 TTY なら最大 10 件の番号選択プロンプトを表示、非 TTY では exit 2 と具体コマンド例を案内
  - `change_granularity`（`lines_changed` / `files_changed` / `file_change_mode`）、`rework`（`corrective_rework_rate` / `path_retouch_rate` / `revert_rate` / `line_rework`）、`verification_profile.production_test_cochange` 等の新指標バケットを `aggregate` / `named-public` に取り込み（`transformation_spec_digest` 更新、`Cor-Incorporated/tep-contributions` 側で旧新両 SHA を後方互換受理）
- `README.en.md`（PyPI パッケージ説明文）および `README.md` を v1.1.2 仕様へ同期

### Unchanged Contracts (from 0.6.0–1.1.1)

- provider-neutral Forge証跡（GitHub/GitLab/self-managed、PARTIAL/resume 対応）、attest / portfolio、暗黙 PyPI update check なし、LLM 不使用・完全決定論的計測、`report-v2` / `person-v1` JSON スキーマ契約・`grift verify` 独立検算互換性、禁止語彙ゲート（比較語・類型語・規範語 0 件）、公開規範 URL 契約は引き続き維持

## [1.1.1] — 2026-12-26

1.1.1（パッチリリース）。`grift me` 既定出力の 1 画面（40〜60 行）を「1 枚で読んで納得・共有できる高密度ファクトシート」へ磨き上げ、同一履歴の代表作業木選定、多数リポジトリ走査時のログノイズ削減、正確な集計ファネル（bot 誤認防止）、公開規範 URL 化を実装。`DEFINITION_VERSION` を `tep-v1.1.0-2026-12-26` → `tep-v1.1.1-2026-12-26` に更新。移行は [docs/migration-v111.md](docs/migration-v111.md)（英語: `docs/en/migration-v111.md`）。

### Added

- `grift me` / `grift output` に `--verbose` オプションを追加（多数リポジトリ走査時の同意前リスト全件展開・重複履歴統合ログ全件出力・行単位進捗表示）
- ヘッダー直下に「集計内訳（データ衛生・除外ファネル）」を追加（`src/tep_core/timeline.py`, `src/tep_cli/me_cmd.py`, `src/tep_core/person.py`, `src/tep_core/person_render.py`）:
  - 検出総コミット数 → 本人実変更数と、1 件以上該当した除外区分（`merge` / `生成物・vendor` / `fork・テンプレート由来` / `bot` / `リポ間重複差分` / `期間外` / `ファイル変更なし等` / `浅い clone 対象外`）のみを厳密な恒等式で表示（未該当の区分は表示せず、`bot` 誤認を防止）
- `src/tep_core/trait_hypotheses.py` に構造化抽出ヘルパー `extract_hypotheses()` / `extract_timeline_hypotheses()` を追加し、単一リポジトリ実行時でもサマリ本体と同一母数で `[単一観測]` の根拠・統計確度・判定基準を 1 枚サマリへ直接表示
- `src/tep_core/usage_terms.py` に公開規範定数 `NORMS_URL = "https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/norms.md"` を定義し、CLI 出力・ヘルプ・`usage_terms.norms_ref` のローカル未解決パス表記を統一

### Changed

- `grift me` 既定サマリを 4 セクション・40〜60 行目安の高密度ファクトシートへ刷新（`src/tep_core/person_render.py`）:
  - **1. 開発実績・スタイルの要約**: 主力言語・主要作業領域 3 区分、プール集計の同一コミットテスト併修率＋単独テスト件数、公開検証データ参考値（repo 単位・`v2026.11`・117 件中計測対象 68 件: 全体中央値 14%・四分位範囲 5〜28% / 検証文化のある公開 OSS 群 A 群 n=18 中央値 24%）、重複差分除外後の対象コミット全体のプール集計による変更粒度（行数・ファイル数中央値と IQR）・既存改修率・新規追加率・21日内fix更新率・再編集（磨き直し）率
  - **2. 条件合致した行動特性（固定閾値による機械抽出）**: 最大 6 件 × 2 行で根拠（分子/分母・%）・統計確度・直近 1 年 / 過去期間・固定閾値を併記（`[横断観測] 単一プロジェクトへの長期継続関与` は複数該当時に該当件数と最長プロジェクトを併記）
  - **3. 主要プロジェクト一覧**: 7 列コンパクト表（`リポジトリ | 言語 | 実変更(期間) | 主要領域(2区分) | テスト併修(+単独) | 粒度中央値 / 既存改修 | 履歴構造`）へ横幅圧縮
  - **4. 面談・自己振り返りでの確認観点**: 発火した行動特性に対応する確認観点を重複排除し 2〜3 点表示
- 多数リポジトリ走査時の同意前リスト（10 件超は件数降順の先頭 5 件＋要約）および進捗表示（TTY かつ非 `--verbose` 時は 1 行上書き更新）を整理し、親フォルダ自動再帰走査では `.` で始まる隠しディレクトリ（`.dsh_work` / `.cor-*` / `.cache` 等。明示指定パス自身と `.git` 判定は除く）を既定でスキップするよう変更（`src/tep_cli/me_cmd.py`, `src/tep_cli/me_select.py`, `src/tep_core/checkouts.py`）

### Fixed

- 同一ルートコミットを持つ作業木・複製クローン混在時の代表選定（`src/tep_cli/me_select.py`）を「対象アクター（または HEAD）の最新コミット日時 → 到達可能コミット総数 → パス階層の浅さ → 正規化パス辞書順」の決定論的ルールへ修正し、新しい履歴を持つ作業木が古い複製に統合される問題を解消。ディレクトリ名が衝突するグループは相対パス表記で区別するよう改善

### Unchanged Contracts (from 0.6.0–1.1.0)

- provider-neutral Forge証跡（GitHub/GitLab/self-managed、PARTIAL/resume 対応）、attest / portfolio、contribution-v2、暗黙 PyPI update check なし、LLM 不使用・完全決定論的計測、`report-v2` / `person-v1` JSON スキーマ契約・`grift verify` 独立検算互換性、禁止語彙ゲート（比較語・類型語・規範語 0 件）、`grift output` / `grift contribute` の各契約は引き続き維持

## [1.1.0] — 2026-12-26

1.1.0（マイナーリリース）。数十〜百件規模の実ワークスペースで `grift me` の出力が数千行に膨張する UX 課題を解消し、「1 画面サマリの `grift me`」と「表・CSV・JSON・詳細レポート書き出しの `grift output`」へ体験を再設計。`DEFINITION_VERSION` を `tep-v1.0.3-2026-12-25` → `tep-v1.1.0-2026-12-26` に更新。移行は [docs/migration-v110.md](docs/migration-v110.md)（英語: `docs/en/migration-v110.md`）。

### Added

- `grift output [PATHS...]` サブコマンドを新設（`src/tep_cli/output_cmd.py`, `src/tep_core/person_render.py`）:
  - `--style {table,summary,detail}`（既定 `table`）、`--format {markdown,md,csv,json}`、`-o / --out <FILE_OR_DIR>`、`--from <FILE.json>`（保存済み `person-v1` / `report-v2` JSON からの再整形）、`--include-small-details`、`--top N` をサポート
  - `--style detail` でも定型ボイラープレート（「この記録の使い方」「見えないこと」「数字の読み方と限界」「共有するときの条件」等）をドキュメント全体で 1 回だけ出力し、変更 20 件未満の小規模リポジトリは既定で「小規模プロジェクト一覧表」に集約
- `grift help [COMMAND]` サブコマンドを追加し、`grift --help` / `grift me --help` / `grift output --help` を Examples 先頭＋4 グループ（対象選択・除外 / 本人・期間 / プライバシー・開示 / 出力形式）に整理
- 対象選択・除外オプションの拡張（`src/tep_core/checkouts.py`）:
  - `-x / --exclude <PATTERN>` の複数回指定・カンマ区切り glob 対応（例: `-x "work*,*-archived,.github"`）と走査ルート直下の `.griftignore` 自動読み込み
  - `--include-worktrees`（既定は親フォルダ走査時の linked git worktree を自動除外）、`--min-commits <N>`（本人コミット数下限フィルタ）
- `--feedback-all` オプションを追加（`--feedback-sheet` の 15 項目上限キャップを解除して全件出力）

### Changed

- `grift me` の既定出力をターミナル 1 画面（40〜70 行目安）のコンパクトサマリへ刷新（ヘッダー、横断観測・合算テスト併修・主要作業領域トップ 3、主要プロジェクト上位 5 件抜粋＋残り/小規模の 1〜2 行集約、最小限の注意書き、`grift output` / `grift contribute --dry-run` 案内フッター）
- `--feedback-sheet` を既定 OFF（1 画面サマリ維持）へ変更し、明示時は「横断傾向・仮説 ＋ コミット数上位 3 プロジェクトの主要観測 ＋ 全般所感」の最大 15 項目へ自動キャップ（`src/tep_core/feedback_sheet.py`）
- 作業領域要約（`trait_profile.py` / `trait_tables.py` / `docs/trait-profile.md` / `docs/en/trait-profile.md`）で `other`（未分類ファイル）が最多でも実質的な作業領域の最大区分を主語とし、未分類ファイルが多い場合は `place_other_note` 補足文を添えるよう改善
- `grift contribute --dry-run` が Git リポジトリ直接指定（`grift contribute ./<repo> --dry-run`）やリポジトリ内 bare 実行で `.grift/report.json` 未作成でもディスク無副作用でオンザフライ確認できるよう拡張し、親フォルダ実行や `person-v1` 指定時のエラーガイドへ具体コマンド例を追加

### Fixed

- 浅い clone（`shallow_history`）を含む `actor` レポートの Markdown 生成時に「この節の文は出していません」の直後へ内部詳細ダンプ `# TEP 証拠レポート`（約 120 行）が噴出するバグを修正（`src/tep_core/report_v2.py`）。サマリ・一覧・詳細では 1 行注記（`git fetch --unshallow` 案内）のみを表示

### Unchanged Contracts (from 0.6.0–1.0.3)

- provider-neutral Forge証跡（GitHub/GitLab/self-managed、PARTIAL/resume 対応）、attest / portfolio、contribution-v2、暗黙 PyPI update check なし、`report-v2` / `person-v1` JSON スキーマ契約および `grift verify` 独立検算互換性、構造化ファクトシート・`--anonymize`・`--disclosure-level` JSON 連動・`change_granularity`・`production_test_cochange` 定義は引き続き維持

## [1.0.3] — 2026-12-25

1.0.3（パッチリリース）。大規模ワークスペース（複数リポジトリ・worktree・partial clone 混在環境）で `grift me` を実行した際のクラッシュおよびボトルネックを根本解消。`DEFINITION_VERSION` を `tep-v1.0.2-2026-12-24` → `tep-v1.0.3-2026-12-25` に更新。移行は [docs/migration-v103.md](docs/migration-v103.md)（英語: `docs/en/migration-v103.md`）。

### Fixed

- partial clone（promisor remote）混在環境での `fatal: could not fetch <oid> from promisor remote` クラッシュを解消:
  - `checkouts.is_promisor_repo` と `checkouts.has_hidden_relative_segment` を追加し、同一履歴の代表選定（`_one_per_history`）で「完全クローン > partial clone」「メイン作業木 > linked worktree」「非隠しパス > `.dsh_work` 等のドット始まり一時ディレクトリ」を優先するよう修正。重複排除後の最終代表リストで `_project_names` を採番するため、隠しディレクトリ配下の同名コピーにプロジェクト名を奪われる問題（`cor-os-2` 等）も解消
  - フォルダ横断探索時に単独の partial clone や破損オブジェクトを持つ作業木が残った場合、全体実行を止めずに個別スキップして件数・リポ名を stderr へ明示するよう耐障害性を強化（`grift verify` / `recompute_person` の厳密検算契約は変更なし）
- リポジトリ内部 `.worktrees` の過剰スキャンと重複通知の端末溢れを解消:
  - `find_checkouts` が既に発見済みの git 作業木内部の `.worktrees` へ再帰降下しないよう修正（探索対象数・時間を大幅に削減）。一方、`.worktrees` フォルダ自体を直接指定した場合は従来どおり配下の worktree を発見
  - 同一履歴の重複通知が 6 件以上のときは先頭 3 件＋`ほか N 件` で要約表示するよう改善（5 件以下は従来どおり全件表示）
  - 5 リポジトリ以上の横断分析時に進捗（`[i/N] 分析中: <name>`）を stderr へ表示するよう改善

### Performance

- `experience_collect.collect_dependency_introductions` のマニフェスト読み取りを個別 `git show` サブプロセス起動から単一 `git cat-file --batch` 呼び出しへバッチ化。数万コミット級の大規模モノレポ（package.json 変更数千件）で 15 分以上かかっていた `run_actor` が約 1 分へ劇的に高速化（出力値は完全同一）

### Unchanged Contracts (from 0.6.0–1.0.2)

- provider-neutral Forge証跡（GitHub/GitLab/self-managed、PARTIAL/resume 対応）、attest / portfolio、contribution-v2、暗黙 PyPI update check なし、構造化ファクトシート・`--anonymize`・`--disclosure-level` JSON 連動・`change_granularity`・`production_test_cochange`・フィードバックシート既定 ON の各契約は引き続き維持

## [1.0.2] — 2026-12-24

1.0.2（安定版正式リリース）。1.0.0a1 / 1.0.2a1 / 1.0.2a2 の全機能・修正を含め、PyPI の安定版（`uv tool install grift-cli` / `pip install grift-cli`）として公開するリリース。`DEFINITION_VERSION` を `tep-v1.0.2a2-2026-12-22` → `tep-v1.0.2-2026-12-24` に更新。移行は [docs/migration-v102.md](docs/migration-v102.md)（英語: `docs/en/migration-v102.md`）。

### Changed

- `grift me` の親フォルダ自動横断探索（`.git` が無いディレクトリ対応）: 引数なし（`.`）または位置引数に `.git` を持たない作業フォルダ（例: `~/Developer` や複数リポ・worktree をまとめたフォルダ）を渡した場合、エラーにせず配下の git 作業木を再帰探索して自分のコミットがある履歴をまとめて横断分析するよう刷新。リポジトリのサブディレクトリ（例: `repo/src`）から実行しても `git rev-parse --show-toplevel` でルートを自動解決する。従来の `--all` フラグも完全後方互換で維持
- `grift me` の自己評価チェックリスト（フィードバックシート）既定有効化: 従来 `--feedback-sheet` でオプトインだった Markdown 末尾の自己点検チェックシートを既定で出力するよう変更（不要時は `--no-feedback-sheet` で省略可能、`--feedback-sheet` も互換維持）。JSON 出力および `grift verify` への非影響契約は維持
- 同一履歴の代表選定でメイン作業木を linked worktree より優先: `checkouts.is_linked_worktree` を追加し、同一ルートコミットを持つ作業木群から代表を選ぶ際、linked worktree（`.git` がファイルまたは `.worktrees` 配下）よりメイン作業木を優先するよう改善（独立クローン同士は従来どおり自分のコミット数最多→先頭優先）
- 親フォルダ探索時のローカル `user.email` フォールバック: 親フォルダで `grift me` を実行した際にグローバル `git config user.email` が未設定でも、発見した配下リポジトリのローカル `user.email` を収集して本人候補を提示するよう改善

### Added

- `grift me --single`（`-s`）: 単一リポジトリの分析に厳格に固定するオプションを追加（非 git フォルダや複数パス指定時は終了コード 2 で拒否）（tests/test_v102_me_workspace_discovery.py）
- PyPI 安定版導線と旧版（`0.9.x` / `1.0.x-a*`）からのアップグレード手順（`uv tool install --force --refresh grift-cli`）を `README.md` / `README.en.md` / `docs/usage.md` / `docs/en/usage.md` / `docs/migration-v102.md` / `docs/en/migration-v102.md` に整備

### Unchanged Contracts (from 0.6.0–1.0.2a2)

- provider-neutral Forge証跡（GitHub/GitLab/self-managed、PARTIAL/resume 対応）、attest / portfolio、contribution-v2、暗黙 PyPI update check なし、構造化ファクトシート・`--anonymize`・`--disclosure-level` JSON 連動・`change_granularity`・`production_test_cochange` 定義統一の各契約は引き続き維持

## [1.0.2a2] — 2026-12-22

1.0.2a2（プレリリース）。`DEFINITION_VERSION` を `tep-v1.0.2a1-2026-12-22` → `tep-v1.0.2a2-2026-12-22`、`VERIFICATION_DEFINITION_VERSION` を `verification-v1-2026-08-29` → `verification-v1.1-2026-12-22` に更新。移行は [docs/migration-v102a2.md](docs/migration-v102a2.md)（英語: `docs/en/migration-v102a2.md`）。

### Fixed

- 縦軸テーブルと本文・単一観測仮説におけるテスト併修率の定義・数値不一致を解消: `paths.classify_commit_test_role` を SSOT として `cochange.py` / `verification_profile.py` / `timeline.py` のコミット分類（`production_commits`・`cochanged_commits`・`test_only_commits`・`test_touching_commits`、文書/設定＋テストのみ変更コミットを含む）を厳密に統一
- `report-v2` の `verification_profile` に `production_test_cochange`（分子 `cochanged`・分母 `population`＝本番コード変更件数・`test_only` 併記、母数 20 未満は `not_observed`）を追加し、既存の `test_touch_share` / `test_only_commit_count` と後方互換を維持
- `trait_hypotheses.py` の `tests_with_changes`（≥ 30%）および `tests_apart`（≤ 5%）の判定入力を `test_touch_share`（全コミット分母）から `production_test_cochange`（本番コード変更分母、母数 ≥ 20）へ統一し、機能とテストを別コミットで更新する履歴での誤発火（例: 0/28 件なのに 23/58 件＝40% として ≥ 30% 側が発火する不具合）を解消。あわせて `tests_apart` のラベル文言を `[単一観測] 同一コミットでのテスト更新が低比率（比率 ≤ 5%：テスト分離更新または別手段での検証）` へ整理し、`docs/trait-profile.md` / `docs/en/trait-profile.md` と同期
- `verification_profile.fix_with_test_pairing` の `observed` 時に `population` を併記し、`trait_hypotheses.py` が `sample_size` / `population` の双方を参照するよう修正（実レポートで `fix_with_tests` 仮説が母数キー不一致で発火しなかった不具合を解消）
- 本文「テストの付け方（検証の形）」および「根拠」テーブル（`trait_tables.py` / `trait_profile.py` / `trait_evidence.py`）から、単独テスト変更まで同一コミット同時更新と誤認させる表現を廃止。本番コード変更中の同一コミット併修（`production >= 20` は率併記、`production < 20` は ADR-0007 に従い件数のみ）・単独テスト変更・全変更中の参考値（`test_touch_share`）を明示的に分離して表示（tests/test_v102a2_test_cochange_consistency.py）

### Unchanged Contracts (from 0.6.0–1.0.2a1)

- provider-neutral Forge証跡（GitHub/GitLab/self-managed、PARTIAL/resume 対応）、attest / portfolio、contribution-v2、暗黙 PyPI update check なし、構造化ファクトシート・`--anonymize`・`--disclosure-level` JSON 連動・`change_granularity` の各契約は引き続き維持

## [1.0.2a1] — 2026-12-22

1.0.2a1（プレリリース）。`DEFINITION_VERSION` を `tep-v1.0.0a1-2026-12-06` → `tep-v1.0.2a1-2026-12-22` に更新。移行は [docs/migration-v102a1.md](docs/migration-v102a1.md)（英語: `docs/en/migration-v102a1.md`）。

### Changed

- 構造化ファクトシート（「脱・AI文体」）への刷新: 見られる傾向（5種）・推定される特性仮説（10種）・横断仮説（3種）・確認観点を `[複合観測]` / `[単一観測]` / `[横断観測]` ラベル＋根拠・統計確度（`n<100` / `n>=100`）・判定条件・確認観点の検査表スタイルへ統一。人物分類を想起する「〜型」表記や推量文章体・面接官調質問文を廃止（ADR-0002 / ADR-0007 / ADR-0008）
- `grift me` テーブルの誤読防止改善: 「テスト併修（同一コミット）」と「単独テスト変更（`test_only` 件数）」を並記し、母数 20 未満は率を出さず件数のみ表示。`linear` / `squash_on_forge` 履歴を含む場合は履歴構造注記を出力
- `--disclosure-level minimal|standard` 時の JSON 連動: Markdown と同じ非開示観測を JSON 側でも `{"kind": "not_observed", "reason": "withheld_by_disclosure_level"}` に置換し、`usage_terms.json_retains_all_observations` を実態に合わせて更新（`full` のみ `true`）。`grift verify` は記録された `disclosure_level` で再計算して検算を維持

### Added

- `--anonymize`（`grift repo` / `actor` / `me`）: Markdown・JSON 双方でリポジトリ名・remote URL・ローカルパス・実作者名（`display_name`）を SHA-256 ダイジェスト順の決定論的連番 ID（`repo-01`, `actor-01` 等）に置換し、公開主要パッケージ表以外の依存パッケージ名をマスクして `masked_unlisted_count` に件数のみ記録。`grift verify` による再計算検算に対応（tests/test_v102_anonymize.py）
- `grift contribute --dry-run`: ファイル書き込み・送信を行わずに提出ペイロード全文と 5 項目の機密非含有検証チェックリストをターミナル表示（tests/test_v102_contribute_dry_run.py）
- 決定論的基礎統計 `change_granularity`（`report-v2` / `person-v1`）: 既存 `git log --numstat` / `--name-status` から変更行数・変更ファイル数の中央値と IQR（inclusive R-7 定義、母数 20 未満は非表示）および新規ファイル追加・既存ファイル改修・混在コミット実数（`file_change_mode`）を出力（tests/test_v102_granularity.py）
- `grift me --feedback-sheet`: Blind Pilot 予備調査用の自己評価チェックリスト（`[ ] 実態と合致 / [ ] 一部違和感 / [ ] チームのGit運用ルール由来`＋自由記述欄）を Markdown 末尾へ付加（JSON 非出力・`grift verify` 非影響）（tests/test_v102_feedback_sheet.py）

### Unchanged Contracts (from 0.6.0–1.0.0a1)

- provider-neutral Forge証跡（GitHub/GitLab/self-managed、PARTIAL/resume 対応）、attest / portfolio、contribution-v2、暗黙 PyPI update check なしの各契約は引き続き維持

## [1.0.0a1] — 2026-12-07

1.0.0 の alpha。エンジニア本人が自分の記録を、プロジェクトの中（縦軸）と repo をまたいで（横軸）読めるようにした（[ADR-0006](docs/adr/ADR-0006-person-across-repositories.md)）。2〜3 個の観測を組み合わせた「見られる傾向」を、言い切らない形で出す（[ADR-0007](docs/adr/ADR-0007-work-patterns.md)）。本人が対象（この repo / 指定した repo / 手元の全部）と期間（直近の割合 / 全期間 / 期間）を選び、傾向ごとにいつの記録かを添える（[ADR-0008](docs/adr/ADR-0008-person-scope-and-window.md)）。入口は `grift me`。本人向けの 1 枚に、数値から読める特性の仮説（[ADR-0005](docs/adr/ADR-0005-trait-hypotheses.md)）を出し、`grift repo` には公開リポジトリの中での位置を出す（[ADR-0004](docs/adr/ADR-0004-no-score-as-means.md)）。点数と順位にまとめないのは、水増しを防ぎ検算できるようにするための手段として位置づけ直した。0.9.6 の `grift verify` と `grift repo --rev` にあった、解析する repo の設定に書かれたコマンドを実行してしまう問題を直した。`DEFINITION_VERSION` を `tep-v0.9.6-2026-11-24` → `tep-v1.0.0a1-2026-12-06` に上げたため、0.9.6 で保存した report は 1.0.0a1 の `grift verify` で CANNOT_VERIFY（終了コード 2）になる。pre-release なので、入れるときは `uv tool install grift-cli==1.0.0a1` のように版を指定する。移行は [docs/migration-v100a1.md](docs/migration-v100a1.md)、英語は docs/en/migration-v100a1.md。0.9.6 から変わらないもの: provider-neutral Forge証跡はGitHub/GitLab/self-managedに対応し、PARTIAL/resumeで続きを取得できる。attest / portfolio、contribution-v2の適用範囲は移行案内を参照。暗黙 PyPI update checkは実行しない。

### Added

- `grift me` で、対象と期間を選べるようにした（[ADR-0008](docs/adr/ADR-0008-person-scope-and-window.md)）。対象は、この repo（`grift me`）、指定した repo（`grift me A B`）、手元の全部（`grift me --all DIR...`。`--exclude PATH` で外す。`node_modules` などは見ない）。期間は、直近の割合（既定。`--recent DAYS`、既定 365）、全期間（`--window all`）、期間（`--since DAY`）。既定では、傾向ごとに根拠になった変更の期間と直近の件数・割合を添え、直近に根拠が 1 件も無い傾向は「〜していた時期があったように見えます」と書く。期間が短くて判断できない傾向は、消さずにそう書く。公開 OSS 29 本で、傾向が出た 162 件のうち 113 件は、根拠が直近 1 年に 1 件も無かったため。減衰をかけた小数の件数は使わず、整数の件数だけにして `grift verify` で数え直せるようにした。期間・対象の宣言・基準日は person-v1 に記録する（tests/test_v100_recency.py、tests/test_v100_all_scope.py）
- `--hide-names` で、プロジェクトの名前を `project-1` のように伏せる。report-v2 は repo の名前と remote を持つので、このときは person-v1 だけを書く（tests/test_v100_all_scope.py）
- 表に各プロジェクトの取り込み方（merge commit / forge で squash / 一直線）を出し、取り込みの傾向は merge commit で取り込むプロジェクトだけで判定する。ほかのプロジェクトでは判断できないと書く。公開 OSS 33 本で、取り込みの傾向は merge commit の repo で 159 件中 36 件、squash の repo で 121 件中 8 件、一直線の repo で 77 件中 0 件に出て、本人ではなく repo の進め方で決まっていたため（tests/test_v100_hosting.py）
- 他人の変更を自分の実績として数えないための手がかり。本人の変更のうち、ほかの人の変更と同じ差分（`git patch-id --stable`）のものを表と傾向から外し、件数を「確かめてほしい点」に書く。突き合わせる相手は、同じ実行のほかのプロジェクトと `--parent-repo DIR`。repo の最初の変更より前の日付の変更と、50 個以上のファイルをまとめて足した最初の変更も、確かめてほしい点として出す。差分を読むときは repo に設定されたコマンドを動かさない（`--no-ext-diff --no-textconv`）。`--parent-repo` と突き合わせた記録は、`grift verify` にも同じ `--parent-repo` が要る。受け取った人は、自分で選んだ upstream を `grift verify --parent-repo` に渡して件数を確かめられる。公開 OSS の複製で、他人の変更を自分の名前で持ち込むと、0.9.6 までの数え方では全部を本人の変更として数えた（tests/test_v100_copycheck.py）

- 本人向けの 1 枚に「見られる傾向」を足した（[ADR-0007](docs/adr/ADR-0007-work-patterns.md)）。2〜3 個の観測を組み合わせて、「〜のように見えます」「〜の傾向が見られます」と書く。使った数値・確からしさ・目安・確かめる問いを付ける。傾向は 5 つで、領域をテストと一緒に変えてきた、文書をこまめに整えてきた、期間を区切って一気に実装まで持っていく、定期的に手入れを続けてきた、変更を統合してリリースに向けて進める役割を担っていた。プロジェクトごとと、プロジェクトをまたいで出す。観測は新しい `tep_core.timeline`（本人の変更を時間の流れで数える。分類は grift の既存の規則だけ）から作り、person-v1 に入るので `grift verify` で検算できる。目安は公開 OSS 29 本（4 言語）の 238 件で、どれも半分以下にしか出ないことと、定義に使っていない手がかり（件名の言葉・リリースの tag）と合うことを確かめた。作者の時刻は Unix 時刻から UTC の日を出す。pallets/werkzeug の履歴にある壊れたタイムゾーン（`+518:00`）で、ISO 形式の読み取りが止まったため（tests/test_v100_patterns.py）。1 つのファイルは 1 つの場所に数える（`grift actor` の作業領域と同じ決め方。テストのファイルは、「テストも変えた」の判定と同じ決まりでテストにだけ数え、`.tests/helpers.py` のようなパスもサーバー側の処理にしない）。候補の段階では `tests/test_x.py` をテストとサーバー側の処理の両方に数えていて、機能とテストを別の commit に分けて書く人にも「サーバー側の処理を、テストと一緒に変えてきた」と書き、同じ 1 枚の表（本番の変更にテストも添えた割合 0%）と食い違っていた。直したあと、公開 OSS 29 本でこの傾向が出る割合は 41% から 24% になった（tests/test_v100_area_places.py）

- `grift me REPO [REPO ...]`: 本人が選んだ複数の repo をまとめて読む（[ADR-0006](docs/adr/ADR-0006-person-across-repositories.md)）。1 枚の先頭に横軸（本番のコードを変えたプロジェクトの数、変更の合計と期間、束ねた本番の変更のうちテストも変えた割合、プロジェクトをまたいだ仮説）を、続けて縦軸（プロジェクトごとに、担った領域を「あなたの変更 / プロジェクト全体の変更」で）を出す。束ねた記録は新しい `person-v1` で、`--format both` で書き、`grift verify DIR --identity F --repos A B …` で全部計算し直せる。プロジェクト全体の report は書き出さず、ほかの人の名前やメールは束ねた記録に入らない。repo が 1 つのときも縦軸の表を出す（JSON はこれまでどおり report-v2）。横軸の仮説の目安は、公開 OSS 9 本で 3 つ以上の repo に書いた 93 人に当てて、どれも半分以下にしか出ないように決めた（本番のコードを変えたプロジェクト 4 つ以上: 32%、1 つのプロジェクトに 365 日以上かつ変更した月 6 か月以上: 24%）。公開 OSS 9 本で、3 つ以上の repo に少しずつ書いた 74 人の全員について、0.9.6 の CLI は仮説を 1 つも出せなかった（tests/test_v097_person.py）

- 本人向けの 1 枚に「この記録から推定される特性（仮説）」を足した。決定表（`src/tep_core/trait_hypotheses.py`）が 1 つの観測だけを読み、根拠の数値と母数・確からしさ（母数 100 未満は「弱い」、100 以上は「中くらい」）・目安・確かめる問いを付けて出す。対象は、テストの付け方、直しへのテストの添え方、領域の幅と深さ、変更のペース、作る・直すの割合、取り込みの回数。母数が 20 に満たない観測からは出さない。取り込みの仮説は回数ではなく本人の commit に占める割合（3 分の 1 以上）で決める。回数（20 回以上）だと、公開 OSS の貢献者の actor 15 件中 11 件に出て人を見分けられなかったため（15 件には同じ人の別メールが 2 組あり、実際は 13 人。割合にすると 13 人中 2 人）。仮説を合わせたり並べたりせず、型の名前も付けない。出すのは同意の記録がある本人向けの 1 枚だけ。目安は文書（docs/trait-profile.md 日英）と code を結ぶテストで照合する。判断は [ADR-0005](docs/adr/ADR-0005-trait-hypotheses.md)（tests/test_v097_trait_hypotheses.py）

- `grift me`: 自分の記録から本人向けの 1 枚を 1 コマンドで作る。`git config user.email`（または `--email`）で自分の変更を探し、数えるメールと件数を画面に出して `yes` の入力を求める（非対話の環境では `--yes`）。同じ著者名で別のメールの変更があれば、そのメールと件数を出して `--email` で足すよう案内する（grift はメールで人をまとめるので、足さないと数えない。公開 OSS の実測では、名前で数えるかメールで数えるかで 1 人あたり最大 1,492 件の差が出た）。そのあと、メールの digest と同意の記録だけを書いた identity で `grift actor` を実行する。`--out DIR` は `DIR/me.md`（と `me.json`）に書く。計算は手元だけで行う。`--save-identity FILE` で identity を残すと、受け取った人が `grift verify` で検算できる。0.9.6 では、同じ 1 枚を出すのに `grift identity --init`・ファイルの 2 行を手で書き換える・`grift actor` の 3 手が要った（tests/test_v097_me.py）

### Changed

- bot の見分け方に、GitLab の project・group access token の bot（`project_{id}_bot_{random}@noreply.{host}` など。GitLab の文書で確認）と、名前の最後が区切り文字つきの bot のアドレス（`gitlab-bot@`、`fdroid-bot@`、`name+renovate-bot@`）を足した。GitLab の公開 repo の 1 本で、bot の変更 773 件のうち 620 件を人として数えていた。forge の非公開アドレス（`users.noreply.*`）と `talbot@` のような名前は人のまま。`ORIGIN_DEFINITION_VERSION` を `origin-v1.2-2026-12-06` に上げた（tests/test_v100_hosting.py）
- 件名の参照に、GitLab の merge request（`!123`、`group/project!123`）を足した。`COORDINATION_DEFINITION_VERSION` を `coordination-v1.1-2026-12-06` に上げた（tests/test_v100_hosting.py）
- `grift me` の別のメールの案内に、repo の `.mailmap` が本人のメールと結ぶアドレスも出す。数えるのは、これまでどおり本人が `--email` で足したものだけ（tests/test_v100_hosting.py）
- `grift me` の表（あなたの変更 / 全体、担った領域、本番の変更にテストも添えた割合）を、傾向と同じ数え方（期間で切った本人とプロジェクトの変更）から作るようにした。これまでは表が `grift actor` と `grift repo` の値、傾向が別の数え方で、同じ commit を数えていなかった

- README（日英）の冒頭と `grift --help` の説明を、「誰が・何を得るか」から書き直した。最初の段落は、エンジニアが自分の仕事を git の記録から根拠つきで説明するための CLI であること、手元で作れて受け取った人が計算し直せることを書く。点数と順位にまとめない理由（伸ばす先が 1 つに決まると水増しの的になる）は 2 段落目に書く。「試す」の最初のコマンドを `grift me` にし、コマンドの一覧にも足した。移行の注意のリンクを 0.9.2 から 0.9.6 に直した。0.9.6 の `--help` の 1 文目は「TEP is not a scoring, ranking, or hiring tool.」だった
- README（日英）に「grift でできること」（やりたいこと・コマンド・出てくるものの表）と「使うと何がうれしいか」、1 枚の節ごとの書いてあることと使い方の表を足した。「はじめての方へ」も足した。git とメールの確かめ方、入れ方、`grift me` の実行と `yes` の意味、出力の読み方（架空のリポジトリで実際に出した例と、表の列の意味）、保存と `grift verify` での検算、対象と期間の選び方、うまくいかないときの表示と直し方を、初めて使うエンジニア向けに順に書いた。docs/usage.md（日英）から取り消した 0.9.7 の版の表記を外し、0.9.6 からの更新の節を足した。docs/metrics-guide.md（日英）に `grift me` の 1 枚の読み方を足した
- `grift repo`（report-v2・repo スコープ）の Markdown の「基準値・比較材料」に、テスト併修率と手戻り率の、公開リポジトリの中での位置（十分位）を出すようにした。位置は report-v1 と同じ `interpret_metric` で、JSON の値と同梱の分布（v2026.11）から計算する。JSON は変わらない。母数が 20 に満たないときは、位置の代わりに理由を書く。actor の report には出さない。点数・順位を出さないのは水増しを防ぎ検算できるようにするための手段で、公開して固定した基準の中での指標ごとの位置はその目的に合う、という判断を [ADR-0004](docs/adr/ADR-0004-no-score-as-means.md) に記録し、ADR-0001 R3 を置き換えた（tests/test_v097_public_position.py）
- 同意の記録がある `grift actor` の Markdown を、本人向けの 1 枚だけにした。内容は、進め方の文、この記録の使い方、面談で確かめたいこと、根拠の表、共有するときの条件、分析 SHA と定義版。技術的な記録（「TEP 証拠レポート」）は `--detail` を付けると後ろに続く。JSON は変わらないので、`grift verify` の結果も変わらない。同意の記録が無いときは、これまでどおり技術的な記録を出す。0.9.6 で本人向けの節は 71 行、そのあとに技術的な記録が 110 行続いていた（tests/test_v097_actor_summary.py）
- 本人向けの節の冒頭の文を、「点数・順位・合否は出しません。」から「数字は、面談で何を話すかを決めるための材料です。」に改めた。出さないものではなく、渡すものを書く

- `grift identity --init` の `canonical_id` の既定を、履歴でそのメールに記録された著者名から作るようにした。作り方は `grift repo` の actor 一覧と同じ `slug_author` なので、一覧で見た id と一致する。これまでは最初のメールのローカル部で、会社のアドレスだと `company` のような id になっていた。履歴にそのメールが無いときは、これまでどおりローカル部を使う。`--id` を渡せばそれが優先される（tests/test_v097_identity_default_id.py）

### Fixed

- `grift me` の傾向の計算が `--as-of` と `--rev` を見ず、HEAD までの全履歴を数えていた。`--rev` の revision から届く変更を、`--as-of` までで数える（tests/test_v100_timeline_cut.py）
- 同じ履歴の clone を 2 つ `grift me` に渡すと二重に数えていた（6 件が 12 件になった）。根元の commit を共有する作業木は 1 つのプロジェクトにまとめ、本人の変更をいちばん多く持つものを数える。開発者 1 人の作業フォルダでは、git の作業木 1,728 個に対して別々の履歴は 248 個だった（tests/test_v100_histories.py）
- HEAD より後の作者日付の変更があると、`grift me` の表が「あなたの変更 14 / 全体 13」のように全体より多くなっていた（0.9.6 から。本人の件数は届く変更すべて、全体の件数は HEAD の日付で切っていた）。表を同じ数え方にそろえて直した
- リポジトリの中で `grift verify REPORT --repo .` を実行すると、`repository.name` が食い違って MISMATCH になっていた（report は `my-app`、計算し直した値は空。0.9.6 と 0.7.2 で再現、2026-12-07）。report-v2 の計算し直しが、渡されたパスの書き方のまま名前を作っていたため。名前はパスを解決してから作る。README の手順を書いているときに見つけた（tests/test_v100_verify_dot.py）
- `me.md` だけのフォルダを `grift verify` に渡すと「collection manifest is missing」としか出なかった。`me.json` が無いことと、`grift me` を `--format both` で書き直すことを案内して終了コード 2 を返す（tests/test_v097_person.py）
- 1 つのレポートの中で、`context_profile.active_days_180d` と `change_rhythm.active_days_180d` が違う値になることがある（0.9.6 の実例: 16 日と 15 日）理由を文書に書いた。前者は merge の commit も数え、後者は merge を除いた観測の母集団で数える。merge だけの日があると差が出る。計算は変えていない（docs/metrics-guide.md 日英、docs/report-schema.md）
- docs/metrics-guide.md（日英）の十分位の書き方が、CLI の数え方と 1 段ずれていた。(0.1089, 0.1613] と (0.0683, 0.0972] の帯は第5ではなく第6、GitHub CLI 0.37 は第8ではなく第9十分位。規約の文も「下から 10(N−1)〜10N%」に直した。文書の表と例をコードの `_decile_from_bounds` に照らすテストを足した（tests/test_v097_decile_docs.py）
- 本人向けの文と根拠の表で、1 日に満たない間隔が「0.0 日」と表示されていた（0.9.6 の実例: 真ん中の値 0.0007 日、9 割のところ 0.0457 日）。小数第 1 位で 0.0 日に丸まる値は、時間（1.0〜1.2 時間）か分で出す。それ以外はこれまでどおり日で出す。JSON の値は変わらない（tests/test_v090_trait_units.py）

### Security

- 解析する repo を読む git の呼び出しが、その repo の `.git/config` の `core.fsmonitor` に書かれたコマンドを動かすことがあった（査読で `grift me --all` について再現、2026-12-06。共通の git の呼び出しは `safe.directory` と `log.showSignature` しか設定しておらず、ほかの 7 か所は `safe.directory` だけだった）。repo を読む git の呼び出しをすべて `tep_core.gitutil.READ_ONLY_GIT_CONFIG` にそろえ、fsmonitor・hooks・署名の確認を止めた。人から受け取った repo に `grift repo` や `grift verify` を使うときも同じ（tests/test_v100_untrusted_repo.py）
- `grift repo --rev` と `grift verify` が、解析するリポジトリの設定に書かれたコマンドを実行していた。指定した版を `git worktree add` で取り出すときに、そのリポジトリの `.git/config` の smudge filter と `core.fsmonitor` が動いていた（0.9.6 で再現、2026-12-06）。取り出しと片付けのときは、hooks・fsmonitor・filter を止めて、保存されているとおりの中身を取り出す。既定の `grift repo` は、この取り出しを使わないので影響を受けない（tests/test_v097_checkout_safety.py）

## [0.9.6] — 2026-11-25

公開リポジトリの issue #7・#8・#23・#24・#25・#27 を閉じる feature release。`grift` が出すものを「評価」ではなく「確かめられる仕事の記録」として整える。コマンドは増えず、追加は report-v2 の項目とオプション 1 つ（`--disclosure-level`）。
provider-neutral Forge証跡はGitHub/GitLab/self-managedに対応し、PARTIAL/resumeで続きを取得できる。
attest / portfolio、contribution-v2の適用範囲は[移行案内](docs/migration-v096.md)を参照。
暗黙 PyPI update checkは実行しない。`DEFINITION_VERSION` を `tep-v0.9.5-2026-11-23` →
`tep-v0.9.6-2026-11-24` に上げたため、0.9.5 で保存した report-v2 と照らし合わせは 0.9.6 の
`grift verify` で CANNOT_VERIFY（終了コード 2）になる。移行は docs/migration-v096.md、英語は docs/en/migration-v096.md。

### Added

- 署名ヘッダの観測 `signature_observation`（#23）: report-v2 に、選んだ commit のうち署名ヘッダ（`gpgsig`）を持つものの比率を、件数と母数つきで出す。母数が 20 に届かないときは `not_observed`。署名の有効性は見ない（読む人の鍵に依存し、`grift verify` が再生できないため）。点数ではない
- `usage_terms` と `--disclosure-level minimal|standard|full`（#27）: 許す使い方、使ってはいけない使い方（利用規範の条文）、開示水準、`binding: declaration_only` を JSON に残す。水準は Markdown に出す観測の範囲を選び、JSON は全観測を残す。水準は `provenance.disclosure_level` に記録し、verify が同じ水準で作り直す。既定の `full` は 0.9.5 までと同じ出力
- 本人向けの節（#27）: 同意が記録された `grift actor` の Markdown に「この記録の使い方（本人向け）」を付ける（振り返り、経歴の要約、面談の前、共有の範囲）。経歴の要約の下書きは、事実の文だけを写す
- forge / tracker の記録を本人向けの文のそばへ（#24）: 渡した export にその人のイベントがあれば、「レビューと課題の記録」の文を付ける。レビューの良し悪しは測らない。他の人が自分の変更を承認した記録は数えない。カバレッジが一部の記録は、件数が下限だと書く
- `interpretation.survival`（#24）: `--survival` を付けたときだけ、survival の基準位置を出す。公開分布に survival が無い間は `reference_too_small`
- `scripts/corpus_bootstrap.py`（#25）: `contribute` に頼らず、公開リポジトリから基準分布を作る（`plan` → `observe` → `build`）。出荷済みの v2026.09・v2026.11 は拒否する。survival の事前登録基準は docs/corpus-protocol.md
- `docs/verify-guarantees.md`（英語は `docs/en/`）（#23）: verify が保証すること、しないことを、偽装の手口ごとに整理した攻撃木。README から辿れる
- golden に repo スコープの pin `G1R-click-repo`（#8）。coverage の `interpretation` が excited になる。pin の上限を 13 から 14 に上げた（理由は tests/test_coverage.py）

### Changed

- G10-scvi-tools を `--template` 付きで固定し直し、`origin.template_inherited` の golden の穴を閉じた（#7）。golden runner と `gen_golden_expected` が pin の `template` と `scope` を使う。`KNOWN_HOLES` は空になった
- docs/validation.md（日英）の survival の位置づけを「v2027 予定」から、0.9.6 で測れる形にしたことに改めた。test co-change の A vs C が `fail_tier2` のままであること、grift が出すのは確かめられる仕事の記録であることを書いた（#24）
- `--survival` 付きの `shallow` 切り詰め時の限界文に `signature_observation` を数えた項目として加えた

## [0.9.5] — 2026-11-24

- `grift actor --out DIR` が観測日と期間の基準を保存する。
  `grift verify DIR/repo-report.json --repo REPO` からも同じ集合全体を照合できる。
  切り離したレポートを渡すと、必要なディレクトリと検証手順を案内する。

### Fixed

- `grift contribute` に report-v1 の report と `--purpose outcome-linkage` を指定したとき、purpose を黙って捨てて終了コード 0 で進んでいた（`--open` なら commit と push まで進んだ）。v1 の report が記録できない purpose は、同意の確認より前に終了コード 2 で断るようにした。`--purpose` を省いた場合と `--purpose reference-distributions` は変わらない。outcome-linkage には report-v2 が要る（`docs/usage.md`・`docs/en/usage.md`）。

provider-neutral Forge証跡はGitHub/GitLab/self-managedに対応し、PARTIAL/resumeで続きを取得できる。
attest / portfolio、contribution-v2の適用範囲は[移行案内](docs/migration-v095.md)を参照。
暗黙 PyPI update checkは実行しない。

## [0.9.3] — 2026-11-21

identity ファイルを手計算なしで作れるようにする feature release。`grift identity --init` / `--list` を追加し、
パッケージ名と同じ名前の console script `grift-cli` を足した（`uvx grift-cli ...` が `--from` なしで動く）。
README・docs の導入案内を `uv tool install grift-cli` 主体に書き換えた。Python 3.13 / 3.14 での動作を
実測して classifiers に追加した。公開 Forge 取得（provider-neutral Forge証跡、GitHub/GitLab/self-managed、
PARTIAL/resume）、attest / portfolio、contribution-v2 の契約、`暗黙 PyPI update check` を持たない設計は
いずれも 0.9.2 から変わらない。`DEFINITION_VERSION` を `tep-v0.9.2-2026-10-30` →
`tep-v0.9.3-2026-11-21` に上げたため、0.9.2 で保存した report と照らし合わせは 0.9.3 の
`grift verify` で CANNOT_VERIFY（rc=2、実測）になる。移行は docs/migration-v093.md、
英語は docs/en/migration-v093.md。PyPI への公開は人間ゲート。

### Added

- `grift identity --init --out FILE [--email EMAIL ...]`（公開リポジトリ issue #26）: identity-v2 テンプレートを生成する。`--email` はコマンドラインで受け取り、書き出すファイルには `email_sha256`（読み込み側と同じ domain-separated 計算）だけを記録し、生のメールは書かない。`canonical_id` の既定は最初の `--email` のローカル部（正規表現に合わない・予約形のときは `--id` で明示）。`attribution_state` は `claimed`。`consent` / `authority` は書かないため、experience / role は従来どおり fail-closed。`--email` なしでは空テンプレート。既存ファイルは上書きしない（exit 2）。書き込み前にローダでの検証を行う
- `grift identity --list REPO`: author email を `件数<TAB>email` で一覧する（件数降順・email 昇順。順位づけではなく観測の補助）
- パッケージ名と同じ名前の console script `grift-cli` を足した。`uvx grift-cli ...` が `--from` なしで動く（0.9.2 では `uvx grift-cli --version` が「実行ファイル grift-cli は無い」で失敗することを実測していた）

### Changed

- README（日英）と docs/usage（日英）の導入手順を `uv tool install grift-cli` 主体に書き換え（pipx・venv+pip も併記）。`pip install grift` が別ライブラリであることの注意を足した。identity ファイルの生成手順（`grift identity --init`）を README と usage、identity-schema に追加

## [0.9.2] — 2026-10-30

Docker で grift を実行できるようにし、`contribute`・`context`・`update` の表示と動きを直す patch release。コマンドは増えず、
CLI フラグと enum 値は変わらない。分析結果の値も変わらない（合成 repo の repo report を 0.9.1 と 0.9.2 で比べて、違ったのは
`provenance.tool_version` と `definition_version` の 3 項目だけ）。公開 Forge 取得（provider-neutral Forge証跡、
GitHub/GitLab/self-managed、PARTIAL/resume）、attest / portfolio、contribution-v2 の契約、`暗黙 PyPI update check` を
持たない設計はいずれも 0.9.1 から変わらない。`DEFINITION_VERSION` を `tep-v0.9.1-2026-10-28` →
`tep-v0.9.2-2026-10-30` に上げたので、0.9.1 で保存した report（`analyze`・`actor`・`repo`）と照らし合わせは 0.9.2 の `grift verify` で
CANNOT_VERIFY になる。移行は `docs/migration-v092.md`、英語は `docs/en/migration-v092.md`。

### Added

- `Dockerfile` を足し、ホストに Python を入れずに、このチェックアウトから作ったイメージで grift を実行できるようにした。CI に `docker` job を足し、イメージの `--version` と、読み取り専用 mount・network なしでの `repo` の観測を確かめる。コマンドと出力は変わらない。

### Changed

- `grift update` は、実行中の環境だけを更新する（pipx 管理の環境なら pipx、それ以外は実行中の Python の `-P -m pip`。PATH にある別環境は使わない）（#51）。
  - `grift update`（`--check` なし）は PyPI のメタデータを先に取りに行かなくなり、更新のあとに入った版を `installed after update: grift X.Y.Z` と表示する
  - 通信できないときの `grift update --check` は exit 0 から exit 2 になった。`--check` は installer を起動しない
  - installer は `PYTHONPATH` と `PIP_TARGET`・`PIP_PREFIX`・`PIP_ROOT` を取り除いた環境で、作業ディレクトリではなく実行中の環境のディレクトリから起動する（解析中のリポジトリの `pip.py` を実行しない）

### Fixed

- `grift contribute` の同意後の案内を、実行できる手順だけにした。既定の `--door local` で作った下書きには提出 ID・PR 内のファイル名・meta 行を出さず、`--door public-pr` で作り直す手順だけを示す。`--purpose outcome-linkage` のように公開受け口に出せない purpose には、公開提出の案内を出さない。`--open` では、何をするか（fork への commit と push、最後のボタンは本人）を説明する。gh/git が使えない・失敗したときは、書き出したファイル（`--out` のパス）を `payloads/<年>/<提出ID>.json` として加え、`.meta.json` に meta 行を保存する手順を示し、push が済んだ後に失敗したときは手順ではなく PR 作成ページの URL を示す。ブラウザを開けなかったときも URL を示す（#49）。
- Context profile に初回/最終活動年とタグ頻度の分子・分母を表示する。活動スパンが 20 日未満の repo ではタグ頻度を年換算せず件数だけを表示する（JSON の値は変わらない）。手で編集した report.json を `grift report <file>` で描き直したとき、2 行が壊れた値で落ちず `not annualized (…)`・`not observed (malformed)` と表示する。日英 metrics-guide と report-schema の説明を同期する（#50）。
- `grift update` を実行中の pip/pipx 環境へ限定し、明示 check と更新後の版確認・失敗表示を整える。installer を `-P` で、`PYTHONPATH`・`PIP_*` を取り除いて、環境のディレクトリから起動する。HTTP 応答が途中で切れたときの `--check` は読める失敗になる（#51）。

### 既知の制約

3 つの PR の独立レビューで見つかり、0.9.2 では直していないもの。

- `grift contribute`（#49）
  - report-v1 の report では `--purpose` が黙って無視され、purpose ごとの door の制限が掛からない（report-v2 では掛かる）。0.9.2 では直しておらず、別に追っている
  - 手動提出の手順に表示するパスは `shlex.quote` した形のまま（ブラウザのファイル選択にそのまま貼れない）。一時ディレクトリの後片付けに失敗すると、成功と失敗の文言が両方出る
  - Windows の `cmd /c start` は URL の `&` をエスケープしておらず、終了コードで開けたかを判定するため、開けていても「could not open a browser」と表示されることがある（cmd.exe では未検証）
  - 同意の開示文の「用途」は、`--purpose outcome-linkage` の report-v2 でも reference-distributions と表示される
- 文脈プロファイルの表示（#50）
  - タグ頻度と actor_turnover の行は、report-v1 の Markdown（`grift analyze`・引数なしの `grift report`）にだけ出る。`grift repo` などの report-v2 の Markdown には出ない（0.9.1 から同じ。JSON の `context_profile` には入っている）
  - 手で編集した report.json の年換算値や単位の型は検査しない。`context_profile` 自体が文字列やリストのとき、`collaboration_class` が文字列のとき、極端に桁数の多い整数のときは、0.9.1 と同じく traceback で終わる
- `grift update`（#51）
  - installer を環境のディレクトリから起動するため、引き継いだ環境変数の相対パス（例 `PIP_CONFIG_FILE=.config/pip.conf`）は環境のディレクトリ基準になる。`pip.conf` の `[install] target=`（`[global]`・`prefix=`・`root=` も）で実行中の環境が変わらなかった場合は、更新後の版を表示して exit 0 になりうる（pip の実機では確かめていない）。uv で作った環境（pip が無い）では `No module named pip` で失敗する
  - installer の終了コードをそのまま返す。grift の終了コード表（1 = MISMATCH、3 = PARTIAL）と値が重なる
  - `shutil.which("pipx")` が相対パスを返す環境（PATH の先頭が `.`）では、表示と実際の実行がずれる。Windows の `shutil.which` が cwd を先に見る件は未検証
- テスト基盤: `tests/process_guard.py` が拒否するのは `os`/`subprocess` の入口のうちイベントを出すものだけ（`ctypes` の直接呼び出し、`_posixsubprocess.fork_exec`、`multiprocessing` の spawn/forkserver は対象外）。`test_cli_keyful_cosign_when_binary_is_available` はネットワークが切れていると落ちる（cosign の署名が外部に接続する可能性。未確認）

## [0.9.1] — 2026-10-28

人や案件について事実と違う数や読みが出うるところを直す patch release。コマンドは増えず、CLI フラグと
enum 値は変わらない。任意の key が増えるのは、project-v1 の `provenance.revision_completeness`（そこから作った
照らし合わせの `project_provenance` にも写る）と、identity を使って書いた collection の `repo-report.json` の
`provenance.identity_digest`（report-v2 に元からある任意の key）。公開 Forge 取得（provider-neutral Forge証跡、
GitHub/GitLab/self-managed、PARTIAL/resume）、attest / portfolio、contribution-v2 の契約、`暗黙 PyPI update check` を
持たない設計はいずれも 0.9.0 から変わらない。移行は `docs/migration-v091.md`、英語は `docs/en/migration-v091.md`。

JSON の値が変わるのは次の場面で、どれも 0.9.0 のリリースの後に洗い出した在庫にあったもの。

- `--as-of` を指定したとき、experience・test_cochange・rework も観測日（UTC）で切る。actor の activity の日も
  同じ UTC の日で数える（`grift repo` の activity は、まだ作者の現地の日付で数える）
- v2 レポートの `context_profile` の日付を UTC で数える。**ふつうのリポジトリでも変わりうる**: 作者の
  現地の日付と UTC の日付が違う commit（日本なら 0:00〜8:59）があると、`active_days_180d` などが
  同じレポートの `change_rhythm` と同じ数え方になる
- forge / tracker の export の窓を UTC の日付で読む（UTC より東の offset で書かれ、`[:10]` がたまたま Git の窓と
  合っていた export は `windows_not_equivalent` になる）
- 浅い clone の report-v2 の `limitations` の 1 文を、実際に `not_observed` にした値と、取得できた
  commit だけで数えた節を名前で並べる文にする
- 作者名が grift の付ける hash id（`actor_` と 16 進数）の形の人は、名前の slug ではなく自分の hash id で数える

`--as-of` なしで、HEAD より後の作者日付を持つ祖先（rebase・cherry-pick のあと）がレポートから外れる件は、
直し方を試したが外し、次の版に回した。観測日は 0.9.0 と同じく HEAD の作者日付の UTC の日付。

0.9.0 で保存した report（`analyze`・`actor`・`repo`）と照らし合わせは、0.9.1 の `verify` では定義版数が違うため
CANNOT_VERIFY に、リポジトリを観測した project report は定義版数の欄が食い違うため MISMATCH になる（要求だけの
project report は VERIFIED）。書き出した一式（`--out` の collection）は定義版数を見ない。`grift actor ID --as-of …
--out DIR` で、identity に同意の記録がある人の card を書いたものは MISMATCH（card の experience を観測日で切るように
なったため）、作者名が hash id の形の人がいる repo のものも MISMATCH、identity が読めなければ CANNOT_VERIFY に
なる。それ以外（`--all`・`--top`・`repo --actors` は `--as-of` 付きでも）は VERIFIED。どれも 0.9.1 で作り直せば
検算できる（実測は `docs/migration-v091.md`）。

### Added

- **`grift project` の JSON（project-v1）に `provenance.revision_completeness` を足した**（任意。
  `{shallow, promisor, complete}`、report-v2 と同じ形）。案件のリポジトリを渡したときだけ書く。浅い
  clone でないと分かれば、project の Markdown の範囲を「全履歴」と書く（0.9.0 は見分けられないので
  書かなかった）。`grift verify` はこの key も作り直して比べる
- **identity を使って書いた collection の `repo-report.json` に `provenance.identity_digest` を書く**
  （report-v2 の同じ key と同じ値）。`grift verify` に別の identity を渡すと、分け方が同じでも identity の違いとして
  MISMATCH を名指しする

### Changed

- **定義版数を `tep-v0.9.1-2026-10-28` に上げた**（REL-091）。上の JSON の値の変化に合わせたもの。版数だけを上げて
  定義版数を据え置くことはできない（golden の runner が `provenance.tool_version` の差を D3 として FAIL にし、
  承認には D4 が要る）。証跡（`evidence/v060/scenarios`・`scenarios-public`・`evidence/v070/benchmark.json`）を
  0.9.1 の source で作り直した。golden baseline は `gold-actor-partition-0007` として承認移行した（承認者
  human:teradakousuke、approved_at 2026-10-28T01:57:56Z）
- **identity の `canonical_id` に、grift が付ける hash id の形（`actor_` と 16 進数 12〜32 桁）を書けなく
  した**（exit 2。観測した値をメッセージに出す）。宣言した id が別の人の hash id と同じだと、その人の
  commit が宣言した人の数に入ることがあった。この形の id を使っている identity は、読める id に
  書き直す必要がある
- identity を読めない collection の `grift verify` は、MISMATCH（exit 1）ではなく CANNOT_VERIFY（exit 2）になる
- 照らし合わせの Markdown の「数字の読み方と限界」に、`grift report <alignment.json>` での描き直しは
  同意の記録を確かめないこと、保存した report から作った照らし合わせでは actor report も `grift verify` で
  確かめることを 1 行で書く

### Fixed

- **`--as-of` を指定しても、experience・test_cochange・rework が観測日のあとの commit まで数えていた**。
  test_cochange の 13 週の窓も HEAD の日から数えていた。どれも観測日（UTC）の終わりまでの commit と
  タグで数え、13 週の窓は観測日から数える。足した依存も観測日までの commit の分だけを数える。
  `--as-of` のときの actor の activity の日は、範囲を切るのと同じ UTC の日で数える。`--as-of` を指定しない
  ときは、これらの値は変わらない
- **v2 レポートの `context_profile` が作者の現地の日付で数えていた**。範囲は UTC の日付で切るので、
  同じレポートの中で `context_profile.active_days_180d` と `change_rhythm.active_days_180d` が
  食い違うことがあった。UTC の日付で数える。report-v1（`grift analyze`）は変えていない
- forge / tracker の export の窓の日付を、時刻の offset のまま `[:10]` で読んでいた。UTC の日付で
  読む（UTC より西で書いた窓に `--event-window` を合わせられなかった）
- 件名に 0x1f などの区切りに似た文字を含む commit を、`git log` の読み取りで落としていた
- git の設定 `log.showSignature=true` の環境で、署名の確認の行が commit のファイルの一覧に混ざっていた。
  grift が呼ぶ git に `log.showSignature=false` を付ける
- **浅い clone の report-v2 が「actor の合計は not_observed」と書きながら、surface・change_rhythm は
  取得できた範囲から observed で出していた**。`limitations` の文を、not_observed にした値と、取得
  できた commit だけで数えた節を名前で並べる文にした
- **作者名の slug が別の cluster の hash id と同じだと、解析が exit 2 で止まっていた**。hash id の形の名前の人は
  自分の hash id で数える
- **`grift verify <alignment.json> --repo --identity --project` が、照らし合わせの `project_id`・`mode`・
  provenance の多く・`limitations` を保存した JSON から写していた**（書き換えても VERIFIED になった）。
  `grift align --repo` と同じ関数で作り直して比べる。`--survival` / `--vendor-scan` / `--reference` で作った
  照らし合わせが必ず MISMATCH になっていたのも直した。`--actor-report`/`--project-report` と `--project` の
  両方を渡したときだけ、JSON の `subject.mode` でどちらの経路で確かめるかを選ぶ。照らし合わせの JSON は
  変わらない。保存した report から作った照らし合わせの検算と、`--event-window` で作った照らし合わせの repo の
  経路の検算は、まだ直していない
- `--as-of` を指定した actor の Markdown が、観測日までに付けたリリースの印（注釈付きタグ）の回数を
  書かなかった。role_profile の窓が観測日の終わりで切られているとき（0.9.0 以降の `--as-of`）は、
  回数と面談の問いを出す
- Markdown の「傾向」の行で、変更のペースの名前が 2 回続いていた（「変更のペース（変更リズム）:
  変更の間隔が観測される」にした）
- release tier の workflow（`v060-provider-live.yml`）が途中で失敗したとき、仮の FAIL 要約を
  `actions/checkout` が消していて、何も上げられなかった。仮の要約を checkout の後に書く
- テスト: `--as-of` の切り方（actor_cluster・13 週の基準・観測日その日・UTC）、東の朝の commit が
  窓に入るか、呼び名の表と見出し・傾向の名前・宣言の名前・観点の名前を含む文、JSON と Markdown の傾向の注記、
  照らし合わせの検算と契約の schema、project の節に役割の節が出ないこと、を固定するテストを足した
- docs: 照らし合わせの節の順に「案件側の宣言」を、`relationship.kind` の一覧に `not_proven` を
  足した（`docs/alignment-schema.md`）。`docs/export-schema.md`（日英）の日付の説明を直した

## [0.9.0] — 2026-10-26

記録から見える仕事の進め方を、平易な文と、面談で確かめたいことの問いにして、Markdown の先頭に
書く release。点数・順位・タイプ名は出さない（判断の根拠は `docs/adr/ADR-0002-trait-profile.md`、
移行は `docs/migration-v090.md`、英語は `docs/en/migration-v090.md`）。CLI フラグと enum 値は変わらない（schema key は照らし合わせの
subject に任意の 1 つが増える）。公開 Forge 取得
（provider-neutral Forge証跡、GitHub/GitLab/self-managed、PARTIAL/resume）、attest / portfolio、
contribution-v2 の契約、`暗黙 PyPI update check` を持たない設計はいずれも 0.8.0 から変わらない。

JSON の値が変わるのは次の 4 つの場面で、どれも人や案件について事実と違う数や読みが出うるところを
直したもの。

- 照らし合わせ（`align`、`align --team`）の JSON。向き（`relationship`）を、1 人の件数とチーム全体の
  件数の比ではなく、それぞれの中の割合どうしで決める。軸の窓・傾向の選び方・検証の宣言の単位も、
  実際に数えたものに合わせる
- `--as-of` を指定したとき、その日のあとの commit・merge・タグを `activity` と `role_profile` に
  数えない
- `--as-of` を指定しないとき、最後の変更の日を UTC の日付で取る（UTC より西で夕方に出した変更が
  数えから外れていた）
- identity に書いた人に commit が無いとき、同じ作者名の別人の commit を、その人の数に入れない

ほかに、照らし合わせの JSON（alignment-v1）の subject に、同意の記録を写す任意の key
`actor_consent` が増える（足すだけ。面談の問いはこの値と claimed があるときだけ出す）。

0.8.0 で保存した report（`analyze`・`actor`・`repo`）と照らし合わせは、0.9.0 の `verify` では
定義版数が違うため CANNOT_VERIFY に、project report は定義版数の欄が食い違うため MISMATCH になる。
書き出した一式（`--out` の collection）は定義版数を見ないので、`--as-of` を付けて作ったものと、
上の 4 つめの場面に当たるものだけが MISMATCH になる。どれも 0.9.0 で作り直せば検算できる
（実測は `docs/migration-v090.md`）。

### Added

- **actor・project・alignment の Markdown の先頭に、記録から見える進め方の文と、面談で確かめたい
  ことの問いを出す**（ADR-0002 段階 1）。actor は「変えた部分の区分（作業領域）」「変更のペース
  （変更リズム）」「テストの付け方（検証の形）」「関わり方」を、件数と期間を添えた文で書き、続けて
  「この記録では見えないこと」「面談で確かめたいこと」「数字の読み方と限界」「根拠」の表を置く。project は
  案件側の要望と、案件のリポジトリから見える進め方を書き、人ごとの数字は出さない。alignment は
  「要望と記録が重なっている点」「面談で確かめたい点」「案件側が書いていないこと（参考）」に
  並べる。0.8.0 の詳しい数字の節はその後ろに残る
- 文と問いは、公開した決定表（`docs/trait-profile.md`、`docs/en/trait-profile.md`）で JSON の数字から
  選ぶ。量で文を変えず、タイプ名を作らず、重なった項目の数を数えない。文は Markdown にだけ出し、
  JSON には入れない。決定表と定数は `tests/test_v090_trait_tables.py` で結んである
- 本人向けの文は、本人が名乗った ID（`attribution_state=claimed`）と同意の記録
  （`consent=recorded-explicit-consent`）があるときだけ出す。管理者が登録した ID、公開リポジトリ
  から推定したまとまり、同意の記録が無い ID、浅い clone の記録には、出していない理由を 1 文で
  書く。collection（`--all` / `--top`）には文を出さない。照らし合わせの問いも、本人が名乗った ID と
  同意の記録があるときだけ出す（下の Changed の `actor_consent`）
- 数が確かめられないときは書かない。`role_profile` の母数がほかの観点と違うとき、浅い clone の
  とき、`--as-of` を指定していてタグを付けた日が分からないときなどは、理由を書いて外す

### Changed

- **Markdown から「傾向の強さ」（`strength`）の行と、alignment の `relationship` の行を外した**
  （ADR-0002）。2 つのレポートを並べると、強い人・弱い人、合う人・合わない人に読めるため。
  見出し「傾向の強さと確からしさ」は「傾向の確からしさ」に、傾向の注意書きは「この傾向の表示は
  変わる可能性があります」になる。JSON は変わらない
- **Markdown の観点の呼び名を griftai.org にそろえた**。4 つの観点を、サイトと同じ「平易な言い方
  （サイトの用語）」で呼ぶ: 変えた部分の区分（作業領域）、変更のペース（変更リズム）、テストの付け方
  （検証の形）、関わり方（griftai.org は平易な言い方とサイトの用語に同じ語を使うので、見出しは
  「関わり方」だけ）。先頭の節の見出しと文、根拠の表の観点、詳しい数字の節の見出し、傾向の名前、
  案件の要望の項目名が変わる。JSON のキーと、JSON に入る固定文（`limitations` など）は変えない
  （その文には元の言い方が残る）。呼び名は `docs/metrics-guide.md` の表だけに置き、見出しとの一致を
  `tests/test_v090_site_names.py` で検査する
- **survival のサイトの訳語を「定着率」から「コードの新しさ」（Code recency）に改めた**。値は
  残った行の割合ではなく、いまのコードにある行が書かれてからどれだけ経っているかを 180 日を目安に
  重みを付けて平均した値で、1 に近いほど最近書かれた行が多い（「定着」とは逆の向きに読めた）。
  metrics-guide の対応表、README、`tests/test_v060_docs_parity.py` の `SITE_TERMS` を直した。
  griftai.org と cor-jp.com は別に直す
- **alignment-v1 の subject に `actor_consent`（任意）を足した**（T7、ユーザーの判断 2026-10-26）。
  `grift align` は actor report の同意の記録を、actor の本人向けの文と同じ関数
  （`actor_basis.consent_recorded`）で確かめ、あるときだけ `recorded-explicit-consent` を写す
  （公開 inferred には付けない）。照らし合わせの面談の問いは、claimed かつこの値があるときだけ
  出し、管理者が登録した ID と同意の記録が無い ID には理由を書く。`grift verify` は保存した値を
  信じず、actor report から作り直して比べる。JSON は key が 1 つ増える（足すだけ）
- **定義版数を `tep-v0.9.0-2026-10-26` に上げた**（REL-090）。上の JSON の値の変化と Markdown の
  変化に合わせたもの。証跡 4 件（scenarios / scenarios-public / benchmark.json / golden）を 0.9.0 の
  source で作り直す

### Deprecated

- alignment-v1 の `axes[].actor_tendency.strength` / `axes[].project_tendency.strength`。
  0.9.0 では JSON に残すが Markdown には出さない。次の schema 版で消す

### Fixed

- **`--as-of` なしのとき、UTC より西で夕方に作った HEAD が自分のレポートから外れていた**。
  観測日を HEAD の作者の現地の日付（`%ad --date=short`）で取り、範囲は各 commit の UTC の日付で
  切っていた。観測日も UTC の日付で取る。HEAD の現地の日付と UTC の日付が違うときだけ、
  `observation_date`・`git_window`・`change_rhythm` が変わる（JSON が変わる）。西の夕方は 1 日あとに
  なり、HEAD の UTC の日の commit がすべて数えに入る。東の朝（日本の 0 時〜9 時など）は 1 日まえに
  なる
- **identity に宣言した人に commit が無いと、同じ作者名の別人の commit がその人の role_profile に入っていた**。
  名前で作る cluster id は、commit のある identity の id とはぶつからないようにしていたが、commit の無い
  identity の id は空いたままで、別のメールの「Alice」が `alice` を名乗れた。宣言した identity の id は
  commit の有無にかかわらず予約する。そのとき別人の cluster id は名前ではなく hash になる。JSON は、
  その人の role_profile と experience の数、repo report-v2 の `actor_directory` の id、
  `partition_digest`、collection の card の id とファイル名が変わる
- **`--as-of` を指定しても、activity と role_profile が観測日のあとの commit・merge・タグまで数えていた**。
  surface・検証・間隔の節は観測日で切っていたので、同じレポートの中で数が食い違っていた。activity は
  観測日（UTC）までの自分の commit で数え、role_profile は観測日の終わりまでの commit とタグで数えて、
  窓の終わりを観測日にする。activity には `core_activity_period` も入り、`--identity` を付けた
  repo report-v2 の activity も変わる（JSON が変わる）。`--as-of` で書き出した collection の検算
  （`grift verify DIR`）も、同じ日付で数え直す。`--as-of` を指定しないときは今までどおり。
  experience は依存の読み取りに日付が無いので、まだ切っていない

次は、設計書 `docs/design/trait-profile-20261026.md` §1.4 に記録した 0.8.0 の食い違いの直し。
alignment-v1 の JSON（`relationship`、軸の窓、検証の宣言の単位、傾向）と、`align --team` の
JSON（検証の宣言の単位）、actor・project・alignment の Markdown が変わる。

`relationship` は値の意味が変わる（破壊的変更）。0.8.0 は件数どうしの比で、0.9.0 は範囲の中の
割合どうしで向きを決める。

- **`relationship` が 1 人の件数とチーム全体の件数の比で向きを決めていた**。`surfaces.*` と
  `verification.*` は、それぞれの範囲の中の割合（`surface_commit_share`、`test_type_share`）
  どうしで比べ、`"compared": "commit_share"` と、比べた割合（`actor_share` / `project_share`）を
  付ける。割合の母数が 20 に届かない側があれば `not_comparable`（`observed_unavailable`）。
  `change_rhythm.*` は 1 人とリポジトリ全体で母集団が違うので、常に `not_comparable`
  （`scope_not_equivalent`）にした
- **surface と検証の軸に 180 日窓が付いていた**。どちらも観測日までの履歴を数えているので、
  `actor_window` / `project_window` を `{"end": 観測日, "basis": "history_to_observation_date"}`
  にし、Markdown では「〜までの履歴」と書く。surface の傾向の window も同じにした。浅い clone なら
  取得できた範囲で、project-v1 にはそれが記録されないので、「全履歴」とは書かない
- **間隔の傾向が値に関係なく「定期的な変更提出」と出ていた**。`rhythm_tendency` の `value` を
  常に `rhythm_observed` にした（形は `basis` の数字が示す）。`strength` は固定の `moderate` の
  まま残る。strength は同じ 0.9.0 の別の変更で Markdown から外し、JSON では非推奨にする
- **surface の傾向の分母が一覧と違っていた**。file-change ではなく commit の割合
  （`surface_commit_share`）で選び、割合が未観測なら `not_proven` にする（0.8.0 は未観測の割合を
  0.0 と読み、同点で `test` が選ばれていた）。commit の割合では、本体とテストを一緒に変えた
  commit が両方に入るので、割合がいちばん大きい場所が 2 つ以上あるときも `not_proven`
  （`tied_top_share`）にし、同じ割合の場所を `tied` に並べる
- **検証の種類の宣言が `surface` と書かれていた**。`verification.*` の `declared.unit` を
  `verification-type` にした。同じ関数を使う `align --team` の `requirements[].declared.unit` も
  同じ値になる
- **Markdown に案件の題名が出ず、単位の名前が値に付いていた**（`payments-api id`、
  `backend, data surface-names`）。project と alignment の Markdown に題名を出し、種類を表すだけの
  単位名は Markdown では書かない（JSON は変えない）。題名が無い案件は「案件側が書いていません」と書く
- **日本語の Markdown で、選択性の注記だけが英語だった**。actor report と alignment の
  Markdown には同じ意味の日本語の文（`SELECTIVITY_NOTICE_JA`）を出す。JSON の `notices` は英語の
  固定文のまま。norms §6（日英）に日本語の文を足した
- **metrics-guide の survival の説明が実装と逆の読みだった**（「180 日後も残っている行の割合」）。
  `survival.py` のとおり、HEAD にある行の新しさの平均（τ=180 日、最大 40 ファイル）と書き直し、
  文書と定数を `tests/test_v090_v080_discrepancies.py` で結んだ。対応表から survival の節への
  リンクが切れていたのも直し、metrics-guide（日英）をリンクの検査（`tests/test_readme_entry.py`）に
  入れた

## [0.8.0] — 2026-10-25

面は増えない。公開面が約束する「点数や順位はつけない」「選んで出したことも受け取る側に
分かる」「量は誰でも作れる」を既定出力に揃える release。CLI フラグ・schema key・enum 値は
変わらない。公開 Forge 取得（provider-neutral Forge証跡、GitHub/GitLab/self-managed、
PARTIAL/resume）、attest / portfolio、contribution-v2 の契約、`暗黙 PyPI update check` を
持たない設計はいずれも 0.7.2 から変わらない。判断の根拠は
`docs/adr/ADR-0001-v08-no-volume-ordering.md`、公開面との突合は
`docs/GAP-site-vs-cli-v08-20261025.md`、移行は `docs/migration-v080.md`。

### Added

- **活動日数の膨らませ方を数値の隣に開示する**（ADR-0001 R4、GAP-site-vs-cli
  行 4）。`tep_core.v2_constants.ACTIVE_DAYS_INFLATION_LIMITATION` の 1 文
  （毎日 1 件の小さな commit で増え、1 日にまとめると減る。量や中身は見ない）
  を report-v1 のトップレベル `limitations`（新 optional key。`activity` の
  中に置かないのは P0 反証 `P0-legacy-activity-parity` が同ブロックを v0.5.9
  と同一に保つため）、report-v2 `activity.limitations`、report-v2
  `change_rhythm.limitations`、`align` の `change_rhythm.active_days_180d`
  軸の `limitations` と、それぞれの Markdown に固定で載せる。開示であって
  補正ではなく、値・比較結果・schema の必須項目は変えない（norms §7）。
  `verify` は `limitations` も再計算して比べる。同じ定義版数の build 間では
  report-v1 のトップレベル `limitations` と report-v2 の `activity.limitations` /
  `change_rhythm.limitations` が差として出る（PR #77 本文の実測）。release で
  `DEFINITION_VERSION` を上げた後は、0.7.x で保存した report は field 比較の前に
  定義版数の不一致で CANNOT_VERIFY になる（`verify.py` の定義版数検査）。
  `DEFINITION_VERSION` と `__version__` は release PR で上げる。
- 単体の actor report-v2 と alignment-v1 の `notices` に、提供者が選んだ 1 repo で
  あることを示す固定文 `SELECTIVITY_NOTICE`（norms §6）を常に載せる。Markdown の
  「言えること / 言えないこと」にも同じ文を出す。schema は `notices: array<string>`
  のため追加互換だが、`verify` は `notices` も再計算して比べるので 0.7.x で保存した
  actor report と alignment-v1 は 0.8.0 の verify で MISMATCH になる（release PR の
  `DEFINITION_VERSION` と migration で扱う）。文は英語で固定（両側が読む 1 文を
  collection の英語 limitation 文に揃えた決定。GAP 行 7 の日本語案は採らない）。
  collection の `repo-report.json`（kind=repo）と actor-card-v1 は対象外。

### Changed

- **`DEFINITION_VERSION` を `tep-v0.8.0-2026-10-25` に上げた**。版数への追随に加えて、
  actor-index / `actor_directory` の形（行順）と、actor report-v2 / alignment の
  `notices`、report-v1 / report-v2 の `limitations` の内容が変わるため。0.7.x で
  保存した report は 0.8.0 の `verify` で定義版数の不一致により CANNOT_VERIFY、
  collection は index の行順検査で MISMATCH になる（`docs/migration-v080.md`）。
- **証跡を 0.8.0 の source で再束縛した**: `evidence/v060/scenarios`（6 シナリオ。
  R01 / R02 の source は 2026-09-27 の bundle から復元）、`evidence/v060/scenarios-public`
  （PR tier 実走）、`evidence/v070/benchmark.json`（`--write`）、`benchmarks/v060/golden`
  （承認移行 `gold-actor-partition-0005`、承認者 human:teradakousuke）。
- **actor を列挙する既定出力の行順を actor id 順にした**（0.8.0 #1、ADR-0001 R1）。
  0.7.2 までは、`actor-index.json` / `actor-index.md` の行と selected card の
  列挙（`actor_artifacts.py` の `-len(commit_shas)` ソート）と、`grift repo` の
  report-v2 `actor_directory.actors`（`attribution.py` の同じソートをそのまま
  出力し、Markdown は先頭 50 行で切っていた = 事実上の上位 50 名表）の 2 箇所が
  観測 commit 数の多い順だった。注記「not a quality ranking」は宣言のまま、
  表の並びという実体は量で決まっていた。公開面の「点数や順位はつけない」と
  食い違うので並び順だけを直し、`commit_count` の値は分母付きの事実として
  残す。actor id は identity があれば canonical_id、無ければ `actor_<hash>`。`--top N` が選ぶ N 名は変わらない（量で選ぶ経路は 0.9 で
  廃止か改名をユーザーが判断する）。
  `grift verify DIR` は、行が actor id 順でない index、行順に従わない
  selection、最多 commit の集合でない `top` selection を digest 比較の前に
  拒否し、CLI の collection verify は writer と同じ `actor_summaries` で行を
  再構成する（0.7.x は verify 側に同じソートの複製があった）。**0.7.x で生成
  した collection は 0.8.0 の `verify` で MISMATCH になる**（複数 actor なら
  `actor index rows must be ordered by actor id …`、行が偶然 id 順でも
  `actor-index.md` の注記差で `actor index Markdown does not match verified
  JSON`）。release 時に `DEFINITION_VERSION` を上げ、migration に実測を載せる。

- **README を日英とも書き直し、PyPI の説明を英語にした**。冒頭で「何を出すか・何を
  出さないか・1 コマンドで試す」が分かる構成にし、版ごとの修正履歴は本ファイルと
  migration へのリンクだけにした。コマンドの詳しい使い方は `docs/usage.md` /
  `docs/en/usage.md`、指標の限界・参照用の位置・群のあいだの判別結果は
  `docs/validation.md` / `docs/en/validation.md` へ内容を移した。`pyproject.toml` の
  `readme` を `README.en.md`（リンクはすべて絶対 URL）に、`description` を評価に
  読めない 1 行に変え、`project_urls` に Homepage（griftai.org）・Documentation・
  Japanese README・Changelog・Source・Issues を揃えた。README を読む検査は移した先の
  文書を読むように直し、PyPI に出る README の相対リンク・`project_urls` の参照先・
  リンクの見出しを `tests/test_readme_entry.py` で検査する。CLI の出力は変わらない。
  （0.9.1 で `[0.9.0]` からここへ移した。実際に入ったのは 0.8.0 の wheel で、0.8.0 の
  Release 本文にも書いてある）

### Fixed

- **shallow clone 上で offline suite が `not our ref` / `not a tree object`
  で落ちる**。`tests/test_v070_benchmark.py` と
  `tests/test_v060_scenario_matrix.py` の registry 検証は、この repo 自身の
  履歴（`PINNED_OID`、runner binding の `commit_oid`）を `file://` で fetch
  して測る。`actions/checkout@v4` 既定の `--depth 1` で公開 repo を取得した
  消費側（grift-sales-poc run 40165305773、2026-10-25）にはその commit が
  無く、ローカル upload-pack の拒否が GitHub 側のエラーのように見えていた
  （GitHub 自体は同じ SHA を `git fetch` に返す）。shallow clone でその
  commit が無い場合だけ理由付き skip にし、full clone で pin が無い場合は
  従来どおり fail させる。検出関数は合成 repo の反証テスト付き。
  `scripts/v060_scenario_matrix.py` は registry の source binding 対象の
  ため触っていない（`fatal: not a tree object` の文言改善は再束縛を伴う
  次の release 作業へ）。

## [0.7.2] — 2026-09-07

面は 1 つも増えない。commit がまだ 1 件も無い actor に対して report が
1 つも出なくなっていた 0.7.0 回帰を直す patch release。CLI フラグ・出力
スキーマ・contribution-v2 の payload・attest / portfolio の契約はいずれも
変わらない。公開 Forge 取得（provider-neutral Forge証跡、
GitHub/GitLab/self-managed、PARTIAL/resume）も 0.7.1 から変わらない。
`暗黙 PyPI update check` を持たない設計も変わらない。

### Fixed

- **commit ゼロの actor で `grift actor` が exit 2 になる回帰**。0.7.0 /
  0.7.1 は `report-v2 validation failed: $.context_profile: must match
  exactly one allowed shape (matched 0)` だけを出して終わっていた。
  `docs/norms.md` は「入力不足・履歴なしは理由付き not_observed であり
  能力否定ではない」と定めるので、report ごと消えるのは規範違反である。
  公開 repo の publish run 34069987423 の `verify-release`「Unit and schema
  gates」で P0 反証スイートが 42 PASS / 1 FAIL
  （`P0-not-observed-not-absence` の「actorのcommitなし」）としてこれを
  捉えていた。

  原因は独立に 2 つある。

  1. `analyze.prepare_inputs` が per-commit path の読み込みを
     `origin.counts["tenant_unique"] > 0` で門番していた。
     `context_profile` は `analysis_scope: "repo"` を宣言する repo スコープ
     の層なのに、選ばれた actor に commit が無いというだけで repository
     自身の `language_composition` が
     `not_observed(commit_paths_unavailable)` に落ちていた。門番が実際に
     読み込みを飛ばしていたのは commit ゼロの場合だけなので、常に読む形に
     直した。用済みになった `scope` 引数は呼び出し 6 箇所ごと落とした。
  2. 契約カタログ `v060-contracts.schema.json` の
     `$defs.report_context_profile.language_composition` が `observed` 固定
     を宣言していた。builder は 268c0c5（「測れなかったものを 0 や
     クラッシュとして報告しない」）以降 `not_observed` を出しうるのに、
     カタログはその形を禁じたままだった。宣言と強制の片側だけが動いた
     状態で、兄弟 field（`test_file_ratio` ほか）と同じ oneOf に揃えた。

  実測: 1 commit の repo に commit ゼロの actor `empty` を足して
  `grift actor empty REPO --identity ID --format json` を実行すると
  rc=2 → rc=0。`change_rhythm` は 0.6.0 と同じく
  `{kind: not_observed, reason: no_actor_commits}` のまま。

- **人のコミットが 1 つも無い repo で `grift repo` が exit 2 になる欠陥**
  （0.6.0 から存在）。`context_profile` が
  `not_observed(no_human_commits)` になる器へ `resolved_human_actors` を
  後付けしていたため、どの shape にも当たらなかった。observed の profile に
  だけ被せる。

- **`grift export --scope tenant` が path 数を 0 と書く欠陥**。上の (1) と
  同じ門番のため、identity に載った人の commit が 0 件のとき、全 commit の
  `prod_paths_touched` / `test_paths_touched` が 0 になっていた。0.7.2 は
  実測値を書く。commit が 1 件でもある actor の出力は 0.7.1 と同一である。

- **live golden corpus（`TEP_GOLDEN=1 pytest -m golden`）の fixture が
  partial clone を作っていた欠陥**（製品コードの欠陥ではない）。
  `tests/test_golden.py::_ensure_clone` が `--filter=blob:none` で取得して
  いたため、`GIT_NO_LAZY_FETCH=1`（v0.6.0 のコアランタイム `7530e3b` で
  導入）の下では `git log --name-only` が
  `could not fetch <oid> from promisor remote` で落ち、G1-click の
  `test_cochange` が `not_observed(commit_paths_unavailable)` になっていた。
  golden の期待値は完全な履歴の値なので、期待値ではなく fixture を完全
  clone に直す。promisor cache と、中断された fetch が残した
  `tmp_pack_*` を持つ cache は作り直す。

### Changed

- **P0 反証スイートを `ci.yml` に入れた**。これまで publish.yml でしか
  走っておらず、0.7.0 と 0.7.1 は上の回帰を積んだまま出荷され、最初に
  気づいたのは tag を打った後の release run だった。新 job `p0-falsify` は
  publish.yml と同じ immutable pin（公開 v0.5.9 = `6711a3c`）を同じ
  env 名 `GRIFT_V059_ROOT` で checkout して走らせる。pin が 2 ファイルに
  散ったので `tests/test_publish_baseline_pin.py` が両者の一致を機械照合
  する。

- **`DEFINITION_VERSION` を `tep-v0.7.2-2026-09-07` に上げた**。版数への
  追随に加えて、commit ゼロの actor の `context_profile` の形が変わる
  （0.7.1 ではそもそも report が出なかった）ため。

## [0.7.1] — 2026-09-06

面は 1 つも増えない。公開 Forge 取得（provider-neutral Forge証跡、
GitHub/GitLab/self-managed、PARTIAL/resume）の 2 つの欠陥を直す patch release。
CLI フラグ・出力スキーマ・contribution-v2 の payload・attest / portfolio の
契約はいずれも変わらない。`暗黙 PyPI update check` を持たない設計も変わらない。

### Fixed

- **bot / app アカウントで `grift repo --actors --fetch-public` が exit 2 に
  なる欠陥**。GitHub の commit author が Bot / app installation
  （`Copilot`、`dependabot[bot]`、`renovate[bot]`、`github-actions[bot]`）の
  場合、`html_url` は `https://github.com/apps/<slug>` を指し、handle は
  角括弧を含む。0.7.0 はこの行にも public account を付けようとして
  `profile_url` が空の account を作り、actor 成果物の生成が
  `account '<provider>|<host>|<id>' needs a handle and profile URL` で
  落ちていた。fetch は 19 ページ coverage complete で成功しているのに
  report が 1 つも書かれない。

  **bot は 0.7.1 でも public account にしない。** これらの commit は
  `unlinked_commit_count` に数える。人の account が handle と canonical な
  profile URL を必ず持つ条件（`actor_artifacts._account_rows`）は
  変えていない。新しい payload キー・status 値・counter も増やしていないので、
  受け口（`tep-contributions`）の契約は不変である。実測: 公開 repo
  VOICEVOX を rev `c72a94cb` で収集すると rc=2 → rc=0、bundle の
  `sha_to_account` から account `198982749` が消える

- **切れた転送を検出せず、切れたまま JSON にしていた欠陥**。GitHub の
  commits ページは 1 ページ約 400KB あり、転送が宣言した長さに届かないまま
  終わることがある。実測で `Content-Length: 436443` に対し受信 372299 バイト、
  次の `read()` は即 `b""`。0.7.0 はこの切れた bytes をそのまま JSON として
  読み、`Forge response body is not valid UTF-8 JSON` という「Forge の応答が
  壊れている」形のエラーを出していた。実際は転送が途中で終わっただけである。

  0.7.1 は受信バイト数を `Content-Length` と照合し、足りなければ
  `ForgeTruncatedBodyError`（message に `truncated_body` /
  `content_length` / `received`）として扱う。**切れた body を JSON デコーダに
  渡さない。** そのうえで収集ループが同一 request を**最大 3 回**まで
  試す（backoff 0.5s / 1.0s）。使い切った場合は従来どおり
  `stop_reason: transport_error:ForgeTruncatedBodyError` で止まる。
  `TimeoutError` など他の transport error も同じ扱いになる。
  `Content-Length` を宣言しない chunked 応答は従来どおり EOF まで読む。
  1 ページあたりのバイト上限は hard stop としてそのまま残る。

  リトライ回数は bundle manifest に**書かない**。`public-evidence-v1` の
  page（`$defs.public_page`）は `additionalProperties: false` の閉じた
  オブジェクトであり、キーを足すことは patch release での契約変更に当たる。
  発生頻度は環境依存で、検収環境では 25 回中 2〜3 回、こちらの回線では
  145 回中 0 回だった

- **live gate が失敗の理由を残さない欠陥**。`scenario-execution-failed` /
  `resume-preflight-failed` は mismatch id だけを summary に残していたため、
  0.7.0 の release tier は上の exit 2 を「何かが失敗した」以上の情報なしに
  記録していた。例外クラス名と message 先頭 200 文字を `failure_detail` として
  残す。message は untrusted なので他の出力バイトと同じ sanitization に
  かけ、token やローカルパスを含む場合は `<redacted>` に落とす

### Changed

- 版数 0.7.1 / 定義版数 `tep-v0.7.1-2026-09-06`

## [0.7.0] — 2026-09-03

### Added

- **`library_context`**（actor scope）: 導入したライブラリが同梱の参照コーパスで
  どれだけ普及しているか。ライブラリを記述するのであって人を記述しない。
  不在は `absent_from_reference_corpus` であって希少の証拠ではない。
  ecosystem の n が 30 未満なら答えを出さない。バンド分けもしない
- **`grift align --team`**: 宣言された要求をチームが覆えているかを人数のみで出す。
  個人の測定値は匿名の最大値としても出ない。3 名未満は `not_observed`
  （`insufficient_team_size`）を返し、個人を特定しうる数を出さない
- **`outcome`**（`--outcome-declaration`）: git に写らない納品結果の申告経路。
  必ず `kind: "declared"` で、`observed` の分岐がスキーマに存在しない。
  `grift verify` は再計算しない。自己申告と第三者証跡を型で区別する
- **`grift contribute --purpose`**: 提出データの目的を提出者が選ぶ。
  無指定時は v0.6.0 と同じ意味
- **`scripts/v070_benchmark.py`**: v0.7.0 の主張を第三者が再実行できる形で測る。
  fixture は本リポジトリ自身の履歴の pin した commit から自前生成する

### Fixed

- **切り詰めた履歴を「リポジトリの実測値」として報告しない**。shallow クローン
  （`actions/checkout` の既定 `fetch-depth: 1` を含む）で 9 フィールドが
  truncation 由来の値を `observed` として申告していた。CI で生成した v0.6.0 の
  証跡は誤っている。promisor は degrade させない（全 commit を取得しており
  commit 数・日付・author は正確なため）
- `context_profile.scale` と `activity` が異なる母集団を持ちながら片方しか
  denominator note を持たなかった
- `grift contribute` の payload が denylist で組まれており、新しいトップレベル
  キーが既定で公開されていた。allowlist に転換
- 秘密検出が単語一致で誤拒否していた
- 範囲外タイムゾーン（`+518:00`）でのクラッシュ
- 測れなかったものを 0 として報告していた
- `time_phase` を本人の観測期間で三分割する
- **`verification_profile.test_type_share` を新設し、verification 軸の逆転を止めた**。
  `test_type_distribution` は commit 数しか持たず、type に対して床を宣言しても
  比較する share が無かった。`alignment._obs_share` は非ゼロの type すべてを
  `not_observed`、ゼロの type だけを `below_declared` にしていた（実際に手を
  動かした type が「未測定」と読める）。分母は「テストを触った commit 数」であり、
  各 type の share は独立に割るので **合計は 1 にならない**
- **`grift align --team` の入力を report-v2 に限定した**。`grift actor --out DIR` が
  書く `actor-card-v1` を受理していたが、card は surface 観測を持たないため
  全要求が `not_observed` になり、沈黙が「チームを測った結果」の形で出ていた。
  拒否時に report-v2 の作り方を示す
- **`grift verify` が `outcome` を比較しないことを明記した**。宣言 outcome には
  再計算する元が無く、verifier に宣言ファイルは渡されない。全 report の outcome が
  MISMATCH になっていたのを diff から外し、代わりに「**宣言を書き換えても verify は
  検知しない**」を report 自身の limitations に毎回載せる。「再計算しない」だけでは
  保護のように読めるが、実際は逆である
- **`--outcome-declaration` を `repo` / `actor` に限定した**。`project` / `align` は
  `report_outcome` を出さないため、フラグを提供するとファイルを受け取って何も
  読まず、outcome の無い report を返していた（「何も宣言されなかった」と読める）

### Changed

- **規範を 2 条項だけ改訂**。複数 actor 条項に `align --team` の例外を 1 つ追加し、
  目的拘束を提出者の選択に移した。§1 §2 §3 §4 §5 §6 §7、alignment no-verdict、
  保持期間、撤回手続き、推測リスク開示、profile 別アクセスは変更していない
- リリース整合性ゲートからバージョンリテラルを外した。移行文書のパスも
  version.py から導出する

### Notes

- v0.6.0 の面はすべて残る。`provider-neutral Forge証跡`（`GitHub/GitLab/self-managed`、
  `PARTIAL/resume`）、`attest / portfolio`、`contribution-v2`、
  `暗黙 PyPI update check` を持たない設計は v0.7.0 でも変わらない
- AI 同条件比較ゲートの判定は **PARITY**（4 軸中 2 勝 2 敗）。
  事前登録に従い SUPERIOR は宣言しない
- **offline 主張の範囲は Python プロセス層のみ**。`evidence/v070/benchmark.json` の
  `offline` は既定の解析経路が Python プロセスから socket を開かないことだけを
  測っている（`scope: "python_process_only"`）。**git subprocess の通信は測っていない**
  （`git_subprocess_network: "not_measured"`）。「grift はネットワークに触れない」という
  一般化の根拠には使えない
- **δ = -0.7871 は v0.7.0 では再現できない**。`validity-person-signal` の値は
  `role-profile-v1` の上で、同意ゲートより前に測ったものである。v0.7.0 は
  identity-v2 の `consent` + `authority` を記録した actor にしか `role_profile` を
  出さず、研究コーパスは公開 OSS contributor でその記録を持たない。再測定は
  本人に代わって同意を主張することになるため行わない
  （`reproducibility: "not_reproducible_on_this_version"`）

## [0.6.0] — 2026-08-31

### Added

- **Subject-first CLI**: `grift repo` / `grift actor` / `grift project` / `grift align`
- **report-v2**（repo / actor 証拠）。`observation_date` と `window_basis` を明示
- **project-v1** 宣言と観測を別セクション。`--init` は空 template のみ
- **alignment-v1** 軸ごとの comparison。総合点・順位・推奨は持たない
- surface / change_rhythm / verification / coordination 観測。role_lens は表示プリセット
- ローカル `tep-forge-export-v1` / `tep-tracker-export-v1`（API 接続なし）
- `change_rhythm` の gap 母集団を observation_date から 180 日窓に限定
- Markdown を非エンジニア向けの7節構成に。raw dict を出さない
- report-v2 validator が空の observed node を拒否
- **固定OID Actor partition**: 明示alias → 固定tree `.mailmap` → email →
  email欠落時nameの順でrepo-local clusterを確定し、公開account表示から分離
- **provider-neutral Forge証跡**: GitHub/GitLab/self-managed、SHA-1/SHA-256、
  full pagination、CAS bundle、offline replay、safe PARTIAL/resume
- **同意済みexperience / role**: rename/copy/re-add/delete、30/180日境界、
  release/tag、AI申告/human coauthorをversion付き四つ組で観測し、母数20未満を抑制
- **attest / portfolio**: OpenSSH/cosign detached signatureと受領者trust、
  明示subject bindingによる複数repo証拠台帳（score/rankなし）
- **contribution-v2**: aggregate / named-public / masked / rawをdoor別に分離。
  controlled HMAC sidecarとpublic intake allowlistを追加
- forge/tracker export-v2のprovider/host/project/OID/window/coverage bindingと
  不完全coverageのfail-closed検証
- 20種のclosed Draft 2020-12 schema、stdlib validator、schema mutation検査
- explicit package allowlist、runtime benchmark/schema assets、dirty-source package smoke

### Changed

- 測定コマンドの新入口は既定 `--format md`、既定では `.grift/` を作らない
- `analyze` / `report` / `verify` の暗黙 PyPI update check を廃止し、ネットワーク経路を明示的な `grift update --check` に分離
- `grift analyze --export` は解決後の scope を書く（省略時に `"None"` と出さない）
- `grift contribute` はreport-v1から既存v1を維持し、report-v2からprofile別v2を生成する
- 公開REST取得からcrawler用robots判定を除き、provider API terms/rate stateと
  固定tree licenseを別provenanceとして記録
- report-v2公開成果物をrepo report、actor index、選択cardへ分離し、
  population/partition/artifact digestを形式間で固定

### Compatibility

- `grift analyze` / `report` / `verify` / `contribute` の report-v1 意味は維持
- 明示パスの tenant default、裸 analyze の repo default は維持
- actor の `--export` と `--scope actor` は拒否
- report-v1 / export-v1は凍結互換を維持し、v0.6新schemaは未知キーを拒否
- GitLab commits APIにdocumented account linkageがない場合は推測せず
  `unsupported/not_proven`を維持

## [0.5.9] — 2026-08-25

### Changed（代表 UX フィードバック）

- **report.md の説明を項目ごと（行末）に配置**: セクション末尾への一括説明を廃止し、各値の行末に短い日英併記の gloss を直付け（origin 11分類・activity 5項目・test co-change・corrective/path retouch・survival・context 各行・test frameworks）。値と説明の距離がゼロになり、レポートを上から読むだけで各数値の意味が分かる
- **検収ゲート対応（提唱者4点）**: ①全 gloss の**単位一致**を機械強制（origin はコミット単位に統一 —「identityに一致しなかったコミット」等・行の単位と gloss の突合テスト）②gloss の**規範語ゲート**（良い/悪い/優れ/劣る/健全/理想等の混入ゼロをピン。解釈は metrics-guide 側のみ・rework の否定注記は維持）③**report.json は不変**（gloss は md のみ・render が dict を mutate しないことと verify が VERIFIED のままなことをテストで明示）④**Shared block は gloss なしと仕様明文化**（README 日英・metrics-guide に「簡潔さ優先、意味は本文行末 gloss が担う」の一行・gloss-free をピン）

## [0.5.8] — 2026-08-25

提唱者事前レビューの必須ゲート（A/B/C/D/E）+ 日英併記拡充。

### Changed

- **A: 無送信文言の精密化**: 全称 claim（「CLI は何も送信しません」等）を全公開物から除去し、スコープ化（「測定コマンドはネットワークに触れない / contribute は自動送信しない / --open は本人権限・本人 fork・最終ボタンは本人 / こちらへの自動送信は恒久にない」）。**claim整合テスト**が全称文言の再混入を CI で検知
- **report.md 全テンプレートを日英併記に**（読み方ガイド・共有ブロック1行・各節の意味行・lifecycle 説明・contribute 開示文・提出手順）
- **D: dev issue リンク張り替え**（persona-answers ×2・test_coverage ×1 → 公開 tracker 鏡 issue #7/#8 — 告けい第1波の 404 防止）
- **E: G1-click.toml 暫定ヘッダ注記**（公開コミットメタデータ由来・再現検証専用・削除依頼先明記。間接化本体は v0.6）

### Added

- **B: --open ガードレール**: ①フラグ無しでは git/gh サブプロセス不起動（spy 反証）②同意前 git 操作なし・非TTY+--yes無しは --open 付きでも exit 2（F-C1 整合）③push 先は本人 fork 限定（origin 拒否ガード）+ 同意文に「公開ドアです・アカウント名が表示されます・fork 自動作成」警告 ④gh/ブラウザ不在フォールバック。**push 前に intake と同一の schema+needle ローカル検査**（不合格は push させない）
- **C: manifest 競合の恒久解消**: 提出は payloads/<year>/<id>.json + <id>.meta.json の2ファイルのみ・manifest.jsonl は main 上で CI が生成（単一書き手・tep-contributions PR #3）。同時2PR反証で無衝突を実証

### テスト

- **F-1（タグ前検収）**: --open の gh 不在/失敗フォールバックURLを `compare/main...new`（不正）から**intake リポジトリ実在パスへ修正**。反証: フォールバックURLが `compare/` を含まないことのピン
- **F-2（タグ前検収）**: payload の `metrics.provenance.analyzed_commit_sha`/`analyzed_at` を README 日英・tep-contributions README 日英のフィールド一覧に明記（「SHA は中身を復元できない不透明値だが公開 repo では特定に使える」推測リスクと同旨の一行つき）。README.en の "manifest line committed" の古い言い回しを "meta file" へ修正
- test_v058_gates 12本（A claim整合×5対象 + B 4反証 + pre-push検査 + scoped必須 + F-1フォールバックピン）ほか

## [0.5.7] — 2026-08-25

代表実機レビュー（2026-08-25）の3問題（#49/#50/#51）を解消。

### Fixed

- **#49 追加: `grift contribute --open`** — payload と manifest 行をコミット済みのブランチを fork に push し（ユーザーの gh 認証・gh/git 必須）、ブラウザで PR 作成ページを開く。**残る操作は「Create pull request」ボタンのみ**。grift 自身のネットワーク送信なし（push は git 経由でユーザーの fork へ・最終ボタンはユーザーが押す）。gh がない環境はイントークリポジトリのページを開くフォールバック。実測: fork ブランチ `contrib/<id>` 作成・payload は intake validator 合格
- **#49 contribute の同意後行き止まり**: 同意（対話 yes または --yes）後にデフォルトで `.grift/contribution.json` を書き、**提出ID（MMDD-HHMM-hash8）・PR ファイル名・manifest 行（sha256 計算済み・コピー可能）・二枚扉の手順**を表示。CLI は引き続き何も送信しない
- **#50 出力値の読みやすさ**（context-v3）: `language_composition` の値を生カウントから**シェア（0-1・合計≈1）に修正**（unit が touch-share なのに値がカウントだった契約不一致バグ）／`actor_turnover` の `left` を **`last_active` に改名**（今年最終コミットの作者は退場していない）／`release_cadence` の単位を `releases/year` → `tags/year` に／report.md の言語構成をパーセント表記で表示

### Added

- **#51 `grift update`**: grift-cli 自身の明示的アップグレード（pipx 優先・フォールバック pip）。`--check` は PyPI メタデータの**読み取りのみ**（送信なし・無送信原則は不変）
- **#51 追加: アップデート通知** — 対話（TTY）実行の analyze/report/verify で新しいバージョンがあれば stderr に1行表示（PyPI メタデータの読み取りのみ・`GRIFT_NO_UPDATE_NOTICE=1` で非表示・CI/非TTYでは出ない）
- **report.md の数値に平易な意味を1行添付**（test co-change / rework / survival / context / lifecycle の各節に「何を測るか」の日本語1行・lifecycle の2観測には変数名の直後に平易説明）

### テスト

- 同意後のデフォルト書き込み+ガイド行（manifest 行の sha256 が実ファイルと一致）／シェア合計≈1／`left` 廃止／markdown パーセント／`update --check`

## [0.5.6] — 2026-08-23

公開後検収で発見の仕様記述↔実挙動の矛盾 3 件（D-1/D-2/D-3）を解消するホットフィックス。

### Fixed

- **動詞の意味を確定: `analyze` = 表示（stdout）・`report` = 記録（`.grift/`）**。README 日英の 2 語動詞表の analyze 行（「`.grift/` を生成」と誤記）を訂正
- **D-3b**: 裸 `grift analyze` の既定スコープを **repo** に統一（パス明示の従来モードは既定 tenant のまま不変）
- **D-3a**: `grift report --scope {repo,tenant}`（既定 repo）を追加
- D-2 文書: report の help「default: ./out」誤記を `.grift/` に訂正・docstring/examples を動詞意味確定版に更新
- **errata（0.5.5 の記載について）**: 0.5.5 の README/EVIDENCE に「裸 `grift analyze` が `.grift/` を自動生成する」との記述があったが、実挙動は stdout 出力のみ（`.grift/` は `grift report` が作る）。本版で文書をバイナリに合わせ、動詞意味を上記のとおり確定した
- CHANGELOG の受け口 URL 表記を tep-contributions に統一

### Added（報告規律・恒久）

- **「wheel 実測」節の各 claim には実行コマンドと生ログを添付する**（0.5.5 で裸 analyze の claim が公開 wheel で再現しなかった件の再発防止）

### テスト（反証）

- 裸 analyze が `.grift/` を作らず stdout へ出すピン / 裸 analyze の scope=repo ピン / パス明示の既定 tenant 維持ピン / 裸 report が `.grift/` を書き scope=repo のピン / `report --scope tenant` のピン / help 文言の golden（`./out` 残存なし）

## [0.5.5] — 2026-08-23

UX 統一（2語動詞 + `.grift/` 出力）+ contribute 受け口の実運用化 + 全ドキュメント日英対応。

### Changed

- **基本操作はすべて `grift <動詞>` の2語で完結**: `grift analyze`（対象=カレント・出力=`.grift/`）・`grift report`（常に HEAD を再分析）・`grift verify`（`.grift/report.json` をカレントリポで再計算）・`grift contribute`（`.grift/report.json` から payload 組立）。明示指定は従来どおり引数で
- **出力先を `.grift/` に統一**（旧 `./out`・`.grift-out` は読み取り互換のみ）。`.gitignore` への `.grift/` 追加を推奨・リポ標準 `.gitignore` に同梱
- Action の作業ディレクトリも `.grift/` へ・既定ピン 0.5.5

### Added

- **contribute 受け口リポ [grift-contributions](https://github.com/Cor-Incorporated/grift-contributions) を開設**: README（日英）・CONTRIBUTING・schema 検証 CI（`tep-contribution-v1`・メール形状拒否・禁止キー検査）。`grift contribute` の確認文が提出先と手順を明示
- **全公開ドキュメントの英語版を `docs/en/` に追加**: norms / metrics-guide（v2・帯規約・インベントリ・関連ツール節を含む完全英訳）/ report-schema / export-schema / identity-schema / corpus-protocol / coverage-map / persona-answers
- 読み方ガイド v2（帯規約の統一定義・全観測インベントリ・関連ツール節・表記確定）

### Removed

- publish-testpypi ワークフロー（TestPyPI シークレット不在による恒久失敗のため削除）

## [0.5.4] — 2026-08-23

`grift report` の stale 出力問題を解消 + 表示の版残存を一掃。

### Fixed

- **`grift report`（引数なし）は既存の `./out/report.json` があっても常に現在の HEAD を再分析**する（提唱者実測で検出: 旧仕様は既存 JSON を再表示し、2コミット目以降の SHA が古いまま残った — 自己証明の信頼性を損なう重大な問題として処理）。再分析なしの再レンダリングは引数指定時のみ
- README 日英: Action 使用例を `@v0.5.4` へ・**PyPI 欄を版に依存しない表記に変更**（「最新 0.5.2」等の古い版番号が残り続ける問題を構造的に解消）・`grift report` を「初回の簡単導線」として条件付きで説明（主 CTA は `grift analyze . --scope repo --out ./out` を維持）
- action.yml 既定ピンを 0.5.4 へ

## [0.5.3] — 2026-08-23

UX 改善（代表フィードバック）+ 公開 README の整合。

### Changed

- **`grift report`（引数なし）= そのディレクトリを分析して `./out/report.{json,md}` を自動作成**（`out/` がなければ作る）。引数を渡した場合は従来どおり既存 JSON からの再レンダリング（再分析なし）
- `grift contribute`（引数なし）は `./out/report.json` → `.grift-out/report.json` → `./report.json` を自動探索。無ければ「先に `grift report` を」と案内
- GitHub Action の使用例を `@v0.5.2` ぼ更新・「本公開は別ゲート」注記を公開済み表示に更新（README 日英）

### Fixed

- hygiene 除外リストに内部調査文書プレフィックス（SMOKE / REREVIEW / RELEASE-REHEARSAL / INTERNAL-PILOT）を追加

## [0.5.2] — 2026-08-23

基準の憲法（norms / reader's guide / verify）+ 文脈層（context_profile v2・lifecycle-v2）+ corpus v2026.11 + contribute。

### Added

- **norms.md v1**（7条 ja/en + 保持・削除条項）: 「TEP 準拠」の使用条件を定義。README 日英からリンク
- **reader's guide**: 全 report.md 末尾に「この数値でしてはいけない判断」節を自動同梱（テンプレート固定・LLM 不使用）
- **`grift verify`**: report.json を記録 provenance で再計算し全フィールド突合（VERIFIED / MISMATCH / CANNOT_VERIFY・exit 0/1/2）。改ざん検出の反証テストつき
- **context_profile v2**（裁定 §4/§5）: 16観測（collaboration_class / language_composition / dependency_manifests 等・定義版管理）。`resolved_human_actors` は bot・upstream 除外後の定義（push-copy fork 反証テストで上流混入排除を実証）
- **lifecycle-v2**（密度基準）: 一次出力 = `days_since_last_human_commit` + `active_days_180d`（クラスに常に併記）。帯 dormant≤2 / maintained 3-11 / active≥12。informed-by-pilot-1 を開示。180日沈黙+直近1日 fixture の反証テスト
- **共有ブロック**（`shared_block`）: report.md 冒頭に 3-5 行のコピペ要約（norms 1 行版つき）
- **`grift report`**: 既存 JSON から md を再レンダリング（再分析なし）
- **GitHub Action**（観測のみ）: `grift-cli` ピン install → STEP_SUMMARY に共有ブロック・artifact upload・PR コメントは明示 opt-in のみ。action-dogfood で自リポ動作保証
- **`grift contribute`**: 明示的 opt-in 提出 payload 組み立て（repo スコープ集計 + context クラス級 + 定義版のみ。canonical_id/メール/パス/repo 名/activity は構造的除外）。**CLI は何も送信しない（7禁止⑦）**。F-C1: 非 TTY + `--yes` なしは exit 2 で拒否・`--yes` でも開示文 + payload 全文表示（同意の痕跡）
- **corpus v2026.11**: admission 70 件（C33/D29/B8・narratable は機械実測で C=14/D=14 — 目標 30 に対する不足を逐語記録）。分布 test co-change n=68 / corrective n=101（deciles 収録・values 非同梱）。層別は active n=34 のみ発行・他は `context_stratum_too_small`
- `docs/coverage-map.md`（21問→観測の表）・`docs/persona-answers.md` 判別引用更新・`--reference-version`（旧 v2026.09 は不変で選択可能）

### Changed

- README 日英の判別節を v2026.11 逐語へ全面更新: **A vs D separated（δ=0.9198）を筆頭に、A vs C は fail_tier2 に転回**（基準 5f2665e 不変・転回をそのまま公開）。旧 separated 根拠の残存 0 を CI が機械強制
- CLI 既定の参照分布を v2026.11 に

## [0.5.1] — 2026-08-22

WP-P1e 二層契約 + Golden v2 第1波。Grift 本体統合（WP-G1）の unblock マイルストーン。

### Added

- export-v1（`--export <dir>`・opt-in）: commits.ndjson / actors.json / export-meta.json。生メール・生 author 文字列ゼロ出力。per-actor 品質指標は恒久禁止（`docs/export-schema.md`）
- `docs/report-schema.md`: report-v1 凍結（追加互換）・純stdlib検証器 `tep_core.schema.validate_report`
- golden G6〜G13 増設（計13本・上限内）: AI共著（claude-code）・引き継ぎ（axios）・dormant（co）・polyglot（pyscript）・テンプレ派生（scvi-tools）・solo（kilo）・founder（httpx）・日本語圏（voicevox）
- `golden/coverage.md` カバレッジ行列 + HOLE 機械検出（issue 紐付け強制）
- `docs/persona-answers.md`: 敵対レビュー21問の実数値実演集（転記数値は CI が golden 期待値と機械突合）
- パリティ検算レシピ（export-schema.md）+ 逐語実行テスト
- 終了コードと stdout 純度規約（README 日英）

### Fixed

- F-P10-3: identity loader が空・@含有・重複 canonical_id を受理し生メールが export に漏れる producer gap を修正。`CANONICAL_ID_PATTERN`（`^[a-z0-9][a-z0-9._-]{0,63}$`・版管理）で `IdentityValidationError`（CLI は exit 2・export 未書き出し）。schema 文書と実装は逐語一致テストで固定。性質テスト「exit 0 ⇒ export 内 `@` 0 バイト」

### Changed

- `schema_version` を `tep-report-v1` から `report-v1` へ改名（凍結前の最後の変更）

## [0.5.0] — 2026-08-22

定義Bの節目（`--scope`・参照分布 v2026.09・解釈層）。行レベル rework は v0.6 予約のまま。

### Added

- `--scope tenant|repo`。tenant は証拠、repo はプロセス観測と参照分布。混ぜると `ScopeMismatchError`
- 参照分布 v2026.09（repo スコープ）。n<30 の指標は位置を出さない
- survival（`--survival`、τ=180日）。参照分布は v2027 予定
- 公開コーパス pin（A/B/C/D、SHA 固定）。リーグテーブルは同梱しない

### Changed

- `corrective_rework_rate` を evidence_claim から観測専用へ降格（件名規約依存の交絡）
- git log の非 UTF-8 を `errors="replace"` で落とさない
- コマンド名を `grift` に確定（method=TEP / tool=grift）。旧 `tep` エントリは置かない
- PyPI 配布名を `grift-cli` に確定（公開操作は人間ゲート）
- H-5: 母数<20 では ratio と十分位を両方出さない（`insufficient_population`、件数の生表示のみ）

### Discriminant (verbatim from `corpus/DISCRIMINANT-v2026.09.md` Run 2)

- `test_cochange A vs D` → `inconclusive_small_n`
- `test_cochange A vs C` → `separated`
- `corrective_rework A vs C` → `fail_tier2`

## [0.1.1] — 2026-08-22

origin 語彙の P0 修正（検収合格 SHA `e954b16`）。ローカルタグ `v0.1.1` は未 push。v0.5.0 に一本化するかは代表判断。

## [0.1.0] — 2026-08-21

origin / activity の決定論的レポート。ゴールデン G1–G5。LLM なし。
