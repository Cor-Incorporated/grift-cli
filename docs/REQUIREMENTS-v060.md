# Grift CLI v0.6.0 要求・反証・証跡台帳

最終更新: 2026-08-31（第4回・横断完了監査）。これは v0.6.0 の release 判定 SSOT である。
旧 `HANDOVER-v060-completion-20260830.md` と
`HANDOVER-v060-public-actor-integrity-20260830.md` のGO/受入表現はsupersededとし、
コードの存在や過去の成功ログだけでは本台帳をPASSにしない。現在の閉鎖項目、
優先順位、受入条件は `docs/V060-CLOSURE-LEDGER-20260831.md` を正とする。

現判定は **NO-GO**。第2回時点の「PR_READY 相当」と、第3回時点の
「ローカル実装・反証・実repo行列・package・golden・既存CIは緑」という表現を撤回する。
横断監査で発見済みの技術・契約・証跡欠陥36件と人間ゲート6件を固定し、監査時点のForge focused
testは33 passed / 4 failed、blind pilotはready 0 / blocked 14である。既存scenario、
package hash、exact-head note、live provider結果は旧sourceの履歴であり、final sourceの
証拠ではない。全原子要件と36件の発見済み欠陥の閉鎖、final clean SHAの全gate、
remote exact-head、必要な人間ゲート
が揃うまで`PR_READY`、`RELEASED`、`LIVE_EVIDENCE`、`ISSUE_CLOSEABLE`へ進めない。

> **2026-09-01 訂正:** 上記36件は全原子要件ではなく、発見済み欠陥の件数である。
> 承認計画の全項目を原子要件へ分解する独立網羅監査で未割当候補が見つかったため、
> 「要求を全て洗い出し済み」という主張を撤回する。未割当0・弱い受入条件0の
> 一対一表を確定するまで、欠陥修正の進行数を要求網羅率として扱わない。

以下の第3回レビュー表と要求表は「実装箇所と過去の検査」を残す追跡表である。
現在状態は各行の `REOPENED` / `FINAL_VERIFICATION_PENDING` と閉鎖台帳を優先する。

## レビュー指摘（2026-08-31）と対応

| # | 深刻度 | 指摘 | 対応 | 状態 |
|---|---|---|---|---|
| R1 | CRITICAL | intake validator が score/hire/verdict・偽 digest・任意 measurement を受理 | digest完全一致・allowlist閉包・判断語彙全面拒否・生数値拒否・poison負例固定（tep-contributions PR #5）。本体と受理側のimmutable SHAをsibling checkoutし、8ケースをsocket deny下で実行 | IMPLEMENTED / sender最終SHA・built-wheel・process egressはREOPENED（REL-06） |
| R2 | HIGH | 公開inferred actor を「本人証拠ビュー」と誤表示・alignment が無条件で同意identity注意 | 5状態（public inferred / self-claimed / admin-authorized / explicit nonconsent / fail-closed unknown）をJSON・Markdown・stderrで分離。本人向け文言はclaimedだけ、CLIは同意・本人性を証明しない | IMPLEMENTED / final focused・full再計測待ち |
| R3 | HIGH | SSOT 自身が NO-GO なのに報告が PR_READY と矛盾 | 本ヘッダで撤回。blind pilot は pre-release gate のまま（post-release への変更はプロダクトオーナー判断） | ADDRESSED |
| R4 | MEDIUM | 通常CIはmerge refのみで、PR headそのものの実行証跡がなかった。sdist hashはrun-specific | 独立`exact-pr-head` jobがPR head SHAを明示checkoutし、actual=expectedを検査して同じ非golden suiteを実行する。さらに同SHAを`repo --actors --rev`で自己観測し、`verify`往復とdigest付きartifactをupload。通常jobのmerge-ref検査とは分離。hash確定はPyPI再取得のみ | REOPENED: golden/action/packageまで同一exact headへ束縛（REL-04） |
| R5 | MEDIUM | action-dogfood がcomposite actionを実際に呼んでいなかった | read-only jobが`uses: ./`、`install-source: checkout`、`comment: false`で実呼出しし、report/shared-blockとguard ledgerを検査・uploadする。PR write tokenを使う`comment: true`とPyPI pin canaryは別のtrusted/post-publish gate | REOPENED: report/Markdown/shared block artifact不足（REL-05） |
| R6 | LOW | PR 全差分の whitespace 検査が失敗（3件） | 修正済み。`git diff --check merge-base..HEAD` が exit 0 | FIXED |

## 状態語

`NOT_STARTED` / `IN_PROGRESS` / `IMPLEMENTED` / `LOCALLY_VERIFIED` /
`NOT_PROVEN` / `PR_READY` /
`MERGED` / `RELEASED` / `LIVE_EVIDENCE` / `ISSUE_CLOSEABLE` を区別する。
人間ゲートが残る項目は、ローカル成功後も `NOT_PROVEN` と併記する。

## 要求トレーサビリティ

| ID | 要求 | 実装・schema | 反証 scenario | 状態 |
|---|---|---|---|---|
| ACT-01 | 固定 OID の repo-local primary-author partition。provider は partition を変更しない | `attribution.py`; actor index/card schemas | 同一email異名、同名異email、partial/full digest一致 | REOPENED（ACT-02、SEC-09、REL-01/10） |
| ACT-02 | fixed tree の `.mailmap` と明示 alias だけで複数emailを統合 | `attribution.py`; `identity.py` | mailmap統合/分離、working-tree mailmap無視 | REOPENED（ACT-05） |
| ACT-03 | SHA-1/SHA-256 generic OID と credential-free repo scope digest | provenance + schemas | SHA-256合成repo、userinfo remote | REOPENED（ACT-01） |
| FORGE-01 | provider-neutral GitHub/GitLab adapter、固定OID、全pagination | `forge.py`; `public_fetch.py` | GitHub/GitLab fixture、5/62 pages | REOPENED（SEC-03/04/09、REL-01/10） |
| FORGE-02 | public bundle CAS、sanitized request/body digest/rate/coverage、0600 | public-evidence schema | token/header/cross-origin Link、1-byte tamper | REOPENED（SEC-01/02/04/07/08） |
| FORGE-03 | replay/verifyはsocketなし。0/1/2、partial=3 | `verify.py`; CLI | offline socket refusal、missing/body/manifest tamper | REOPENED（SEC-03/05/06/10） |
| OUT-01 | `repo-report.*`、`actor-index.*`、`actors/*`の全数/選択数/digest一致 | actor collection schemas; ID directory output=`explicit`; consent-gated detail再計算 | all/top/id排他、path/symlink/unregistered file、自己整合detail改ざん | REOPENED（REL-10）: verifyは8/8拒否したがalignが同じ8改ざんを8/8受理。入力時full collection検証の修正中 |
| ID-01 | identity-v2 email hash、XOR、actor間重複・未知key拒否、v1 read互換 | `identity.py`; identity-v2 schema | plaintext/hash混在、不正hex、重複 | REOPENED（ACT-07） |
| ID-02 | v0.6 subjectのidentityは明示fileまたは固定repo treeだけ。CWD/working-tree混入なし | `identity.py`; subject/verify loaders | 別repo+CWD負例、fixed repo/explicit正例、checkout改ざん | REOPENED（ACT-02/07） |
| EXP-01 | rename/copy/re-add/delete、30/180日、tag、AI/human coauthorを固定定義で計測 | `experience.py`; fixed-tree `ai-identity-v1` | 境界時刻、email/hash AI正例、未宣言human、working-tree AI無視 | REOPENED（ACT-02/03/04） |
| EXP-02 | denominator<20抑制、explicit `verified|claimed` + `consent=recorded-explicit-consent` 以外 not_observed（CLIは記録を検証し、現実の同意・本人性を証明しない） | identity/experience/role schemas | n=19/20、state/authorityのみ、inferred/external/unresolved、identityなし/public actor | REOPENED（ACT-07、REL-08/09） |
| ROLE-01 | domain/work-type/time/process の4次元だけ。score/fit/rankなし | `role_profile.py` | 禁止語彙・算術・期間三等分 | IMPLEMENTED / FINAL_VERIFICATION_PENDING（REL-08/10） |
| ATT-01 | canonical statement + detached SSH/cosign、受領者trust必須 | `attest.py`; attest schema | statement/report/signature/policy/repo改ざん | REOPENED（DATA-08）。keyless OIDCはHUM-03 |
| PORT-01 | context×role×period×evidence台帳。宣言/attestだけで主体結合 | `portfolio.py`; portfolio schema | 2repo、digest/duplicate/subject改ざん | REOPENED（DATA-07） |
| CON-01 | aggregate/named-public/masked/raw と door allowlist | `contribute.py`; contribution-v2 schema | public masked/raw、raw email、unknown key | REOPENED（DATA-01/04/05/06、REL-06） |
| CON-02 | masked HMAC key file/FD、32 bytes、permission、controlled sidecar | `contribute.py` | arg/env漏洩、cross-repo linkage、sidecar欠落 | REOPENED（DATA-01/02/03） |
| EXT-01 | forge/tracker export-v2はprovider/host/project/OID/window/coverage bound。repo/actorはprovider-neutral eventを集計し、actorはcanonical ID完全一致だけ。trackerは閉じたstate/link/duration遷移 | `forge.py`; `tracker.py`; `analyze_v2.py`; export/report schemas | v1・別repo・混合source、duplicate/missing/nonfinite/broken link/negative・不一致duration/out-of-order拒否、nonempty repo/actor/project/align | IMPLEMENTED / FINAL_VERIFICATION_PENDING（REL-10） |
| SCH-01 | 新規v0.6 schemaはclosed Draft 2020-12、stdlibとjsonschema cross-check | `schemas/*.json`; `schema.py` | unknown key/mutation corpus | REOPENED（SEC-05、REL-03/10） |
| GOLD-01 | v0.5 report-v1 19件凍結、新runnerはCLI実行、全fixture hash登録 | golden runner/manifest | missing/unregistered/hash mismatch、D0-D4 | REOPENED（REL-03/04/10） |
| PKG-01 | version.py SSOT、sdist/wheel allowlist、runtime assets resources読込 | `pyproject.toml`; package smoke | dirty sentinel、member/secret scan、clean venv | REOPENED（REL-02/04/10）。確定hashはtag→PyPI再取得後のみ |
| NET-01 | 測定時の暗黙update checkなし | CLI | urlopenを例外化したanalyze | IMPLEMENTED / FINAL_VERIFICATION_PENDING（REL-10） |
| DOC-01 | README日英/norms/guideに境界と価値翻訳 | docs | claim/schema/version consistency | REOPENED（REL-07/09）。公開collection許可と単一Actor限定のnorms矛盾は `7564d1d` で修正、final全claim parity待ち |
| REL-106 | v1.1.0 のリリース版数と定義版数を上げる。`__version__` = 1.1.0 / `DEFINITION_VERSION` = tep-v1.1.0-2026-12-26 / `VERIFICATION_DEFINITION_VERSION` = verification-v1.1-2026-12-22。数十〜百件規模の実ワークスペースにおける `grift me` 出力肥大化（約 4,500 行）を解消する 6 要件を実装する: ① `grift me` 既定出力を 1 画面（40〜70 行目安）のコンパクトサマリへ刷新し浅い clone 時の `# TEP 証拠レポート` 噴出バグを修正、② 全件比較表・CSV・JSON・ボイラープレート全体 1 回化詳細レポート・`--from` 再整形を提供する `grift output` サブコマンド新設、③ `-x/--exclude` カンマ区切り glob・`.griftignore`・親フォルダ走査時の linked worktree 既定除外（`--include-worktrees`）・`--min-commits`・`grift help` と 4 グループ整理ヘルプ、④ 作業領域要約における `other` 主語回避＋`place_other_note` 補足文、⑤ `--feedback-sheet` の 15 項目上限キャップ（既定 OFF・`--feedback-all` で全件）、⑥ `grift contribute --dry-run` のリポジトリ直接オンザフライ確認と親フォルダ・`person-v1` 誤指定時の具体コマンド案内。既存 JSON スキーマ契約および `grift verify` 検算互換性を維持し、証跡 4 件（scenarios / scenarios-public / benchmark.json / golden）を 1.1.0 の source で再束縛する | `version.py`; `action.yml`; CHANGELOG; `README.md`; `README.en.md`; `docs/migration-v110.md`; `docs/en/migration-v110.md`; `docs/trait-profile.md`; `docs/en/trait-profile.md`; `src/tep_core/checkouts.py`; `src/tep_core/trait_tables.py`; `src/tep_core/trait_profile.py`; `src/tep_core/trait_sections.py`; `src/tep_core/report_v2.py`; `src/tep_core/feedback_sheet.py`; `src/tep_core/person_render.py`; `src/tep_cli/me_cmd.py`; `src/tep_cli/output_cmd.py`; `src/tep_cli/options.py`; `src/tep_cli/__main__.py`; `tests/test_v110_me_output_ux.py` | 1 画面コンパクトサマリ（<=75 行・浅い clone 非噴出）・`grift output`（table/csv/detail 1 回ボイラープレート/json+`grift verify`/`--from`）・`-x` glob / `.griftignore` / worktree 除外 / `--min-commits`・`other` 主語回避・`--feedback-sheet`<=15 キャップ & `--feedback-all`・`grift help`・`grift contribute --dry-run` 導線の反証テスト、実 `~/Developer` 全リポジトリでの実測、および golden/scenarios/benchmark 4 証跡の再束縛 | LOCALLY_VERIFIED（1.1.0 マイナーリリース束。証跡 4 件を 1.1.0 の source で再束縛し、golden baseline を `gold-actor-partition-0017` として承認移行） |
| REL-105 | v1.0.3 のリリース版数と定義版数を上げる。`__version__` = 1.0.3 / `DEFINITION_VERSION` = tep-v1.0.3-2026-12-25 / `VERIFICATION_DEFINITION_VERSION` = verification-v1.1-2026-12-22。実ワークスペース（100+ リポジトリ・`.worktrees`・`.dsh_work` 等の隠し作業ディレクトリ・partial clone / promisor remote 混在）での `grift me` クラッシュと大規模モノレポ遅延を根本修正する: `checkouts.is_promisor_repo` / `has_hidden_relative_segment` による完全クローン・非隠しパス優先と重複排除後の再命名、単独 partial clone / 読み取り失敗リポの横断探索時安全スキップ、`find_checkouts` における既発見リポ内部 `.worktrees` 非降下と重複通知要約、`experience_collect.collect_dependency_introductions` の `git cat-file --batch` バッチ高速化（出力値完全同一）。証跡 4 件（scenarios / scenarios-public / benchmark.json / golden）を 1.0.3 の source で再束縛する | `version.py`; `action.yml`; CHANGELOG; `README.md`; `README.en.md`; `docs/migration-v103.md`; `docs/en/migration-v103.md`; `src/tep_core/checkouts.py`; `src/tep_cli/me_cmd.py`; `src/tep_core/experience_collect.py`; `tests/test_v103_me_resilience.py` | 隠しディレクトリ内 partial clone vs 通常完全クローン優先・単独 partial clone の安全スキップ・リポ内部 `.worktrees` スキップ vs `.worktrees` ルート直接指定・重複通知要約の反証テスト、実 `~/Developer` 全リポジトリ（157 プロジェクト）での `grift me` 完走実測、および `dependency`/`experience` 全 108 テストの完全互換検証。版数変更のみの tree で golden runner が D3/D4 で FAIL | LOCALLY_VERIFIED（1.0.3 パッチリリース束。証跡 4 件を 1.0.3 の source で再束縛し、golden baseline を `gold-actor-partition-0016` として承認移行） |
| REL-104 | v1.0.2（1.0 系初の安定版正式リリース）のリリース版数と定義版数を上げる。`__version__` = 1.0.2 / `DEFINITION_VERSION` = tep-v1.0.2-2026-12-24 / `VERIFICATION_DEFINITION_VERSION` = verification-v1.1-2026-12-22。`grift me` の親フォルダ自動横断探索（`.git` を持たない作業フォルダや worktree 集約フォルダでの自動再帰探索・リポジトリ内サブディレクトリでの `git rev-parse --show-toplevel` ルート解決・親フォルダ探索時のローカル `user.email` フォールバック）、単一リポジトリ固定フラグ `--single`（`-s`）、同一履歴の代表選定におけるメイン作業木優先（`checkouts.is_linked_worktree`）、Markdown 出力末尾へのフィードバックシート既定有効化（`--no-feedback-sheet` で省略可、`--feedback-sheet` 互換維持、JSON/`grift verify` 非影響）、および PyPI 安定版導線・旧版からのアップグレード手順整備を行う。証跡 4 件（scenarios / scenarios-public / benchmark.json / golden）を 1.0.2 の source で再束縛する | `version.py`; `action.yml`; CHANGELOG; `README.md`; `README.en.md`; `docs/usage.md`; `docs/en/usage.md`; `docs/migration-v102.md`; `docs/en/migration-v102.md`; `src/tep_core/checkouts.py`; `src/tep_cli/options.py`; `src/tep_cli/me_cmd.py`; `tests/test_v102_me_workspace_discovery.py` | 親フォルダ（`.git` なし）でのカレント実行＋ローカル `user.email` フォールバック＋既定フィードバックシート＋`grift verify`、位置引数親フォルダ＋`--exclude`、linked worktree よりメイン作業木優先、サブディレクトリ実行＋`--single`＋`--no-feedback-sheet`＋エラー拒否の反証テスト。版数変更のみの tree で golden runner が D3/D4 で FAIL | LOCALLY_VERIFIED（1.0.2 安定版リリース束。証跡 4 件を 1.0.2 の source で再束縛し、golden baseline を `gold-actor-partition-0015` として承認移行） |
| REL-103 | v1.0.2a2 のリリース版数と定義版数を上げる。`__version__` = 1.0.2a2 / `DEFINITION_VERSION` = tep-v1.0.2a2-2026-12-22 / `VERIFICATION_DEFINITION_VERSION` = verification-v1.1-2026-12-22。`paths.classify_commit_test_role` を SSOT として `cochange.py` / `verification_profile.py` / `timeline.py` 間のコミット分類（`production_commits`・`cochanged_commits`・`test_only_commits`・`test_touching_commits`）を統一し、`report-v2` の `verification_profile` へ `production_test_cochange` を追加する（`fix_with_test_pairing` の `population`/`sample_size` 整合を含む）。`trait_hypotheses.py` のテスト併修仮説（`tests_with_changes` ≥ 30% / `tests_apart` ≤ 5%）および本文・根拠表（`trait_tables.py` / `trait_profile.py` / `trait_evidence.py`）の判定・表記を縦軸テーブルと同一の `cochanged / production_commits`（母数 ≥ 20）へ統一し、単独テスト変更との混同を解消する。証跡（scenarios / scenarios-public / benchmark.json / golden）を 1.0.2a2 の source で再束縛する | `version.py`; `action.yml`; CHANGELOG; `docs/migration-v102a2.md`; `docs/en/migration-v102a2.md`; `src/tep_core/paths.py`; `src/tep_core/cochange.py`; `src/tep_core/verification_profile.py`; `src/tep_core/timeline.py`; `src/tep_core/trait_hypotheses.py`; `src/tep_core/trait_tables.py`; `src/tep_core/trait_profile.py`; `src/tep_core/trait_evidence.py`; `tests/test_v102a2_test_cochange_consistency.py` | テスト分離（58 件: 0/28=0%, test_only=23）・同一コミット併修（60 件: 32/34=94%, test_only=2）・境界ケース（文書＋テスト単独・小標本 < 20・`fix_with_tests` 実発火・`--anonymize`＋`grift verify VERIFIED`）の反証テストおよび `docs/trait-profile.md` 日英双方向照合。版数変更のみの tree で golden runner が D3/D4 で FAIL | LOCALLY_VERIFIED（1.0.2a2 プレリリース束。証跡 4 件を 1.0.2a2 の source で再束縛し、golden baseline を `gold-actor-partition-0014` として承認移行） |
| REL-102 | v1.0.2a1 のリリース版数と定義版数を上げる。`__version__` = 1.0.2a1 / `DEFINITION_VERSION` = tep-v1.0.2a1-2026-12-22。構造化ファクトシート（`[複合観測]`/`[単一観測]`/`[横断観測]`、語彙ゲート）、`--disclosure-level` の JSON 非開示置換（`withheld_by_disclosure_level` と `usage_terms.json_retains_all_observations`）、`--anonymize` の決定論的匿名化、`change_granularity`（inclusive R-7 四分位数・母数 20 未満抑制・`file_change_mode`）、`grift me --feedback-sheet`（複合・単一・横断の全観測対象）、`contribute --dry-run` の既定除外を実装する。`role_profile` は v0.6.0 契約（`not_observed` 時に `numerator` 不含）を維持する。`DEFINITION_VERSION` を上げる根拠は版数追随と JSON スキーマ（`change_granularity`・`withheld_by_disclosure_level`・`anonymization`）および Markdown 出力形式の変更。証跡（scenarios-public / benchmark.json / golden）を 1.0.2a1 の source で再束縛する | `version.py`; `action.yml`; CHANGELOG; `src/tep_core/granularity.py`; `src/tep_core/sanitize.py`; `src/tep_core/feedback_sheet.py`; `src/tep_core/self_view.py`; `src/tep_core/report_v2.py`; `src/tep_core/disclosure.py`; `tests/test_v102_*.py` | 構造化語彙・匿名化・開示レベル置換・変更粒度・フィードバックシートの各反証テストと `grift verify` 検算。版数変更のみの tree で golden runner が D3/D4 で FAIL | LOCALLY_VERIFIED（1.0.2a1 プレリリース束。証跡 3 件を 1.0.2a1 の source で再束縛し、golden baseline を `gold-actor-partition-0013` として承認移行） |
| REL-100 | v1.0.0 系のリリース版数と定義版数を上げる。最初は alpha の `__version__` = 1.0.0a1 / `DEFINITION_VERSION` = tep-v1.0.0a1-2026-12-06。版の形は `RELEASE_VERSION_PATTERN`（X.Y.Z と任意の aN・bN・rcN）が正で、schema・publish.yml の tag の判定も同じ形を使う。面は `grift me`（複数の repo、person-v1、`grift verify DIR --repos`）が増え、本人向けの 1 枚に特性の仮説（ADR-0005）と見られる傾向（ADR-0007）、`grift repo` の Markdown に公開リポジトリの中での位置（ADR-0004）を出す。`grift me` で対象（この repo / 指定 / `--all`）と期間（直近の割合 / 全期間 / `--since`）を選び、同じ履歴を 1 回だけ数え、取り込み方と持ち込みの手がかりを出す（ADR-0008）。bot の見分け方に GitLab の形を、件名の参照に `!123` を足し、`ORIGIN_DEFINITION_VERSION` = origin-v1.2-2026-12-06、`COORDINATION_DEFINITION_VERSION` = coordination-v1.1-2026-12-06 に上げる。`grift verify` と `grift repo --rev` の取り出しで、解析する repo の smudge filter と `core.fsmonitor` を止める。report-v2 の JSON の項目は増えない（合成 repo の repo report の差は tool_version と definition_version の 3 項目だけ）。`DEFINITION_VERSION` を上げる根拠は版数追随（golden の承認に D4 が要る）と、Markdown の出力の形が変わること。証跡（scenarios / benchmark.json / golden）を 1.0.0a1 の source で再束縛する。シナリオは元の repo が無くなった R01・R02 を外して 4 本 | `version.py`; `action.yml`; CHANGELOG; `docs/migration-v100a1.md`; `docs/en/migration-v100a1.md`; `src/tep_core/revision.py`; `src/tep_cli/me_cmd.py`; `src/tep_core/person.py`; `src/tep_core/timeline.py`; `src/tep_core/patterns.py`; `src/tep_core/trait_hypotheses.py`; `src/tep_core/person_window.py`; `src/tep_core/checkouts.py`; `src/tep_core/workflow.py`; `src/tep_core/copycheck.py`; `tests/test_v097_*.py`; `tests/test_v100_*.py` | 各変更の片側変異が red（取り出しの安全設定を外す、目安を docs だけ変える、版の形を片側だけ変える、person-v1 の数値を書き換えて verify）。版数だけを上げた tree で golden の runner が D3 で FAIL | MERGED（PR #35 で main にマージ、merge commit 0b5ac05。公開は 2026-12-07（PyPI 05:33Z、tag v1.0.0a1、GitHub の pre-release）。release 段階の provider live gate は run 47755125499、publish は run 47756356877 で成功。`feat/grift-097-self-first` で scenarios `--replace` 4/4 PASS、`scripts/v070_benchmark.py --write` self-contained 6/6 hold。golden baseline は `gold-actor-partition-0012` として承認移行した（承認者 human:teradakousuke、approved_at 2026-12-06T10:19:27Z、要求 REL-100。dry-run の drift は D3×1 tool_version / D4×2 definition_version、D0-D2 = 0）） |
| REL-092 | v0.9.2 のリリース版数と定義版数を上げる。`__version__` = 0.9.2 / `DEFINITION_VERSION` = tep-v0.9.2-2026-10-30。面は増えず、Docker での実行（#115）、`contribute` の同意後の案内（#49）、context profile の活動年とタグ頻度の根拠（#50）、`update` の更新先の限定（#51）を出す。JSON の値と形は変わらない（合成 repo の repo report の差は tool_version と definition_version の 3 項目だけ）。`DEFINITION_VERSION` を上げる根拠は版数追随（golden の承認に D4 が要る）。証跡 4 件（scenarios / scenarios-public / benchmark.json / golden）を 0.9.2 の source で再束縛する | `version.py`; `action.yml`; CHANGELOG; `docs/migration-v092.md`; `docs/en/migration-v092.md`; `tests/test_docker_build_inputs.py`; `tests/test_ux49_contribution_handoff.py`; `tests/test_ux50_context_display.py`; `tests/test_ux51_update.py` | 各 PR の片側変異が red（`.dockerignore` の許可行を外す、`-P` を外す、`--check` の早期 return を外す）。版数だけを上げた tree で golden の runner が D3 で FAIL | LOCALLY_VERIFIED（release 束。証跡 4 件を 0.9.2 の source で再束縛した。golden baseline は `gold-actor-partition-0008` として承認移行した（承認者 human:teradakousuke、approved_at 2026-10-30T13:17:31Z、要求 REL-092。dry-run の drift は D3×1 tool_version / D4×2 definition_version、D0-D2 = 0。承認後の golden runner は PASS）） |
| REL-091 | v0.9.1 のリリース版数と定義版数を上げる。`__version__` = 0.9.1 / `DEFINITION_VERSION` = tep-v0.9.1-2026-10-28。面は増えず、0.9.0 のリリースの後に洗い出した在庫の J2・J3・J4・J8、M1〜M8（M3 を除く）、LOW の L5〜L12・L14〜L19 を直す。JSON は、`--as-of` のときの experience・test_cochange・rework・activity の日、v2 の `context_profile` の日付（UTC）、forge / tracker の export の窓、浅い clone の `limitations`、hash id の形の作者名の id で値が変わり、project-v1 に `provenance.revision_completeness`、collection の `repo-report.json` に `provenance.identity_digest`（任意）が増える。`DEFINITION_VERSION` を上げる根拠は版数追随（golden の承認に D4 が要る）に加えて、これらの値と形が変わること。証跡 4 件（scenarios / scenarios-public / benchmark.json / golden）を 0.9.1 の source で再束縛する | `version.py`; `action.yml`; CHANGELOG; `docs/migration-v091.md`; `docs/en/migration-v091.md`; `tests/test_v091_as_of_rest.py`; `tests/test_v091_east_morning_window.py`; `tests/test_v091_shallow_json.py`; `tests/test_v091_identity_ids.py`; `tests/test_v091_alignment_verify.py`; `tests/test_v091_dates_utc.py`; `tests/test_v090_site_names.py`; `tests/test_v090_markdown_without_strength.py`; `tests/test_v090_trait_profile.py`; `tests/test_v090_trait_units.py`; `tests/test_v090_namesake_cluster.py`; `tests/test_v090_history_wording.py`; `tests/test_v090_scenario_window_utc.py`; `tests/test_v060_provider_live_workflow.py` | 各 PR の片側変異（`--as-of` の切り方を外す、`revision_completeness` を比べない、hash id の形を通す、保存した subject・provenance を写す、現地の日付に戻す、呼び名の表だけ変える、仮の要約を checkout の前に戻す）が red。版数だけを上げた tree で golden の runner が D3 で FAIL | LOCALLY_VERIFIED（release 束 `chore/release-v091`。private registry `--replace` 6/6 PASS・source_drift 0・`--verify-registry` PASS（partition_digest は 0.9.0 と一致）、public registry PR tier verdict PASS 3/3 かつ `--verify-registry --digest-only` PASS、`scripts/v070_benchmark.py --write` self-contained 6/6 hold。golden baseline は `gold-actor-partition-0007` として承認移行した（承認者 human:teradakousuke、approved_at 2026-10-28T01:57:56Z、要求 REL-091。dry-run の drift は D3×1 tool_version / D4×2 definition_version、D0-D2 = 0。承認後の golden runner は PASS） |
| REL-090 | v0.9.0 のリリース版数と定義版数を上げる。`__version__` = 0.9.0 / `DEFINITION_VERSION` = tep-v0.9.0-2026-10-26。面は増えず、actor・project・alignment の Markdown の先頭に進め方の文と面談の問いを出し（ADR-0002 段階 1）、Markdown から strength と relationship を外す。JSON は、alignment の relationship の決め方、`--as-of` のときの activity と role_profile、`--as-of` なしの観測日、宣言した identity に commit が無いときの cluster id の 4 つの場面で値が変わり、alignment-v1 の subject に同意の記録の `actor_consent`（任意）が増える。Markdown の 4 つの観点の呼び名を griftai.org にそろえ、照らし合わせの面談の問いは claimed かつ同意の記録があるときだけ出す。`DEFINITION_VERSION` を上げる根拠は版数追随に加えて、これらの値と出力の形が変わること。証跡 4 件（scenarios / scenarios-public / benchmark.json / golden）を 0.9.0 の source で再束縛する | `version.py`; `action.yml`; CHANGELOG; `docs/migration-v090.md`; `docs/adr/ADR-0002-trait-profile.md`; `docs/trait-profile.md`; `tests/test_v090_trait_tables.py`; `tests/test_v090_trait_profile.py`; `tests/test_v090_markdown_without_strength.py`; `tests/test_v090_v080_discrepancies.py`; `tests/test_v090_history_wording.py`; `tests/test_v090_role_profile_as_of.py`; `tests/test_v090_observation_date.py`; `tests/test_v090_namesake_cluster.py`; `tests/test_v090_site_names.py`; `tests/test_v090_alignment_consent.py`; `tests/test_v090_scenario_window_utc.py` | 各 PR の片側変異（決定表の docs だけを変える、量で文を選ぶ、`--as-of` で切らない、現地の日付に戻す、slug の予約を外す）が red | MERGED（release/v0.9.0 = PR #97 で main にマージ、merge commit 50d9ad9。公開は 2026-10-26T22:51Z、公開 repo main 8d62f42 / tag v0.9.0。golden baseline は `gold-actor-partition-0006`） |
| REL-080 | v0.8.0 のリリース版数と定義版数を上げる。`__version__` = 0.8.0 / `DEFINITION_VERSION` = tep-v0.8.0-2026-10-25。面は増えず、actor を列挙する既定出力の行順（actor-index / actor_directory）を actor id 順にし、actor report-v2 / alignment の notices に選択性の固定文、report-v1 / report-v2 の limitations に活動日数の膨らませ方の開示文を載せる（ADR-0001 R1 / R4、norms §6）。`DEFINITION_VERSION` を上げる根拠は版数追随に加えて、これらの出力の形と内容が変わること。証跡 4 件（scenarios / scenarios-public / benchmark.json / golden）を 0.8.0 の source で再束縛する | `version.py`; `action.yml`; CHANGELOG; `docs/migration-v080.md`; `docs/adr/ADR-0001-v08-no-volume-ordering.md`; `tests/test_v080_actor_index_order.py`; `tests/test_v080_selectivity_notice.py`; `tests/test_v080_inflation_limitations.py` | 各 PR の片側変異（ソートを 0.7.x に戻す / 注記・開示文を外す）が red | LOCALLY_VERIFIED（release/v0.8.0 = PR #79 で main にマージ、merge commit ff60792。証跡 4 件を 0.8.0 の source で再束縛し、golden baseline は `gold-actor-partition-0005` として承認移行した。実測は `docs/migration-v080.md` の CI 節） |
| REL-072 | v0.7.2 のリリース版数と定義版数を上げる。`__version__` = 0.7.2 / `DEFINITION_VERSION` = tep-v0.7.2-2026-09-07。面は 1 つも増えず、commit ゼロの actor で report が 1 つも出なくなっていた 0.7.0 回帰（`$.context_profile` が oneOf のどの形にも当たらない）を直す patch release である。`DEFINITION_VERSION` を上げる根拠は版数追随に加えて、commit ゼロの actor の `context_profile` の形が変わること（0.7.1 ではそもそも report が出なかった）。あわせて P0 反証スイートを ci.yml に入れ、publish.yml と同じ baseline pin であることを機械照合する | `version.py`; `action.yml`; CHANGELOG; `docs/migration-v072.md`; `.github/workflows/ci.yml`; `tests/test_v072_empty_actor.py`; `tests/test_publish_baseline_pin.py` | P0 反証スイート 43/43（0.7.1 は 42/43）; 片側変異 3 件（`prepare_inputs` の門番復元 / catalog の `language_composition` 固定復元 / ci.yml の pin 改変）がいずれも red | LOCALLY_VERIFIED（P0 43/43 rc=0、`test_v060_release_consistency.py` green、private registry `--verify-registry` rc=0 PASS、public registry PR tier verdict PASS かつ `--verify-registry --digest-only` rc=0、live gate summary `--verify-summary --expected-tier pr --expected-source-commit` VERIFIED、`scripts/v070_benchmark.py` self-contained 6/6 hold、`scripts/package_smoke.py` rc=0、intake parity VERIFIED 8/8。**golden baseline の migration は人間ゲート未通過**。dry-run の drift は D3×1 tool_version / D4×2 definition_version、D0-D2 = 0 で `baseline_update: forbidden_automatic`。`v060_golden.py` の `_HUMAN_APPROVER` が `human:` / `committee:` 以外の承認者を拒否するため、`scripts/v060_golden_baseline.py --case actor-partition --approve --requirement REL-072 --migration-id gold-actor-partition-0004 --approved-by human:<承認者> --approved-at <RFC3339>` を人間が実行するまで `test_v060_golden_runner.py::test_runner_executes_repo_and_verify_cli` は red） |
| REL-071 | v0.7.1 のリリース版数と定義版数を上げる。`__version__` = 0.7.1 / `DEFINITION_VERSION` = tep-v0.7.1-2026-09-06。面は 1 つも増えず、公開 Forge 取得の 2 つの欠陥（bot / app アカウントで exit 2、大きな commits ページの読み残し）を直す patch release である。golden baseline の drift は版数文字列 3 行のみで、観測値は 1 つも変わらない | `version.py`; CHANGELOG; `docs/migration-v071.md` | golden runner の drift 分類（D3×1 tool_version / D4×2 definition_version、D0-D2 = 0） | LOCALLY_VERIFIED（`test_v060_release_consistency.py` green、PR tier live gate verdict PASS、`scripts/v070_benchmark.py` self-contained 6/6 hold、intake parity VERIFIED 8/8。**golden baseline の migration は人間ゲート未通過**。`v060_golden.py` の `_HUMAN_APPROVER` が `human:` / `committee:` 以外の承認者を拒否するため、`scripts/v060_golden_baseline.py --case actor-partition --approve --requirement REL-071 --migration-id gold-actor-partition-0003 --approved-by human:<承認者> --approved-at <RFC3339>` を人間が実行するまで `test_v060_golden_runner.py::test_runner_executes_repo_and_verify_cli` は red） |
| REL-070 | v0.7.0 のリリース版数と定義版数を上げる。`__version__` = 0.7.0 / `DEFINITION_VERSION` = tep-v0.7.0-2026-09-03。golden baseline の drift は版数文字列 3 行のみで、観測値は 1 つも変わらない | `version.py`; CHANGELOG; `docs/migration-v070.md` | golden runner の drift 分類（D3×1 tool_version / D4×2 definition_version、D0-D2 = 0） | LOCALLY_VERIFIED（`test_v060_release_consistency.py` green、`scripts/v070_benchmark.py` self-contained 6/6 hold、監査 13 件対応済み（BLOCKS 4 / SHOULD 5 / NOTE 4）、統合 branch `feat/v070-integrated`） |
| GRIFT-01 | 0.5.1 chainと0.6利用契約を#65/#2055へ一件ずつreadback | issue comments | URL/body/readback | REOPENED（REL-11）。既存comment bodyは旧状態のため最終SHA後に同じcommentを更新 |

## schema・互換性の不変条件

- report-v1 / export-v1は追加互換。既存キー・値・意味を変更しない
- v0.6新規成果物はDraft 2020-12のclosed schema。schemaが定義したmap slot以外の
  未知キーを拒否する
- strict Actor collectionは`repo-report.*`、`actor-index.*`、`actors/*`、
  `collection-manifest.json`を分離し、既存出力先を上書きしない
- `verify`は保存public evidenceまたはActor collectionをnetworkなしで検証し、
  `0=VERIFIED`、`1=MISMATCH`、`2=CANNOT_VERIFY`、安全な取得途中停止を`3=PARTIAL`
  とする
- GitHub/GitLabはprovider-neutralな固定OID/export契約で扱い、GitLabのdocumented
  account linkage欠落を検索推測で補わない
- 明示network経路はpublic fetch/resume、`update --check`、`contribute --open`、
  cosign keylessだけ。測定時の暗黙update checkを設けない

## 実repo scenario matrix

各リンク先の `scenario-result.json` に fixed OID、repo/actorの full/selected n、
merge basis、partition digest、window、coverage、所要時間、JSON/Markdown SHA-256、
verify結果を記録する。次表は判定と主要な反証値の要約である。
期待値との不一致は「ツール誤り」「旧期待値誤り」「source drift」のいずれかへ
一次証拠で分類し、期待値に合わせる実装はしない。

> **再実行ゲート（2026-08-31・第4回監査）:** 下表の数値は旧sourceで取得した
> historical evidenceであり、現在のfinal証拠ではない。current sourceは監査時点で
> dirty、既存local/public scenarioは異なるsource treeへ束縛されているため、
> `REL-01` と `REL-10` が閉じるまで全行を `STALE_SOURCE` とする。raw provider bodyは
> 引き続きcommit対象外である。

| ID | repo / fixed OID | PR gate | 実測状態 |
|---|---|---|---|
| R01 | BenevolentDirector `a650ffa6b5921b93fcc32398ab01e0043ce962ec` | local | STALE_SOURCE: historical 3994=2607+1387、Actor 3。repo/actorだけの証拠で、tenant本人experience/roleはconsent/authority回答待ち（HUM-01） |
| R02 | grift-landing-blueprint `7efd09e22d06caa813149af891ae2001bebf6cb4` | local | STALE_SOURCE: historical 54=34+20、Actor 2 |
| R03 | grift-cli `fa9bc317cc0ac1953ed09cbab11d3de2232c2fb0` を depth 20 で shallow クローンした自己完結 fixture | local | LOCALLY_VERIFIED: PASS、33=20+13、Actor 1、`revision_completeness.shallow=true`。depth 依存 8 フィールドが `not_observed/history_incomplete` に degrade することを assert（`evidence/v060/scenarios/R03-shallow-history/scenario-result.json`）<br>旧版は外部 repo `claude-code-skills` の shallow 状態に依存しており、別作業でその repo が unshallow された時点で再現不能になった。OID と depth を pin した自前クローンに置き換えて外部依存を除去した |
| R04 | grift-cli baseline `fa9bc317cc0ac1953ed09cbab11d3de2232c2fb0` + exact PR head | local | baselineはSTALE_SOURCE。旧exact-head directoryはhistorical/non-final noteであり、final exact-headはCI artifactだけを正とする |
| R05 | cloudflare/cloudflare-os `4f42d625a994a7bff4a3091a6b06897ab2e4d79c` | GitHub full | STALE_SOURCE: historical API 667、human 663=438+225、bot 4、Actor 18。final sourceで再取得待ち |
| R06 | vite `e2b597de0ef14598901703f5aa52f8c962007d02` | forced partial | STALE_SOURCE: historical 1 page/100 of 9642。forced-partial 2-run負例とfinal source再取得待ち。provider fullはHUM-02 |
| R07 | VOICEVOX `c72a94cbcf501be054a239446c7eb8cf53be34b4` | release full | STALE_SOURCE: historical Git 1899=1810+89、Actor 118。provider fullはHUM-02 |
| R08 | kilo `323d93b29bd89a2cb446de90c4ed4fea1764176e` | local | STALE_SOURCE: historical 20=16+4、Actor 7 |
| R09 | GitLab release-cli `07d5e21c6610f781b65d7196c5d0e86e73bcc6be` | GitLab full | STALE_SOURCE: historical 453=290+163、Actor 47、account linkage=`unsupported`。final source再取得待ち |
| R10 | GitLab CLI `05e9a796977441dcede9d1cc691f55c5ff4cc07b` | release full | HUMAN_GATE（release tier は provider credential 必須） |

## Blind pilot

数値を見せる前に、所有・利用権、identity、立上げ/引継ぎ、4次元role、
AI trailer記憶を一回の質問票で取得する。未回答を一致率の分母へ入れず、
回答前にrepo別数値を開示しない。crash 0、verify成功、比較可能cell一致率80%以上、
不一致分類100%、説明不能0、survivalを除き5分未満をPR-ready条件とする。

状態: `INVENTORIED / BLOCKED / NOT_PROVEN`。事前登録DRAWの12 pickedにmandatoryの
BenevolentDirector / corswebを加えた14 repoを全件固定OIDでinventory化したが、
統合質問票の必須回答はready 0、blocked 14。権限、identity同意、4次元role、AI trailer記憶を
推論で補っていない。測定結果のproducer実行はまだ行っていない。証跡は`evidence/v060/pilot/inventory-20260831.json`と
`evidence/v060/pilot/answer-gap-20260831.json`。回答取得前は`PR_READY`にしない。

## 人間ゲート

- blind pilot 統合質問票への回答（14 repo・ready 0 のまま）
- cosign keyless OIDC
- GitHub/GitLab大規模full fetch用credential（Vite full・GitLab CLI full・VOICEVOX provider full）
- PR #64 の merge、tag、PyPI publish
- Grift production pin/merge、production image readback、live Evidence Room
- companion intake PR（tep-contributions）の CI 確認と merge

未実施は `NOT_PROVEN`。別経路で迂回しない。

## この時点の検証コマンドと実測（2026-08-31 第4回・横断監査）

```bash
git rev-parse HEAD                                       # 893168c9...（監査開始時）
git status --short                                       # dirty 8 files、+809/-47
PYTHONPATH=src python -m pytest -q <Forge focused files>  # 33 passed / 4 failed
```

上記は監査開始snapshotであり、成功したfinal acceptanceではない。full suite、v0.5
golden 19件、v0.6 golden、P0 falsify、package smoke、local/public scenarioは、36件を
閉じたclean final SHAで再実行する。過去のpassed数、package hash、scenario durationを
current値としてコピーしない。

CI に関する正確な表現: 通常の`pull_request`チェックは**PR merge ref**上で走る。
既存`exact-pr-head` jobは非golden suiteと自己解析までで、v0.5/v0.6 golden、public
registry、action dogfood、package smokeを同じheadへ束縛していない。REL-04/05を閉じ、
remote artifactをreadbackするまでexact-head統合証拠は`NOT_PROVEN`である。

`intake-contract-parity` jobは、本体のPR head（push/workflow_dispatchは`github.sha`）と
companion SHA `c3e902f160f4c6bc60433256fec360f48731ca57`（受け口 main、v1.1.2 契約 + manifest artifact 化後。旧 SHA `173fac6` は v1.1.2 の新指標バケット digest を拒否する）を別々のsibling directoryへ
full-history checkoutする。aggregate/named-publicのacceptと2件、masked/raw public door・
digest・source replay・authority・GitLab account linkageのreject負例6件の計8件を実行する。
現在のsocket denyはPython process内に限られ、native/external processのegress denyを
証明しない。またinstalled wheelではなくsource tree上で実行するため、REL-06で閉じる。
負例probeとworkload中の接続試行数はresult/ledgerに残す。
両SHA一致、clean tree、8/8、workload接続試行0のいずれかを満たさなければfail closedする。

action-dogfoodはread-only、checkout install、`comment: false`でcomposite actionを呼ぶ。
現workflowのuploadはguard ledgerだけで、report JSON/Markdown/shared blockをremote reviewerが
再検証できない。REL-05を閉じ、remote job artifactをreadbackするまで未証明とする。
write権限を伴う`comment: true`とPyPI pin canaryはこのjobの証拠ではなく、別human gateのまま。
