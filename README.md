[English](https://github.com/Cor-Incorporated/grift-cli/blob/main/README.en.md) | **日本語**

# grift

grift は、エンジニアが自分の仕事を、git（コードの変更を 1 件ずつ記録する仕組み）に残った記録から根拠つきで説明するための CLI（ターミナルで動かすコマンド）です。どんなコードを、どれくらい、テストで確かめながら変えてきたかを件数つきで取り出し、経歴書に添える要約と、面談で話す材料を手元の PC だけで作ります。受け取った人は、同じ記録から計算し直して確かめられます。

数字は、1 つの点数や人の順位にはまとめません。伸ばす先が 1 つに決まると水増しの的になり、根拠も示せなくなるからです。代わりに、指標ごとに「何件のうち何件か」と、公開リポジトリの中での位置を出します（[ADR-0004](docs/adr/ADR-0004-no-score-as-means.md)）。

- 計算は手元の PC の中で行います。ネットワークに接続するのは、公開データの取得や提出などを明示したときだけです（下の「データの扱い」）
- 「〜のように見えます」「〜の傾向が見られます」と書き、言い切りません。どの文にも、根拠の件数と、面談で確かめる問いが付きます
- 生成 AI（LLM）は使いません。同じ記録を同じ版で数えれば、誰が実行しても同じ数字になります

## はじめての方へ: 自分の記録を見るまで

ここでは、git を使ったことがあり、自分の変更（commit）が入ったリポジトリ（コードと変更の記録を置く場所）が手元にある人を想定しています。上から順に進めれば、自分の 1 枚が画面に出ます。

### 1. 必要なものを確かめる

ターミナルで次の 2 つを実行します。

```bash
git --version
git config user.email
```

- 1 行目で `git version 2.…` と出れば git は入っています
- 2 行目には、commit に使っているメールが出ます。grift はこのメールで、あなたの変更を探します。何も出ないときは、手順 3 で `--email` を付けます
- Python は入っていなくてもかまいません。次の手順の uv が用意します（uv を使わずに入れるときは、Python 3.11 以上が要ります）

### 2. grift を入れる

[uv](https://docs.astral.sh/uv/)（Python で書かれたツールを入れる道具）で入れるのがいちばん簡単です。uv が無いときは、先に [uv の入れ方](https://docs.astral.sh/uv/getting-started/installation/)に沿って入れてください。

```bash
uv tool install grift-cli==1.0.0a1
grift --version
```

`grift 1.0.0a1` と出れば入っています。

- 1.0.0a1 は、1.0.0 の alpha（正式版の前に試してもらうための版）です。`==1.0.0a1` のように版を付けないと、1 つ前の正式版（0.9.6）が入ります
- uv を使わないときは、`pipx install grift-cli==1.0.0a1`、または仮想環境を作って `pip install grift-cli==1.0.0a1` でも同じです
- **`pip install grift` は別のライブラリです。** このツールのパッケージ名は `grift-cli` です
- `grift` が見つからないと言われたら、`uv tool update-shell`（pipx の場合は `pipx ensurepath`）を実行してから、ターミナルを開き直してください

### 3. 自分のリポジトリで `grift me` を実行する

```bash
cd ~/src/your-repo
grift me
```

`~/src/your-repo` は、自分の変更が入ったリポジトリの場所に置き換えてください。grift はまず、数えるメールと件数を見せて、続けてよいかを聞きます。

```text
grift me は、次のメールで書かれた変更を、あなた（hanako-example）の変更として数えます。
  - hanako@example.com: 58 件
数えた結果から、本人向けの 1 枚（進め方の文・面談で確かめたいこと・根拠の表）を作ります。
計算はこの PC の中だけで行い、どこにも送りません。
（中略）
続けるなら yes と入力してください:
```

メールと件数が自分のもので間違いなければ、`yes` と入力して Enter を押します。これが「本人の同意の記録」として、この実行に付きます。ほかの人の記録に、代わりに同意することはできません（[利用規範](docs/norms.md) 4 条）。`yes` 以外を入力すると、何もせずに終わります。

- 同じ名前で別のメールの変更があると、そのメールと件数も出ます。自分のものなら、`grift me --email a@example.com --email b@example.com` のようにすべて渡します。grift はメールで人を見分けるので、渡さなかったメールの変更は数えません
- 結果は画面に出るだけです。ファイルは作りません（保存は手順 5）

### 4. 出力を読む

画面に、本人向けの 1 枚が Markdown で出ます。次は、架空の人（Hanako Example さん）の架空のリポジトリ `my-app` で実行したときの先頭です。

```markdown
| プロジェクト | 主な言語 | あなたの変更 / 全体 | 担った領域（あなた / 全体） | 期間 | 本番の変更にテストも添えた割合 | 取り込み方 |
|---|---|---:|---|---|---|---|
| my-app | py | 58 / 81 | サーバー側の処理 28 / 51・テスト 23 / 23・文書 7 / 7 | 2024-01〜2025-11 | 0%（28 件のうち 0 件） | 履歴が一直線 |

### my-app で見られる傾向

- 間を空けずに、定期的に手入れを続けてきたように見えます。（根拠: 2024-01〜2025-11 の 23 か月のうち 23 か月（100%）で変更、変更 58 件。根拠になった変更は 2024-01-05〜2025-11-06、そのうち直近 1 年（2024-11-13〜2025-11-12）に 31 件（53%）。確からしさ: 弱い。目安: 変更が 20 件以上、最初と最後が 12 か月以上離れ、その間の月の 50% 以上で変更している）
  - 確かめる問い: 手入れを続ける中で、優先して直したのはどんなことでしたか。
```

表の列の意味は次のとおりです。

| 列 | 意味 |
|---|---|
| あなたの変更 / 全体 | あなたの commit の数と、そのリポジトリ全体の commit の数 |
| 担った領域 | 変えたファイルの場所の区分（サーバー側の処理、画面、テスト、文書など）ごとの commit の数。1 つのファイルは 1 つの区分に数えます |
| 本番の変更にテストも添えた割合 | 本番のコード（テスト・文書・設定以外）を変えた commit のうち、同じ commit でテストも変えたものの割合。この例の人は、機能とテストを別の commit に分けて書いていたので 0% です |
| 取り込み方 | そのリポジトリが直近 1 年に変更をどう取り込んできたか（merge commit を残す、GitHub の画面で squash して取り込む、一直線に積む）。merge commit を残すリポジトリでだけ、取り込みの傾向を判定します |

「見られる傾向」は、2〜3 個の数字を組み合わせて読める進め方です。断定はせず、使った数字、確からしさ（数えた件数が 100 未満なら「弱い」）、目安、面談で確かめる問いを付けます。直近 1 年に根拠が 1 件も無い傾向は「〜していた時期があったように見えます」と書きます。

続く節には、進め方の文、この記録から推定される特性（仮説）、この記録では見えないこと、面談で確かめたいこと、根拠の表、共有するときの条件が並びます。数字は、面談で何を話すかを決めるための材料です。記録に無いことは、経験が無いことを意味しません。設計や会議、git に残らない仕事は見えません。

### 5. 保存して、人に渡す

経歴書に添えたり、面談の前に渡したりするときは、ファイルに保存します。

```bash
grift me --save-identity me-identity.toml --format both --out me
```

| できるファイル | 中身 |
|---|---|
| `me/me.md` | 読むための 1 枚（画面に出たものと同じ） |
| `me/me.json` | 計算し直すための記録 |
| `me-identity.toml` | あなたを表す ID、メールから計算した digest（SHA-256 の値）、同意の記録。生のメールは入りません |

受け取った人は、同じリポジトリを手元に用意して、次のように計算し直せます。

```bash
grift verify me/me.json --repo path/to/your-repo --identity me-identity.toml
```

`VERIFIED` と出れば、JSON の数字は、記録から計算し直した値と一致しています。書き換えられていれば `MISMATCH` と出ます。検算するのは JSON だけで、Markdown（`me.md`）は対象外です。複数のリポジトリをまとめたとき（手順 6）は、`grift verify me --identity me-identity.toml --repos A B` のように、保存したフォルダと、作ったときと同じ順のリポジトリを渡します。

`VERIFIED` は「この記録から、この数え方で、この数字になる」ことの確認です。数字が仕事の質を表すことや、記録を書いたのが本人であることの証明ではありません（[verify が保証すること、しないこと](docs/verify-guarantees.md)）。

### 6. 対象と期間を選ぶ

どのリポジトリを、いつの記録で数えるかは、本人が選びます（[ADR-0008](docs/adr/ADR-0008-person-scope-and-window.md)）。

| 対象 | コマンドの例 | 向いている使い方 |
|---|---|---|
| このリポジトリだけ | `grift me` | 1 つの仕事を細かく話す |
| 指定したリポジトリ | `grift me ~/src/app ~/src/lib` | 向いている分野や実績を示す |
| 手元の全部 | `grift me --all ~/src ~/work` | 経歴をまとめて話す |

| 期間 | 付けるもの | 数え方 |
|---|---|---|
| 直近の割合（既定） | 何も付けない（`--recent 365` と同じ） | 全期間で判定し、傾向ごとに直近 365 日の件数を添えます |
| 全期間 | `--window all` | 全期間で判定し、根拠の期間を添えます |
| 期間 | `--since 2025-01-01` | その日からの変更だけで数えます。短すぎて判断できない傾向は、そう書きます |

- 複数のリポジトリを渡すと、1 枚の先頭に「プロジェクトをまたいだ記録（横軸）」が、続けて「プロジェクトごとの関わり方（縦軸）」が出ます
- `--all` は、フォルダの下にある git のリポジトリのうち、あなたの変更があるものだけを読みます。`node_modules` などは見ません。外したいものは `--exclude PATH` で外します。同じリポジトリの clone が何個あっても、1 回だけ数えます
- `--hide-names` を付けると、リポジトリの名前を `project-1` のように伏せます
- ほかの人の変更が、あなたの名前で入っていないかの手がかりも出します（`--parent-repo DIR` で元のリポジトリと突き合わせられます）

詳しくは [docs/usage.md](docs/usage.md) にあります。

### うまくいかないとき

| 画面に出たもの | どうするか |
|---|---|
| `command not found` と出て grift が動かない | `uv tool update-shell`（pipx は `pipx ensurepath`）を実行して、ターミナルを開き直す |
| `このメールで書かれた変更が見つかりません` | `grift identity --list .` で、そのリポジトリにあるメールと件数を見て、自分のメールを `--email` で渡す |
| `git config user.email が空です` | `grift me --email you@example.com` のように、自分のメールを渡す |
| `非対話の環境では、内容を確かめたうえで --yes を指定してください` | CI など、入力できない場所で動かしたとき。数えるメールと件数を確かめてから `--yes` を付ける |
| `not a git repository` | git のリポジトリの中で実行するか、リポジトリの場所を渡す |
| 件数が思ったより少ない | `git clone --depth 1` のような浅い clone では、取得した分しか数えません。`git fetch --unshallow` で全部の履歴を取ってから実行する |
| `pip install grift` で入れたものが動かない | 別のライブラリです。`grift-cli` を入れる |

ほかの疑問は、[Issues](https://github.com/Cor-Incorporated/grift-cli/issues) で聞いてください。

## 立場ごとの使い方

### 案件を探しているエンジニアの方

上の「はじめての方へ」の手順で、自分の 1 枚を作れます。どの領域をどれくらい触ってきたか、変更にテストを伴わせてきたかが件数つきで分かるので、経歴書に書いた経験の横に、確かめられる事実を添えられます。見せるリポジトリを選ぶのも、共有するかどうかを決めるのも本人です。

### エンジニアを案件に紹介する営業の方

候補者が共有してくれた記録を、なぜその人を推薦するのかを説明する材料として使えます。数値は「何件のうち何件か」と一緒に伝えてください。1 つの数値で足切りする使い方や、人に順位を付ける使い方は、[利用規範](docs/norms.md)に準拠しない使い方と定めています。

### エンジニアを探している案件の担当者の方

`grift project --init --out .tep/project.toml` で書式のひな形を作り、求める領域やテストの進め方を書き込みます。`grift align` がその要求と候補者の記録を項目ごとに並べます。合計点や合否は出しません。並んだ数値は面談で何を聞くかを決める材料にしてください。

## 出力の読み方

`grift repo` の画面には、リポジトリ全体について次のような値が出ます。どの値にも「何件のうち何件か」が付きます。

- 変えた部分の区分（作業領域）: テスト、ドキュメント、CI、画面（フロントエンド）など 11 の区分ごとに、その区分のファイルを触った commit（変更 1 件ごとの記録）が何件あったか。
- 変更のペース（変更リズム）: 直近 180 日に変更を出した日数と、変更と変更のあいだが何日空いたか。労働時間や速さではありません。
- テストの付け方（検証の形）: テストのファイルを含む commit の割合と、テストの種類（unit、integration など）。
- 関わった人の一覧: 人ごとの commit の件数。並びは ID の順で、件数の多い順ではありません。

JSON（`--format json`）と `grift analyze` の出力には、次の値も入ります。

- 帰属の区別: その変更が誰の仕事か。identity ファイルに載せた人、ほかの人、bot（自動で動くアカウント）、自動で作られたファイル、元のリポジトリ（fork 元）から引き継いだ変更などを 11 通りに分けます。
- テスト併修率（JSON では `test_cochange`）: 本番のコードを変えた commit のうち、同じ commit でテストも変えた割合です。たとえば、本番のコードを変えた commit が 40 件あり、そのうち 12 件でテストも変えていれば「40 件のうち 12 件」と書きます（架空の例）。

`grift align` の出力では、案件側が書いた要求と記録から数えた値を項目ごとに並べ、重なり、範囲外、0 件、未観測、要求なしの 5 通りで書きます。

`grift actor`（本人が名乗った ID と同意の記録があるとき）と `grift project` の Markdown の先頭には、記録から見える進め方を平易な文で書きます。`grift actor` と `grift align` には、面談で確かめたいことを問いとして並べます。文と問いは[決定表](docs/trait-profile.md)で数字から選び、点数やタイプ名にはしません。管理者が登録した ID や、公開リポジトリから推定したまとまりの actor レポートには文を出さず、出していない理由を書きます。照らし合わせの問いも、本人が名乗った ID と同意の記録があるときだけ出します。

測れなかった値は 0 にせず、「観測できなかった」と理由を書きます（出力では `not_observed`）。記録が無いことは、経験が無いことを意味しません。母数（数えた件数の合計）が 20 に満たないときは、レポートの文面に率を書かず、件数だけを書きます。

数値ごとの説明は [docs/metrics-guide.md](docs/metrics-guide.md) にあります。griftai.org と cor-jp.com で使う言葉（検査値、テスト併修率、手戻り率、磨き直し、コードの新しさ）と CLI の言葉の[対応表](docs/metrics-guide.md#サイトの訳語と-cli-の語の対応表)も、ここにまとめています。

## なぜ作ったか

人材紹介会社や SES の営業がエンジニアを案件に推薦するとき、手元にある材料は経歴書と面談の印象がほとんどです。一方で、commit の数のような「活動量」は、生成 AI を使えば簡単に膨らみます。Cor.株式会社は git の記録から確かめられる事実だけを数え方と一緒に取り出せるように grift を作り、オープンソース（MIT ライセンス）として公開しました。

ただし、grift の数値も形だけの変更で動くことがあります。分かっている膨らませ方の一部（たとえば変更を出した日数）は、レポートの数値の横に書き添えています。

## 自己申告の診断や経歴書との違い

MBTI のような性格診断は、本人が質問に答えた内容からタイプを出します。経歴書も本人が書いたものです。どちらも、本人が自分をどう見ているかにもとづきます（grift は MBTI と関係も提携もありません）。

grift は質問をしません。git に残った変更の記録を数え、傾向と、その根拠になった件数を出します。人をタイプに分けたり、名前を付けたりはしません。同じ時点の履歴を、同じ人の一覧と同じ版で数えれば、誰が実行しても同じ値になるので、受け取った側が計算し直して確かめられます。ただし、同じ値が出ることは、値の正しさや、仕事の質や優秀さの証明にはなりません。会議や設計の相談、非公開のリポジトリなど、git に残らない仕事も見えません。

## TEP（Technical Evidence Pipeline）

TEP（Technical Evidence Pipeline）は、grift が使っている手法の名前です。git の履歴から確かめられる事実を取り出し、何を、どの期間で、何件のうち何件と数えたかを添えて出し、受け取った側が同じ手順で計算し直せるようにする、という一連の決まりを指します。grift はその手順を実行するコマンドで、計測に生成 AI（LLM）は使いません。

数値の使い方は[利用規範（norms）](docs/norms.md)の 7 条で決めています。記録が無いことを実績が無いと読まない、1 つの数値だけで足切りしない、本人の同意なく第三者を調べない、監視に転用しない、複数の数値に重みを付けて 1 つの点数にしない、などです。この規範に従うことを、「TEP」の名を使う条件にしています。

## 主なコマンド

- `grift me`: 自分の変更を探し、`yes` の入力で同意を記録して、本人向けの 1 枚を出します。対象（このリポジトリ / 指定したリポジトリ / `--all DIR` で手元の全部）と期間（直近の割合 / `--window all` / `--since`）を選べます。
- `grift repo`: リポジトリ全体の記録を出します。公開リポジトリの中での位置も付きます。
- `grift actor ID`: 1 人（actor）の記録を出します。ID は identity ファイルの canonical_id か、identity が無いときに履歴から作る actor id です。
- `grift project`: リポジトリの運用の形を観測するか、案件側が宣言した要求（`--requirements`）を読み込みます。`--init --out FILE` で要求の書式のひな形を作れます。
- `grift align`: 宣言と記録を項目ごとに並べます。総合点は出しません。
- `grift verify`: 保存したレポートを同じ条件で計算し直し、一致するかを確かめます。結果は `VERIFIED`（一致）、`MISMATCH`（不一致）、`CANNOT_VERIFY`（確かめられない）のどれかです。
- `grift identity`: identity ファイル（メールそのものではなく digest だけを記録）を作ります。`grift identity --list .` でリポジトリのメールと件数を、`grift identity --init --out .tep/identity.toml --email you@example.com` でファイルを作ります（[identity の形式](docs/identity-schema.md)）。

1 人の記録と案件の要求を並べるときは、次のように実行します。

```bash
grift actor candidate_001 --identity .tep/identity.toml --format both --out actor-report.json
grift project --requirements .tep/project.toml --format both --out project-out
grift align \
  --actor-report actor-report.json \
  --project-report project-out/project.json \
  --format both --out alignment-out
```

複数人の記録の書き出し、identity の書き方、公開 Forge からの取得、署名、終了コード、以前の版からの更新の注意は [docs/usage.md](docs/usage.md) にまとめています。

## データの扱い

grift は手元の PC で動きます。ネットワークに接続するのは、`--fetch-public`、`grift update`、`grift contribute --open` などを明示したときだけです。接続する操作の一覧は [docs/usage.md](docs/usage.md#ネットワークに接続する操作) にあります。この CLI には、当社へデータを自動で送る機能はありません。今後もこの CLI には入れません。当社が grift を組み込んだアプリケーションやサービスを別に提供する場合、そこでのデータの扱いはそのサービスの利用規約とプライバシーポリシーで定めます。

参照分布をつくるためにレポートの値を提出する `grift contribute` は、本人が選んだときだけ動きます。提出先は公開リポジトリの [tep-contributions](https://github.com/Cor-Incorporated/tep-contributions) で、PR を作る最後のボタンは本人が押します。

## GitHub Actions で使う

```yaml
permissions:
  contents: read
steps:
  - uses: actions/checkout@v4
    with:
      fetch-depth: 0
      persist-credentials: false
  - uses: actions/setup-python@v5
    with:
      python-version: "3.12"
  - uses: Cor-Incorporated/grift-cli@v1.0.0a1
    with:
      scope: repo
      comment: false
```

`grift analyze` を実行して、要約を `$GITHUB_STEP_SUMMARY` に書き、report.md と report.json を artifact に上げます。観測値を合否や閾値には変えません。

- 呼び出し元のリポジトリの全履歴と、Python 3.11 以上が要ります。checkout していない、または shallow clone のときは、計測の前に止まります（fail-closed、exit 2）。入力が決まりに合わないときも fail-closed で止まります。
- `contents: read` と `comment: false` で動かし、PR のコードに write 権限の token を渡さないでください。`comment: true` の経路は実装していますが、このプロジェクトの CI は読み取り専用で動かしているため、その経路はまだ確かめていません。信頼できる後段の workflow を設計するまでは、PR のコードに write 権限を付けません。

## Docker で使う

ホストに Python を入れずに、このリポジトリを clone して作ったイメージで grift を実行できます。読みたいリポジトリは `/repo` に mount します。

```bash
git clone https://github.com/Cor-Incorporated/grift-cli.git
docker build -t grift-cli grift-cli
cd /path/to/target-repo
docker run --rm -v "$PWD:/repo:ro" grift-cli repo
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/repo" grift-cli repo . --format both --out .grift
```

- 履歴は全部取得してください。shallow clone を mount しても止まりませんが、渡された commit だけで数え、`revision_completeness` が不完全（`complete: false`）になります
- `git worktree` で作った作業ツリーは mount しないでください。`.git` がファイルで mount の外を指すため、コンテナ内から履歴を読めず exit 2 で止まります。通常の clone を mount します
- `--out` で書き出すときは `--user "$(id -u):$(id -g)"` でホストの UID を渡します（イメージ既定は uid 1000 の非 root ユーザー）
- イメージには `git` と `openssh-client` だけを同梱します。`gh` と `cosign` は含めないので、`contribute --open` と、cosign を呼ぶ操作（`attest --sign cosign`、cosign の信頼ポリシーを使う `verify` と `portfolio`）はホスト側で実行してください

## ドキュメント

- [コマンドの詳しい使い方](docs/usage.md)
- [レポートの読み方](docs/metrics-guide.md)
- [利用規範（norms）](docs/norms.md)
- [指標の検証と限界](docs/validation.md)。数値を出すときの設計の選択とその限界、公開 117 リポジトリで指標を確かめた結果（差が出た比較と出なかった比較の両方）を載せています
- [verify が保証すること、しないこと](docs/verify-guarantees.md)。`grift verify` の保証の範囲を、偽装の手口ごとに整理しています
- [見られる傾向と推定される特性の決定表](docs/trait-profile.md)。どの数字から、どの文を出すかの目安です
- 出力の形式: [report-v2](docs/report-v2.md)、[report-v1](docs/report-schema.md)、[alignment](docs/alignment-schema.md)、[project](docs/project-schema.md)、[identity](docs/identity-schema.md)、[export](docs/export-schema.md)、[ローカル export の入力](docs/input-export-schema.md)
- [変更履歴（CHANGELOG）](CHANGELOG.md)と、1.0.0a1 への[移行の注意](docs/migration-v100a1.md)

製品サイトは [griftai.org](https://griftai.org) です。

## 関わり方

- 質問や不具合の報告は、公開リポジトリの [Issues](https://github.com/Cor-Incorporated/grift-cli/issues) にお願いします。
- コードや文書に手を入れたい人は [CONTRIBUTING.md](CONTRIBUTING.md) を読んでください。行動規範は [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) です。
- 脆弱性は公開の Issue に書かず、[SECURITY.md](SECURITY.md) の方法で知らせてください。
- 検証用データに入っている、公開 commit のメタデータ由来のメールアドレスの削除依頼も Issues で受け付けます。非公開で連絡する方法は [tep-contributions](https://github.com/Cor-Incorporated/tep-contributions) の README にあります。代理で連絡すれば依頼した人の名前は伏せられますが、公開済みの corpus のデータそのものが非公開になるわけではありません。

## License

MIT. See [LICENSE](LICENSE).
