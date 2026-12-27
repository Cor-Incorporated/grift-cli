# v1.1.1 移行

1.1.1 は、`grift me` の 1 画面サマリ（40〜60 行）を「1 枚で読んで納得・共有できる高密度ファクトシート」へ磨き上げるとともに、同一履歴の代表作業木選定、多数リポジトリ走査時のノイズ削減、bot 誤認のない厳密な集計ファネル、公開規範 URL 化を行うパッチリリースです。既存の `report-v2` / `person-v1` JSON スキーマ契約および `grift verify` 独立検算互換性は維持されます。

## 入れ方・アップグレード方法

```bash
uv tool install --force --refresh grift-cli
grift --version   # grift 1.1.1
```

## 定義版が変わります

- `DEFINITION_VERSION`: `tep-v1.1.0-2026-12-26` → `tep-v1.1.1-2026-12-26`
- `VERIFICATION_DEFINITION_VERSION`: `verification-v1.1-2026-12-22`（`1.1.0` と同一）

- `1.1.0` 以前に保存した report は、1.1.1 の `grift verify` で `CANNOT_VERIFY`（終了コード 2）になります。
- 古い report を検算するときは、記録した版の CLI を使ってください。

## 主な変更点（1.1.0 → 1.1.1）

- **同一ルーツ作業木の代表選定ロジックを最新履歴優先へ修正**:
  - 同じルートコミットを持つ作業木や複製クローンが複数ある場合、健全性ガード（完全クローン > partial clone、非隠しパス > 隠しディレクトリ）の下で「最新コミット日時（対象メールまたは HEAD）→ 到達可能コミット総数 → パス階層の浅さ → 正規化パス辞書順」で代表を 1 つ選定します。
  - ディレクトリ名が衝突するグループでは共通親または走査ルートからの相対パスで区別表示します。
- **多数リポジトリ走査時のログ・進捗表示を静粛化（`--verbose` 追加）＆隠しディレクトリ既定スキップ**:
  - 親フォルダ自動走査では `.` で始まる隠しディレクトリ（`.dsh_work` / `.cor-*` / `.cache` 等。明示指定パス自身や `.git` 判定は除く）への再帰探索を既定でスキップします。
  - 同意確認前の対象リストが 10 件を超える場合、件数降順の先頭 5 件＋要約へ圧縮します（全件表示は `--verbose`）。
  - 複数リポジトリ分析中の進捗表示は、TTY かつ非 `--verbose` 時は 1 行上書きで更新します。
- **ヘッダー直下に厳密な「集計内訳（除外ファネル）」を追加**:
  - 検出総コミット数 → 本人実変更数と、1 件以上該当した除外区分（`merge` / `生成物・vendor` / `fork・テンプレート由来` / `bot` / `リポ間重複差分` / `期間外` / `ファイル変更なし等` / `浅い clone 対象外`）のみを過不足なく表示します。該当 0 件の区分（特に `bot`）は表示せず誤認を防ぎます。
- **`grift me` 既定サマリを 4 セクション・40〜60 行の高密度ファクトシートへ刷新**:
  - **1. 開発実績・スタイルの要約**: 主力言語・主要作業領域 3 区分、プール集計のテスト併修率＋単独テスト件数、公開検証データ参考値（repo 単位・`v2026.11`・117 件中計測対象 68 件: 全体中央値 14%・四分位範囲 5〜28% / 検証文化のある公開 OSS 群 A 群 n=18 中央値 24%）、重複差分除外後の全対象コミットのプール集計による変更粒度（行数・ファイル数中央値と IQR）・既存改修率・新規追加率・21日内fix更新率・再編集（磨き直し）率。
  - **2. 条件合致した行動特性（固定閾値による機械抽出）**: 単一・複数リポジトリの双方でサマリ本体と一致した母数に基づき根拠・統計確度・直近 1 年 / 過去期間・固定閾値を 2 行形式で最大 6 件表示（長期継続関与は複数該当時に該当件数と最長プロジェクトを併記）。
  - **3. 主要プロジェクト一覧**: 7 列コンパクト表（`リポジトリ | 言語 | 実変更(期間) | 主要領域(2区分) | テスト併修(+単独) | 粒度中央値 / 既存改修 | 履歴構造`）へ横幅圧縮。
  - **4. 面談・自己振り返りでの確認観点**: 発火した特性に対応する確認観点を重複排除して 2〜3 点表示。
- **利用規範リンクの公開 URL 化**:
  - `docs/norms.md` のローカルパス表記を `https://github.com/Cor-Incorporated/grift-cli/blob/main/docs/norms.md` に統一しました。

## 固定revisionと公開Forge証跡

GitHub・GitLabの公開履歴を取得する `--fetch-public` はprovider-neutral形式で記録します。PARTIAL（exit 3）の場合は `--resume-public-evidence` で再開し、保存済み証拠を `--public-evidence` で検証します。CIで `fetch-depth: 1` の場合、計測できる履歴は取得済みの範囲です。出力に `history_incomplete` があれば、全履歴を取り直して比較してください。

## contribution-v2

report-v1に許される `--purpose` は既定の `reference-distributions` です。別用途にはreport-v2を使用します。report-v1で `outcome-linkage` を指定すると、投稿・ファイル出力の前に終了コード2を返します。contribution-v2で選べる情報量はaggregate / named-public / masked / raw、送付先はlocal / controlled / public-prです。共有前に `--dry-run` 等で出力を確認してください。

## attest / portfolio

`grift attest` の署名方式は `ssh|cosign` です。受領時はsignature・report hash・repository recomputationの結果を個別に確認します。`grift portfolio` はeligibleとincludedの件数を表示し、個人のemail/handleによるscoreやrankを作りません。`library_context`、`outcome`、`align --team` の利用条件は[使い方](usage.md)を参照してください。
