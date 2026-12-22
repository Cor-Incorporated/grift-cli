# v1.0.2a2 移行

1.0.2a2 は 1.0.0 系のプレリリース版です。`grift me` / `grift actor` において「縦軸サマリー表のテスト併修率」と「本文（テストの付け方・根拠表）および単一観測仮説（`trait_hypotheses`）」の間で分子・分母の定義が食い違っていた不具合を修正しました。

## 入れ方

pre-release なので、版を指定してインストールします。

```bash
uv tool install grift-cli==1.0.2a2
# または
pip install --pre grift-cli
```

## 定義版が変わります

- `DEFINITION_VERSION`: `tep-v1.0.2a1-2026-12-22` → `tep-v1.0.2a2-2026-12-22`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1-2026-08-29` → `verification-v1.1-2026-12-22`

- 1.0.2a1 までに保存した report は、1.0.2a2 の `grift verify` で `CANNOT_VERIFY`（終了コード 2）になります。
- 古い report を検算するときは、記録した版の CLI を使ってください。
- `report-v2` の `verification_profile` に `production_test_cochange` が追加されました（既存の `test_touch_share` / `test_only_commit_count` は後方互換のため維持されます）。

## 主な修正内容

- **コミット分類定義の 3 モジュール統一**: `paths.classify_commit_test_role` を単一の定義源（SSOT）とし、`cochange.py` / `verification_profile.py` / `timeline.py` の間で `production_commits`・`cochanged_commits`・`test_only_commits`（文書/設定＋テストのみ変更コミットを含む）・`test_touching_commits` が 1 件のズレもなく一致するようにしました。
- **単一観測仮説（`trait_hypotheses`）の判定基準統一**: `tests_with_changes`（≥ 30%）および `tests_apart`（≤ 5%）の判定入力を全コミット分母の `test_touch_share` から、縦軸テーブルと同一の `production_test_cochange`（`cochanged / production_commits`、母数 `production_commits >= 20`）に変更しました。機能実装とテストを別コミットに分ける履歴（例: 併修 0/28 件、単独テスト 23 件）で `≥ 30%` が誤発火する問題が解消され、`≤ 5%` 仮説が正確な根拠（`0/28 件（0%） / 単独テスト変更 23 件`）とともに表示されます。
- **`fix_with_test_pairing` のキー整合**: `observed` 時の `fix_with_test_pairing` に `population` を併記し、`trait_hypotheses.py` が `sample_size` / `population` の双方を読むよう修正したことで、修正コミット 20 件以上の実レポートで `fix_with_tests` 仮説が正しく判定されるようになりました。
- **本文「テストの付け方（検証の形）」と「根拠」表の書き分け**: 「テストのファイルも一緒に変えた変更が、全変更 N 件のうち T 件あります」という単独テスト変更と同時更新を混同させる表記を廃止し、「本番コード変更のうち同一コミットでテストも更新した変更（母数 20 以上は率併記、20 未満は件数のみ）」「本番コードを含まない単独テスト変更」「（参考値）テストファイルを含む全変更」を明確に分離しました。

## 固定revisionと公開Forge証跡

GitHub・GitLabの公開履歴を取得する `--fetch-public` はprovider-neutral形式で記録します。PARTIAL（exit 3）の場合は `--resume-public-evidence` で再開し、保存済み証拠を `--public-evidence` で検証します。CIで `fetch-depth: 1` の場合、計測できる履歴は取得済みの範囲です。出力に `history_incomplete` があれば、全履歴を取り直して比較してください。

## contribution-v2

report-v1に許される `--purpose` は既定の `reference-distributions` です。別用途にはreport-v2を使用します。report-v1で `outcome-linkage` を指定すると、投稿・ファイル出力の前に終了コード2を返します。contribution-v2で選べる情報量はaggregate / named-public / masked / raw、送付先はlocal / controlled / public-prです。共有前に `--dry-run` 等で出力を確認してください。

## attest / portfolio

`grift attest` の署名方式は `ssh|cosign` です。受領時はsignature・report hash・repository recomputationの結果を個別に確認します。`grift portfolio` はeligibleとincludedの件数を表示し、個人のemail/handleによるscoreやrankを作りません。`library_context`、`outcome`、`align --team` の利用条件は[使い方](usage.md)を参照してください。
