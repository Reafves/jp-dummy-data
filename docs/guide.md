# 使い方ガイド

日本語 | [English](guide.en.md) | [中文](guide.zh.md)

1 と 2 を順に読むと、最初のデータを作れます。その後は、必要な章だけを見てください。

1. [インストール](#1-インストール)
2. [最初のデータを作る](#2-最初のデータを作る)
3. [people: 汎用の個人データ](#3-people-汎用の個人データ)
4. [digits: 桁数を指定した乱数](#4-digits-桁数を指定した乱数)
5. [addresses: 住所の表の更新](#5-addresses-住所の表の更新)
6. [generate: 重複・表記ゆれを含むデータ](#6-generate-重複表記ゆれを含むデータ)
7. [canary: カナリアレコード](#7-canary-カナリアレコード)
8. [Python から使う](#8-python-から使う)
9. [Excel で開く](#9-excel-で開く)
10. [うまくいかないとき](#10-うまくいかないとき)

**どのコマンドを使うか**

| やりたいこと | コマンド |
|---|---|
| システムのテストやデモのために、互いに別人の架空の顧客がほしい | `people` |
| 架空の口座番号などの数字だけがほしい | `digits` |
| 「同じ人を見つけられるか」を試すために、同じ人の複数のレコードと正解がほしい | `generate` |
| 自分のシステムに架空の顧客を埋めて、漏えいに気づけるようにしたい | `canary` |

## 1. インストール

Python 3.10 以上が必要です。ターミナルで順に実行します。

```bash
# 1) コードを取得して、フォルダーに入る
git clone https://github.com/Reafves/jp-dummy-data.git
cd jp-dummy-data

# 2) 仮想環境を作って有効にする（Windows で有効にするコマンドは .venv\Scripts\activate）
python3 -m venv .venv
source .venv/bin/activate

# 3) インストールする
pip install -e .
```

`jpsynth digits --length 7` を実行して 7 桁の数字が出れば、インストールは成功です。

- ターミナルを開き直したら、フォルダーに入って `source .venv/bin/activate` をもう一度実行します。
- 新しい版にするには、フォルダーの中で `git pull` と `pip install -e .` を実行します。
- `generate` で住所のカナも作るなら、`pip install -e ".[kana]"` でインストールします。

## 2. 最初のデータを作る

3 人分を、およそ 3 割を外国人にし、7 桁の口座番号の列を付けて作ります。

```bash
jpsynth people --count 3 --foreign-rate 0.3 --digits 口座番号:7
```

画面にはこう出ます。

```text
3 人: data/people.csv
```

データは、いまのフォルダーの `data/people.csv` に、1 人 1 行で保存されます。最初の 2 行の中身は次のとおりです（見やすいように縦に並べています）。

| 列 | 1 行目 | 2 行目 |
|---|---|---|
| `id` | P0000001 | P0000002 |
| `last_name_kanji` / `first_name_kanji` | 菊池 / 仁 | 陳 / 文博 |
| `last_name_kana` / `first_name_kana` | キクチ / ヒトシ | チェン / ウェンボー |
| `birth_date` | 1976-07-13 | 1996-07-28 |
| `sex` | M | M |
| `nationality` | JP | CN |
| `postal_code` | 515-0066 | 680-0728 |
| `prefecture` / `city` / `town` | 三重県 / 松阪市 / 泉町 | 鳥取県 / 八頭郡若桜町 / つく米 |
| `street` / `building` | 5-1 / パレス中原111号室 | 31-1 / グランド長田107号室 |
| `phone` | 000-5513-2814 | 000-8869-8717 |
| `email` | kikuchi1976@example.com | chen_wenbo@example.com |
| `口座番号` | 6436582 | 6578288 |

同じコマンドをもう一度実行すると、まったく同じデータになります。別のデータがほしいときは、`--seed 7` のように `--seed` の数字を変えます。

> 出力先のファイルがすでにあると、上書きします。前のファイルを残したいときは、`--out` で別の名前を指定してください。

## 3. people: 汎用の個人データ

### 3.1 人数・保存先・乱数の種

```bash
jpsynth people --count 5000 --seed 7 --out data/customers.csv
```

`--count` は人数、`--out` は保存先（フォルダーがなければ作ります）、`--seed` は乱数の種です。

### 3.2 電話番号の範囲

書き方は 2 通りあります。次の 2 つは同じ範囲です。

```bash
# 書き方 1: 末尾の x は、0〜9 のどれか
jpsynth people --count 100 --phone-range 000-1234-xxxx

# 書き方 2: 開始:終了（終了の番号も含む）
jpsynth people --count 100 --phone-range 000-1234-0000:000-1234-9999
```

範囲をいくつか使うときは、オプションを繰り返します。

```bash
jpsynth people --count 100 --phone-range 000-1000-0000:000-1000-4999 --phone-range 000-2000-xxxx
```

- 番号は 0 で始まる 10 桁か 11 桁です。`x` は末尾にだけ使えます。
- ハイフンの位置は、書いたとおりになります。`0001234xxxx` と書けば、ハイフンなしになります。
- 番号は重複しません。そのため、範囲の中の番号の数は人数以上でなければなりません。`000-1234-xxxx` なら 10,000 個なので、10,000 人までです。
  それより多いときは範囲を広げるか、重複してよければ `--allow-duplicate-phones` を付けます。
- 既定の範囲は、国内で割り当てられない 000 で始まります。ほかの番号帯にすると、実在の人の番号と重なることがあり、実行時に注意が出ます。
  **発信や SMS の送信には使わないでください。**

### 3.3 口座番号・カード番号などの列

`--digits 列の名前:桁数` と書きます。必要な列の数だけ繰り返します。

```bash
jpsynth people --count 100 --digits 支店番号:3 --digits 口座番号:7 --digits カード番号:16
```

列の名前は自由ですが、すでにある列とは別の名前にします。桁数は 1〜64 です。数字の決まりは [4 章](#4-digits-桁数を指定した乱数)にあります。

### 3.4 メールのドメイン

```bash
jpsynth people --count 100 --email-domain test.example.com
```

`@` の前は氏名のローマ字と誕生日から作り、重複しません。既定の `example.com` は試験や文書のために予約されたドメインで、メールは誰にも届きません。

### 3.5 外国人を混ぜる

```bash
# 1 割を外国人にする。国・地域の比は在留外国人統計のとおり
jpsynth people --count 1000 --foreign-rate 0.1

# 3 割を外国人にし、中国:ベトナム:韓国 = 5:3:2 にする
jpsynth people --count 1000 --foreign-rate 0.3 --foreign-mix CN=5,VN=3,KR=2

# 全員を外国人にし、中国・台湾・韓国の人は全員を漢字の氏名にする
jpsynth people --count 1000 --foreign-rate 1 --foreign-kanji-rate 1
```

| オプション | 意味 |
|---|---|
| `--foreign-rate` | 全体に占める外国人の割合。0 ならなし、0.1 なら 1 割、1 なら全員 |
| `--foreign-mix` | 国・地域の比。書いた国・地域だけが出る。数字は比なので、合計を 100 にしなくてよい |
| `--foreign-kanji-rate` | 中国・台湾・韓国の人のうち、漢字の氏名にする割合。残りはローマ字。既定は 0.7 |

使えるコード（かっこの中は、既定の比のもとになる令和7年末の人数）:

| コード | 国・地域 | コード | 国・地域 | コード | 国・地域 |
|---|---|---|---|---|---|
| CN | 中国（930,428） | MM | ミャンマー（182,567） | BD | バングラデシュ（44,938） |
| VN | ベトナム（681,100） | LK | スリランカ（79,128） | PK | パキスタン（34,911） |
| KR | 韓国（407,341） | TW | 台湾（73,256） | KH | カンボジア（28,957） |
| PH | フィリピン（356,579） | US | 米国（69,787） | GB | 英国（22,428） |
| NP | ネパール（300,992） | TH | タイ（67,097） | MN | モンゴル（21,359） |
| ID | インドネシア（266,069） | IN | インド（58,999） | | |
| BR | ブラジル（210,014） | PE | ペルー（49,020） | | |

氏名は次のように入ります。

| 種類 | `last_name_kanji` | `first_name_kanji` | `last_name_kana` | `first_name_kana` |
|---|---|---|---|---|
| 漢字（中国・台湾・韓国） | 陳 | 文博 | チェン | ウェンボー |
| ローマ字 | NGUYEN | VAN HUNG | グエン | ヴァン フン |

ローマ字の氏名も `_kanji` の列に入ります。氏名の欄にローマ字を入れる業務システムが多いのに合わせています。

### 3.6 年代を絞る・姓の種類を増やす

```bash
# 1987 年から 2006 年に生まれた人だけにする
jpsynth people --count 1000 --birth-from 1987-01-01 --birth-to 2006-12-31

# 400 の姓を同じ割合で使う（既定では、人口の多い姓ほど多く出る）
jpsynth people --count 1000 --uniform-surnames
```

### 3.7 オプションの一覧

| オプション | 既定 | 内容 |
|---|---|---|
| `--count` | 1000 | 人数 |
| `--seed` | 42 | 乱数の種（整数） |
| `--out` | `data/people.csv` | 保存先 |
| `--phone-range` | `000-0000-0000:000-9999-9999` | 電話番号の範囲。繰り返せる |
| `--allow-duplicate-phones` | なし | 電話番号の重複を許す |
| `--email-domain` | `example.com` | メールのドメイン |
| `--digits` | なし | `列の名前:桁数`。繰り返せる |
| `--foreign-rate` | 0 | 外国人の割合（0〜1） |
| `--foreign-mix` | 在留外国人統計 | 国・地域の比 |
| `--foreign-kanji-rate` | 0.7 | 漢字の氏名の割合（0〜1） |
| `--birth-from` / `--birth-to` | 1940-01-01 / 2008-12-31 | 生年月日の範囲（両端を含む） |
| `--uniform-surnames` | なし | 姓を同じ割合で使う |
| `--address-file` | 同梱の表 | 自分で更新した住所の表を使う（5 章） |

### 3.8 列の一覧

| 列 | 内容 |
|---|---|
| `id` | P0000001 からの連番 |
| `last_name_kanji` / `first_name_kanji` | 姓 / 名（漢字。外国人はローマ字のこともある） |
| `last_name_kana` / `first_name_kana` | 姓 / 名のカナ |
| `birth_date` | 生年月日（年-月-日） |
| `sex` | M は男性、F は女性 |
| `nationality` | 日本人は JP、外国人は 3.5 のコード |
| `postal_code` | 郵便番号。町域と対応している |
| `prefecture` / `city` / `town` | 都道府県 / 市区町村 / 町域。実在の地名。市区町村名のすぐ後に番地が来る所（岡谷市の一部など）では `town` は空 |
| `street` / `building` | 番地 / 建物名と部屋番号。乱数。建物がなければ空 |
| `address_kanji` | 上の住所を 1 行につなげたもの |
| `address_kana` | 住所のカナ（町域まで） |
| `phone` / `email` | 電話番号 / メール |
| `--digits` で足した列 | 指定した桁数の乱数。最後に並ぶ |

列ごとに独立した乱数を使います。種が同じなら、列を足したり電話番号の範囲を変えたりしても、ほかの列は変わりません。

## 4. digits: 桁数を指定した乱数

個人データは要らず、数字だけがほしいときに使います。1 行に 1 つ出します。

```bash
jpsynth digits --length 7 --count 3 --seed 1
```

```text
2254257
9549656
1058756
```

ファイルに保存するには、こうします。

```bash
jpsynth digits --length 16 --count 100 > data/numbers.txt
```

| オプション | 既定 | 内容 |
|---|---|---|
| `--length` | 必須 | 桁数（1〜64） |
| `--count` | 1 | 個数 |
| `--seed` | なし | 省略すると、毎回ちがう値になる |
| `--any` | なし | 検査数字が通る値も避けない（下を参照） |

数字の決まり（`people` の `--digits` も同じ）:

- 先頭の 0 も残します。組み合わせが足りるかぎり重複しません。3 桁の支店番号のように、組み合わせが人数より少なければ重複します。
- 13〜19 桁（カード番号の長さ）と 12 桁（個人番号の長さ）では、**検査数字が通らない**値だけを出します。偶然に実在の番号になるのを防ぐためです。
  そのため、カード番号の入力欄に入れると誤りと判定されます。「正しい番号」の試験には、決済会社が公開しているテスト用の番号を使ってください。
- 完全な乱数がほしいときは、`people` では `--digits カード番号:16:any` と書き、`digits` では `--any` を付けます。

## 5. addresses: 住所の表の更新

地名と郵便番号は、日本郵便の[郵便番号データ](https://www.post.japanpost.jp/service/search/zipcode/download/utf-zip.html)から取っています。元データは毎月末ごろに更新されます。
このツールには表が 1 つ入っていますが、**自動では更新しません**。市町村合併や町名の変更を取り込みたいときは、次の手順で更新します。

```bash
# 1) いまの表がどの版かを見る
jpsynth addresses info

# 2) 日本郵便のサイトから最新のデータを取得して、表を作る
jpsynth addresses update --out data/addresses.tsv.gz

# 3) 新しい表を指定してデータを作る
jpsynth people --count 1000 --address-file data/addresses.tsv.gz
```

社内のネットワークなどで直接取得できないときは、上のページをブラウザーで開いて `utf_ken_all.zip` を保存し、そのファイルを指定します。

```bash
jpsynth addresses update --source ~/Downloads/utf_ken_all.zip --out data/addresses.tsv.gz
```

- 3) で `--address-file` を省くと、同梱の表のままになります。
- 表を変えると、種が同じでも出てくる住所が変わります。
- 取得したデータが途中で切れていたり形式が違ったりするとエラーになり、いまある表はそのまま残ります。

## 6. generate: 重複・表記ゆれを含むデータ

実際のシステムのように、同じ人が引越し・改姓・携帯の変更・入力ミスで複数のレコードを持ち、双子や同姓同名などの紛らわしい**別人**もいるデータを作ります。
どのレコードが誰のものかは、別のファイルに書き出します。

### 6.1 作って中を見る

```bash
jpsynth generate --households 100 --address-variety --out data/synth
```

`--households` は世帯の数で、人数ではありません。人数は世帯数のおよそ 2.2 倍、レコードは 1 人あたり平均で約 2 件です。この例では 214 人、451 件になります。

`data/synth` に次のファイルができます。

| ファイル | 内容 |
|---|---|
| `records.csv` | 顧客のレコード。**試したいシステムに渡すのはこのファイル** |
| `truth.csv` | 正解。各レコード（`record_id`）が誰（`person_id`）のものか |
| `persons.csv` | 各人の世帯・続柄・双子などの関係 |
| `postal.csv` / `mergers.csv` / `jigyosyo.csv` | 郵便番号・市町村合併・事業所の個別郵便番号の表。前の 2 つは `--legacy-addresses`、最後は `--address-variety` で出る |

### 6.2 結果の読み方

上のデータの `truth.csv` で `person_id` が P0000075 のレコードは 3 件あります。同じ人が 3 回登録されたということです。

| record_id | 登録日 | 氏名 | 住所 | 電話 | `perturbations` |
|---|---|---|---|---|---|
| R00000001 | 2011-01-04 | 伊藤 太郎 | 群馬県印旛郡印旛村柿木沢3丁目20番13号 卯の里シャルム107 | 000-2519-2009 | （空） |
| R00000004 | 2015-06-26 | 伊藤 太郎 | 群馬県印旛郡印旛村**大字**柿木沢3丁目20番13号 卯の里シャルム107 | 000-2519-2009 | `address_format;legacy_address` |
| R00000114 | 2026-01-15 | 伊藤 太郎 | 青森県長生郡長柄町脚折18番5号 | 000(2519)2009 | `move;phone_format:phone` |

2 件目は住所の書き方が違うだけです。3 件目は引越していて、電話番号の書き方も変わっています。`perturbations` の列に、加えた変化が書かれています。

試験の手順:

1. `records.csv` を試したいシステムに取り込み、どのレコードが同じ人かを判定させる。
2. `record_id` で `truth.csv` と照らし合わせる。`person_id` が同じものはまとまり、違うものはまとまらないのが正解。
3. 間違えたレコードの `perturbations` を見ると、どの変化に弱いかが分かる。

### 6.3 難しさを選ぶ

下に行くほど内容が増えます。下のオプションは上の内容をすべて含むので、指定するのは 1 つで足ります。

| オプション | 増える内容 |
|---|---|
| （なし） | 世帯・双子・同姓同名・シェアハウス・外国人・引越し・改姓・携帯の変更・入力ミス |
| `--life-events` | 結婚で改姓した人が、配偶者の住所に移る |
| `--timeline` | 引越しと改姓の時期が年齢に沿う。前の世帯が出た後に、次の世帯が入る |
| `--legacy-addresses` | 合併前の旧市町村名、古い書き方の住所、住所と合わない郵便番号 |
| `--address-variety` | 丁目のない番地、同じ建物の別の世帯、部屋番号の省略、勤務先の住所での登録 |

そのほかのオプション:

| オプション | 既定 | 内容 |
|---|---|---|
| `--households` | 1000 | 世帯数 |
| `--seed` | 42 | 乱数の種 |
| `--out` | `data/synth` | 保存先のフォルダー |
| `--no-address-kana` | なし | 住所のカナを作らない。`[kana]` を入れていなければ、もともと空になる |

### 6.4 `perturbations` の意味

変化が複数あるときは `;` で区切ります。`:` の後は、変化のあった列です。

| 分類 | 印 | 意味 |
|---|---|---|
| 実際の変化 | `move` | 引越し |
| | `surname_change` / `join_spouse` | 改姓 / 配偶者の住所に移った |
| | `new_mobile` / `employer_change` | 携帯の変更 / 勤務先の変更 |
| 入力ミス | `kana_typo` / `dob_typo` / `sex_typo` | カナ / 生年月日 / 性別の誤り |
| | `postal_mismatch` | 郵便番号が住所と合わない |
| 書き方の違い | `kanji_variant` | 異体字（高 と 髙 など） |
| | `kana_format` | 半角カナかひらがな |
| | `address_format` / `legacy_address` / `old_city_name` | 住所の書き方 / 古い書き方 / 合併前の市町村名 |
| | `phone_format` / `company_format` | 電話のハイフンやかっこ / 会社名の書き方 |
| 外国人の氏名 | `alias_name` | 通称名で登録 |
| | `kana_reading` / `foreign_kana` | カナが日本語の音読み / カナの書き方の違い |
| | `name_order` / `middle_name_drop` | 姓と名が逆 / ミドルネームの省略 |
| 情報の不足 | `missing` | どれかの項目が空 |
| | `drop_room` / `office_address` | 部屋番号がない / 勤務先の住所 |

### 6.5 `persons.csv` の列

| 列 | 内容 |
|---|---|
| `household_id` | 世帯の番号。同じなら家族（または同居人） |
| `role` | head 世帯主、spouse 配偶者、child 子、single 単身、housemate シェアハウスの同居人、homonym 同姓同名の別人 |
| `nationality` | 国籍 |
| `twin_of` / `homonym_of` | 誰の双子か / 誰と同姓同名か |
| `prev_household` | 同じ住所に前に住んでいた世帯 |
| `building_id` | 番号が同じ人は、同じ建物の別の部屋に住んだことがある |

> `generate` の住所は、都道府県・市区町村・町域を別々に選んで組み合わせるので、実在しません（「群馬県印旛郡」など）。実在の地名が必要なら `people` を使ってください。

## 7. canary: カナリアレコード

自分のシステムに、架空の顧客を何件か埋めておきます。正規の業務では使わないので、外で見つかれば、データが漏れたと分かります。
委託先ごとに別の架空の顧客を渡しておけば、どこから漏れたかも分かります。

**手順 1: 鍵を作る。** 鍵は、後で作る登録簿とは別の場所に保管します。

```bash
jpsynth canary keygen --out canary.key
```

**手順 2: 架空の顧客を作る。** 次の例では、2 つの委託先に 2 件ずつ作ります。

```bash
jpsynth canary make --key-file canary.key --recipients 委託先A,委託先B --per-recipient 2 --out data/canary
```

ファイルが 2 つできます。

| ファイル | 内容 | 扱い |
|---|---|---|
| `canaries.csv` | 架空の顧客の氏名・住所・電話・メールなど | システムに登録したら消す |
| `registry.csv` | 登録簿。番号・委託先・日付・暗号化した指紋 | 保管する。氏名などの中身は入っていない |

`canaries.csv` には委託先の名前がありません。メールの `@` の前が `registry.csv` の `canary_id` と同じなので、どの委託先の分かはそれで調べます。

**手順 3: 登録する。** 架空の顧客を、それぞれの委託先に渡すデータに入れます。システムが付けた顧客番号を `registry.csv` の `record_id` 列に書き込み、
その番号を営業の連絡・統計・重複チェックの対象から外します。

**手順 4: 疑わしいデータを調べる。** 漏えいの疑いがあるファイルが手に入ったら実行します。

```bash
# CSV のとき
jpsynth canary scan --key-file canary.key --registry data/canary/registry.csv leaked.csv

# 表ではないファイル（ログなど）のとき。メールと電話番号だけを探す
jpsynth canary scan --key-file canary.key --registry data/canary/registry.csv --text dump.txt
```

見つかると、行番号と委託先が出ます。

```text
leaked.csv:1	canary=vrwwpdqac5	recipient=委託先A	matched=fp_name_dob,fp_phone,fp_email,fp_name_postal
見つかったカナリア: 1 件
```

これは、1 件目のデータが「委託先A」に渡した架空の顧客で、氏名と生年月日・電話・メール・氏名と郵便番号のすべてが一致した、という意味です。
終了コードは、見つかれば 1、見つからなければ 0 なので、自動の点検にも使えます。

本物らしくするためのオプションがあります。**自分が契約・管理している電話番号・ドメイン・住所だけ**を使い、他人のものは使わないでください。

| `canary make` のオプション | 内容 |
|---|---|
| `--phones ファイル` | 自分の電話番号。1 行に 1 つ。レコードの件数以上が必要 |
| `--email-domain ドメイン` | 自分のメールのドメイン |
| `--addresses ファイル` | 自分の住所。1 行に `郵便番号,住所` |
| `--avoid ファイル` | 自分の顧客の CSV。実在の顧客と氏名・生年月日が同じ架空の顧客を作らないようにする |

指定しなければ、架空と分かる値（000 で始まる電話番号、example.com など）になります。設計の考え方は [canary.md](canary.md) にあります。

## 8. Python から使う

```python
from jpsynth import PeopleConfig, generate_people
from jpsynth.people import people_fields, write_people

cfg = PeopleConfig(
    count=100,
    seed=1,
    phone_ranges=["000-1234-xxxx"],
    digit_columns=["口座番号:7", "カード番号:16"],
    foreign_rate=0.1,
    foreign_mix="CN=5,VN=3",
)
rows = generate_people(cfg)                      # 1 人が 1 つの dict。値はすべて文字列
print(rows[0]["last_name_kanji"], rows[0]["phone"])
write_people(rows, "data/people.csv", people_fields(cfg))
```

`generate` は次のように使います。

```python
from jpsynth import SynthConfig, generate, write_csv

data = generate(SynthConfig(n_households=100, seed=42))
print(len(data["records"]), len(data["persons"]))
write_csv(data, "data/synth")
```

設定に誤りがあると `ValueError` になり、メッセージに理由が出ます。

## 9. Excel で開く

CSV をダブルクリックで開くと、文字化けしたり、先頭の 0 が消えたり、16 桁のカード番号の末尾が 0 になったりします。次の手順で開いてください。

1. 空のブックを開き、「データ」→「テキストまたは CSV から」でファイルを選ぶ。
2. 「元のファイル」を「65001: Unicode (UTF-8)」にする。
3. 「データの変換」を押し、口座番号・カード番号・電話番号の列の型を「テキスト」に変えてから読み込む。

## 10. うまくいかないとき

| 表示・症状 | 原因と直し方 |
|---|---|
| `command not found: jpsynth` | 仮想環境が有効になっていない。フォルダーに入って `source .venv/bin/activate` を実行する |
| `電話番号の範囲には 10 個しかなく、12 人に足りません` | 範囲が人数より狭い。範囲を広げる、もう 1 つ足す、または `--allow-duplicate-phones` を付ける |
| `電話番号の範囲が重なっています` | 2 つの範囲に同じ番号がある。1 つにまとめる |
| `電話番号の範囲を読めません` / `x は番号の末尾にだけ使えます` | `000-1234-xxxx` か `000-1234-0000:000-1234-9999` の形にする |
| `「名前:桁数」（1〜64 桁）で指定してください` | `--digits` は `口座番号:7` の形にする |
| `列の名前が重なっています` | `--digits` の名前が、すでにある列と同じ。別の名前にする |
| `国・地域のコードが分かりません` | `--foreign-mix` に知らないコードがある。3.5 のコードを使う |
| `住所の表を読めません` | `--address-file` には、取得した zip ではなく `addresses update` で作ったファイルを指定する |
| `zip が壊れています` / `ダウンロードが途中で切れました` | 住所の表の元データを最後まで取得できていない。もう一度取得する。いまある表はそのまま残っている |
| `注意: 000 以外の電話番号は…` | エラーではなく、データはできている。発信しないようにという注意 |
| `generate` の住所のカナが空 | `pip install -e ".[kana]"` を実行してから作り直す |
| `canary.key はすでにあります` | 前の鍵を失わないように、上書きしない。別の名前にする |

どのコマンドも、`jpsynth people --help` のように `--help` を付けるとオプションが出ます。

使ってよい範囲は [DATA_POLICY.md](../DATA_POLICY.md)、元の資料と限界は [people.md](people.md) にあります。
