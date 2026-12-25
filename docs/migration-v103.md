# v1.0.3 移行

1.0.3 は 1.0.2 のパッチリリースです。大規模ワークスペース（複数リポジトリ・worktree・隠し作業フォルダ・partial clone / promisor remote 混在）で `grift me` を実行した際のクラッシュ・重複通知溢れ・大規模モノレポ処理遅延を根本修正しています。

## 入れ方・アップグレード方法

```bash
uv tool install --force --refresh grift-cli
grift --version   # grift 1.0.3
```

## 定義版が変わります

- `DEFINITION_VERSION`: `tep-v1.0.2-2026-12-24` → `tep-v1.0.3-2026-12-25`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22`（`1.0.2` と同一）

- `1.0.2` 以前に保存した report は、1.0.3 の `grift verify` で `CANNOT_VERIFY`（終了コード 2）になります。
- 古い report を検算するときは、記録した版の CLI を使ってください。

## 主な修正内容（1.0.2 → 1.0.3）

- **partial clone（promisor remote）混在時のクラッシュ解消**: 同一履歴の代表選定で「完全クローン > partial clone」「メイン作業木 > linked worktree」「非隠しパス > ドット始まり隠しディレクトリ」を優先し、さらに横断探索時に単独の partial clone や読み取り失敗リポジトリが残っても全体実行を落とさず安全スキップして stderr へ明示します。
- **リポジトリ内部 `.worktrees` 非降下と重複通知の要約**: `find_checkouts` が既に発見した git 作業木内部の `.worktrees` へ再帰しないことで探索を高速化し、6 件以上の重複通知は先頭 3 件＋`ほか N 件` へ要約します（`.worktrees` フォルダ自体を指定したときは従来どおり探索します）。
- **プロジェクト名採番の改善**: 重複排除後の最終代表リストでプロジェクト名を確定するため、除外された隠しディレクトリ内の同名コピーに名前を奪われなくなりました。
- **大規模モノレポ分析の高速化**: 依存マニフェスト読み取り（`collect_dependency_introductions`）を単一 `git cat-file --batch` 呼び出しへバッチ化し、数万コミット級リポジトリでの `grift actor` / `grift me` 処理時間を大幅に短縮しました（計測値は 1.0.2 と完全一致）。

## 固定revisionと公開Forge証跡

GitHub・GitLabの公開履歴を取得する `--fetch-public` はprovider-neutral形式で記録します。PARTIAL（exit 3）の場合は `--resume-public-evidence` で再開し、保存済み証拠を `--public-evidence` で検証します。CIで `fetch-depth: 1` の場合、計測できる履歴は取得済みの範囲です。出力に `history_incomplete` があれば、全履歴を取り直して比較してください。

## contribution-v2

report-v1に許される `--purpose` は既定の `reference-distributions` です。別用途にはreport-v2を使用します。report-v1で `outcome-linkage` を指定すると、投稿・ファイル出力の前に終了コード2を返します。contribution-v2で選べる情報量はaggregate / named-public / masked / raw、送付先はlocal / controlled / public-prです。共有前に `--dry-run` 等で出力を確認してください。

## attest / portfolio

`grift attest` の署名方式は `ssh|cosign` です。受領時はsignature・report hash・repository recomputationの結果を個別に確認します。`grift portfolio` はeligibleとincludedの件数を表示し、個人のemail/handleによるscoreやrankを作りません。`library_context`、`outcome`、`align --team` の利用条件は[使い方](usage.md)を参照してください。
