# v1.0.0a1 移行

1.0.0a1 は 1.0.0 の alpha です。エンジニア本人が自分の記録を、プロジェクトの中（縦軸）と、repo をまたいで（横軸）読めるようにしました（[ADR-0006](adr/ADR-0006-person-across-repositories.md)）。使ってもらった結果で、目安と表示を直してから 1.0.0 にします。

## 入れ方

pre-release なので、`pip install grift-cli` や `uv tool install grift-cli` では入りません。版を指定してください。

```bash
uv tool install grift-cli==1.0.0a1
# または
pip install --pre grift-cli
```

## 定義版が変わります

`DEFINITION_VERSION` を `tep-v0.9.6-2026-11-24` から `tep-v1.0.0a1-2026-12-06` に上げました。

- 0.9.6 までに保存した report は、1.0.0a1 の `grift verify` で `CANNOT_VERIFY`（終了コード 2）になります。
- 古い report を検算するときは、記録した版の CLI を使ってください。
- report-v2 の JSON の項目は、0.9.6 から増えていません。

## 新しいこと

- **`grift me`**: 自分の変更を探し、`yes` の入力で同意を記録して、本人向けの 1 枚を出します。
  - repo を複数渡すと、横軸（プロジェクトをまたいだ記録）と縦軸（プロジェクトごとの関わり方）を出します。
  - 束ねた記録は `person-v1` で、`grift verify DIR --identity FILE --repos A B …` で計算し直せます（[usage](usage.md)）。
- **見られる傾向**: 2〜3 個の観測を組み合わせて、「〜のように見えます」「〜の傾向が見られます」と書きます。例は「サーバー側の処理を、テストと一緒に変えてきた傾向が見られます」「変更を統合して、リリースに向けて進める役割を担っていたように見えます」です（[ADR-0007](adr/ADR-0007-work-patterns.md)）。
- **対象と期間を選ぶ**: 対象は、この repo・指定した repo・手元の全部（`--all DIR...`）から選びます。期間は、直近の割合（既定）・全期間（`--window all`）・期間（`--since`）から選びます。既定では、傾向ごとに根拠の期間と直近の件数を添え、直近に根拠が無い傾向は「〜していた時期があったように見えます」と書きます。同じ履歴の clone は 1 回だけ数えます。`--hide-names` でプロジェクトの名前を伏せます（[ADR-0008](adr/ADR-0008-person-scope-and-window.md)）。
- **他人の変更を数えないための手がかり**: ほかの人の変更と同じ差分の変更を表と傾向から外し、件数を「確かめてほしい点」に書きます。`--parent-repo DIR` で upstream と突き合わせられます。受け取った人も `grift verify --parent-repo` で確かめられます。
- **推定される特性（仮説）**: 本人向けの 1 枚に、1 つの数値から読める仮説を、根拠・確からしさ・目安・確認したいことつきで出します（[ADR-0005](adr/ADR-0005-trait-hypotheses.md)）。
- **公開リポジトリの中での位置**: `grift repo` の Markdown に、テスト併修率と手戻り率の位置（十分位）を出します（[ADR-0004](adr/ADR-0004-no-score-as-means.md)）。

## 変わったこと

- bot の見分け方に GitLab の bot の形を足し（`ORIGIN_DEFINITION_VERSION` = `origin-v1.2-2026-12-06`）、件名の参照に GitLab の merge request（`!123`）を足しました（`COORDINATION_DEFINITION_VERSION` = `coordination-v1.1-2026-12-06`）。GitLab の repo では、repo の人数と件名の参照の割合が 0.9.6 と変わることがあります。
- `grift me` の表は、傾向と同じ数え方で数えます。取り込みの傾向は、merge commit で取り込むプロジェクトだけで判定します。
- 同意の記録がある `grift actor` の Markdown は、本人向けの 1 枚だけになりました。技術的な記録は `--detail` で後ろに続きます。JSON は変わりません。
- `grift identity --init` の id の既定は、履歴でそのメールに記録された著者名から作ります（`grift repo` の actor 一覧と同じ id）。
- 1 日に満たない間隔は「0.0 日」ではなく、時間か分で出します。
- リポジトリの中で `grift verify REPORT --repo .` を実行しても、`repository.name` が食い違わなくなりました。0.9.6 までは、ここだけが MISMATCH になっていました。

## セキュリティ

- 0.9.6 までの `grift repo --rev` と `grift verify` は、解析する repo の `.git/config` に書かれた smudge filter と `core.fsmonitor` を実行していました。1.0.0a1 は、取り出すときにこれらを止めます。
- 0.9.6 までは、解析する repo を読む git の呼び出しが、その repo の `core.fsmonitor` に書かれたコマンドを動かすことがありました。1.0.0a1 は、repo を読む git の呼び出しで fsmonitor・hooks・署名の確認を止めます。
- 0.9.6 を使い続ける場合は、相手から `.git` ごと受け取った repo ではなく、`git clone` で取り直した repo に対して `grift verify` を実行してください。

## これまでの版から変わらないこと

以下は 0.9.6 から変わっていません。

### 固定revisionと公開Forge証跡

GitHub・GitLabの公開履歴を取得する `--fetch-public` はprovider-neutral形式で記録します。PARTIAL（exit 3）の場合は `--resume-public-evidence` で再開し、保存済み証拠を `--public-evidence` で検証します。CIで `fetch-depth: 1` の場合、計測できる履歴は取得済みの範囲です。出力に `history_incomplete` があれば、全履歴を取り直して比較してください。

### contribution-v2

report-v1に許される `--purpose` は既定の `reference-distributions` です。別用途にはreport-v2を使用します。report-v1で `outcome-linkage` を指定すると、投稿・ファイル出力の前に終了コード2を返します。contribution-v2で選べる情報量はaggregate / named-public / masked / raw、送付先はlocal / controlled / public-prです。共有前に出力を確認してください。

### attest / portfolio

`grift attest` の署名方式は `ssh|cosign` です。受領時はsignature・report hash・repository recomputationの結果を個別に確認します。`grift portfolio` はeligibleとincludedの件数を表示し、個人のemail/handleによるscoreやrankを作りません。`library_context`、`outcome`、`align --team` の利用条件は[使い方](usage.md)を参照してください。

## 開発者向け

- シナリオの証跡（`evidence/v060/scenarios`）から、元の repo が無くなった R01・R02 を外しました。4 本で照合します。
- 版の形は `RELEASE_VERSION_PATTERN`（X.Y.Z と、任意の aN・bN・rcN）が正です。publish.yml の tag の判定も同じ形です。
