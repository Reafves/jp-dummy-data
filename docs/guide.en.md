# User guide

[日本語](guide.md) | English | [中文](guide.zh.md)

Read sections 1 and 2 in order to make your first data set. After that, go to whichever section you need.

1. [Installation](#1-installation)
2. [Make your first data set](#2-make-your-first-data-set)
3. [people: general-purpose personal data](#3-people-general-purpose-personal-data)
4. [digits: random digits](#4-digits-random-digits)
5. [addresses: refresh the address table](#5-addresses-refresh-the-address-table)
6. [generate: data with duplicates and spelling variations](#6-generate-data-with-duplicates-and-spelling-variations)
7. [canary: canary records](#7-canary-canary-records)
8. [Use it from Python](#8-use-it-from-python)
9. [Open the files in Excel](#9-open-the-files-in-excel)
10. [Troubleshooting](#10-troubleshooting)

**Which command do I need?**

| What you want | Command |
|---|---|
| Fictitious customers, all different people, for system tests or demos | `people` |
| Just fictitious account numbers or other digits | `digits` |
| Several records of the same person plus the correct answers, to test whether a system can find the same person | `generate` |
| Fictitious customers to plant in your own system so that you notice a leak | `canary` |

The program's own messages are in Japanese. This guide explains the ones you are likely to see.

## 1. Installation

You need Python 3.10 or later. Run these in a terminal, in order:

```bash
# 1) Get the code and enter the folder
git clone https://github.com/Reafves/jp-dummy-data.git
cd jp-dummy-data

# 2) Create and activate a virtual environment (on Windows, activate with .venv\Scripts\activate)
python3 -m venv .venv
source .venv/bin/activate

# 3) Install
pip install -e .
```

Run `jpsynth digits --length 7`. If a 7-digit number appears, the installation worked.

- Each time you open a new terminal, enter the folder and run `source .venv/bin/activate` again.
- To update, run `git pull` and then `pip install -e .` in the folder.
- If you want `generate` to write address kana as well, install with `pip install -e ".[kana]"`.

## 2. Make your first data set

This makes 3 people, about 30% of them foreign nationals, with a 7-digit account number column (口座番号):

```bash
jpsynth people --count 3 --foreign-rate 0.3 --digits 口座番号:7
```

The screen shows "3 people" and where the file is:

```text
3 人: data/people.csv
```

The data is saved in `data/people.csv` under the current folder, one row per person. The first two rows contain the following (shown vertically to make them easier to read):

| Column | Row 1 | Row 2 |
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

Running the same command again gives exactly the same data. For different data, change the seed, for example `--seed 7`.

> An existing output file is overwritten. To keep the old one, choose another name with `--out`.

## 3. people: general-purpose personal data

### 3.1 Number of people, output file, seed

```bash
jpsynth people --count 5000 --seed 7 --out data/customers.csv
```

`--count` is the number of people, `--out` is the output file (its folder is created if needed), and `--seed` is the random seed.

### 3.2 Phone number range

There are two ways to write a range. These two mean the same:

```bash
# Style 1: each x at the end stands for any digit
jpsynth people --count 100 --phone-range 000-1234-xxxx

# Style 2: start:end (the end number is included)
jpsynth people --count 100 --phone-range 000-1234-0000:000-1234-9999
```

For several ranges, repeat the option:

```bash
jpsynth people --count 100 --phone-range 000-1000-0000:000-1000-4999 --phone-range 000-2000-xxxx
```

- Numbers must start with 0 and have 10 or 11 digits. `x` can only be used at the end.
- Hyphens appear where you write them. `0001234xxxx` gives numbers without hyphens.
- Numbers are never repeated, so a range must hold at least as many numbers as there are people. `000-1234-xxxx` holds 10,000 numbers, enough for up to 10,000 people. For more, widen the range, or add `--allow-duplicate-phones` if repeats are fine.
- The default range starts with 000, which is not assigned in Japan. Any other range may overlap with real people's numbers, and a warning is shown. **Do not call or text them.**

### 3.3 Account numbers, card numbers and other digit columns

Write `--digits name:length`, once for each column:

```bash
jpsynth people --count 100 --digits 支店番号:3 --digits 口座番号:7 --digits カード番号:16
```

You can use any column name, in any language, that is not already taken. The length can be 1 to 64. [Section 4](#4-digits-random-digits) explains the rules for the digits.

### 3.4 Email domain

```bash
jpsynth people --count 100 --email-domain test.example.com
```

The part before `@` is made from the romanized name and the birthday, and is never repeated. The default, `example.com`, is reserved for tests and documentation, so no email reaches anyone.

### 3.5 Mix in foreign nationals

```bash
# 10% foreign nationals, in the proportions of Japan's foreign-resident statistics
jpsynth people --count 1000 --foreign-rate 0.1

# 30% foreign nationals, with China:Vietnam:Korea = 5:3:2
jpsynth people --count 1000 --foreign-rate 0.3 --foreign-mix CN=5,VN=3,KR=2

# Foreign nationals only; everyone from China, Taiwan and Korea has a name in kanji
jpsynth people --count 1000 --foreign-rate 1 --foreign-kanji-rate 1
```

| Option | Meaning |
|---|---|
| `--foreign-rate` | Share of foreign nationals: 0 for none, 0.1 for 10%, 1 for everyone |
| `--foreign-mix` | Proportions by nationality. Only the ones you list appear. The numbers are relative and need not add up to 100 |
| `--foreign-kanji-rate` | Among people from China, Taiwan and Korea, the share whose name is in kanji. The rest use Latin letters. Default 0.7 |

Available codes (in brackets, the number of residents at the end of 2025, which sets the default proportions):

| Code | Country or region | Code | Country or region | Code | Country or region |
|---|---|---|---|---|---|
| CN | China (930,428) | MM | Myanmar (182,567) | BD | Bangladesh (44,938) |
| VN | Vietnam (681,100) | LK | Sri Lanka (79,128) | PK | Pakistan (34,911) |
| KR | South Korea (407,341) | TW | Taiwan (73,256) | KH | Cambodia (28,957) |
| PH | Philippines (356,579) | US | United States (69,787) | GB | United Kingdom (22,428) |
| NP | Nepal (300,992) | TH | Thailand (67,097) | MN | Mongolia (21,359) |
| ID | Indonesia (266,069) | IN | India (58,999) | | |
| BR | Brazil (210,014) | PE | Peru (49,020) | | |

Names are stored like this:

| Kind | `last_name_kanji` | `first_name_kanji` | `last_name_kana` | `first_name_kana` |
|---|---|---|---|---|
| Kanji (China, Taiwan, Korea) | 陳 | 文博 | チェン | ウェンボー |
| Latin letters | NGUYEN | VAN HUNG | グエン | ヴァン フン |

Names in Latin letters also go in the `_kanji` columns, because many Japanese business systems put them in the ordinary name field.

### 3.6 Limit the age range, or use more varied surnames

```bash
# Only people born from 1987 to 2006
jpsynth people --count 1000 --birth-from 1987-01-01 --birth-to 2006-12-31

# Use all 400 surnames equally often (by default, common surnames appear more often)
jpsynth people --count 1000 --uniform-surnames
```

### 3.7 All options

| Option | Default | Description |
|---|---|---|
| `--count` | 1000 | Number of people |
| `--seed` | 42 | Random seed (an integer) |
| `--out` | `data/people.csv` | Output file |
| `--phone-range` | `000-0000-0000:000-9999-9999` | Phone number range; can be repeated |
| `--allow-duplicate-phones` | off | Allow repeated phone numbers |
| `--email-domain` | `example.com` | Email domain |
| `--digits` | none | `name:length`; can be repeated |
| `--foreign-rate` | 0 | Share of foreign nationals (0 to 1) |
| `--foreign-mix` | resident statistics | Proportions by nationality |
| `--foreign-kanji-rate` | 0.7 | Share of names in kanji (0 to 1) |
| `--birth-from` / `--birth-to` | 1940-01-01 / 2008-12-31 | Range of birth dates, both ends included |
| `--uniform-surnames` | off | Use all surnames equally often |
| `--address-file` | built-in table | Use an address table you refreshed yourself (section 5) |

### 3.8 All columns

| Column | Description |
|---|---|
| `id` | Serial number from P0000001 |
| `last_name_kanji` / `first_name_kanji` | Surname / given name (kanji, or Latin letters for some foreign nationals) |
| `last_name_kana` / `first_name_kana` | Surname / given name in katakana |
| `birth_date` | Date of birth (year-month-day) |
| `sex` | M for male, F for female |
| `nationality` | JP for Japanese, otherwise a code from 3.5 |
| `postal_code` | Postal code, matching the town |
| `prefecture` / `city` / `town` | Prefecture / municipality / town. Real place names. `town` is empty where the lot number directly follows the municipality (for example, parts of 岡谷市) |
| `street` / `building` | Block number / building and room. Random; `building` is empty if there is none |
| `address_kanji` | The address above joined into one line |
| `address_kana` | The address in katakana, down to the town |
| `phone` / `email` | Phone number / email |
| Columns added with `--digits` | Random digits of the given length, placed last |

Each column has its own random stream. With the same seed, adding a column or changing the phone range leaves the other columns unchanged.

## 4. digits: random digits

Use this when you need digits only, without personal data. It prints one number per line:

```bash
jpsynth digits --length 7 --count 3 --seed 1
```

```text
2254257
9549656
1058756
```

To save them to a file:

```bash
jpsynth digits --length 16 --count 100 > data/numbers.txt
```

| Option | Default | Description |
|---|---|---|
| `--length` | required | Number of digits (1 to 64) |
| `--count` | 1 | How many numbers |
| `--seed` | none | Without it, the result differs every time |
| `--any` | off | Do not avoid numbers with a valid check digit (see below) |

Rules for the digits (the same for `--digits` in `people`):

- Leading zeros are kept. Numbers are not repeated as long as there are enough combinations. Short ones, such as a 3-digit branch number, repeat when there are more people than combinations.
- With 13 to 19 digits (card number length) and 12 digits (Individual Number, "My Number", length), only numbers whose **check digit is wrong** are produced, so that none is a real number by chance. A card number field will therefore reject them. To test the "valid number" case, use the test card numbers that payment companies publish.
- For completely random digits, write `--digits カード番号:16:any` in `people`, or add `--any` in `digits`.

## 5. addresses: refresh the address table

Place names and postal codes come from Japan Post's [postal code data](https://www.post.japanpost.jp/service/search/zipcode/download/utf-zip.html), which is updated around the end of each month. A table is built in, and it is **not refreshed automatically**. To pick up municipal mergers and renamed towns:

```bash
# 1) See which version is in use
jpsynth addresses info

# 2) Download the latest data from Japan Post and build a table
jpsynth addresses update --out data/addresses.tsv.gz

# 3) Name the new table when you make data
jpsynth people --count 1000 --address-file data/addresses.tsv.gz
```

If your network blocks the download, open the page above in a browser, save `utf_ken_all.zip`, and point to that file:

```bash
jpsynth addresses update --source ~/Downloads/utf_ken_all.zip --out data/addresses.tsv.gz
```

- Without `--address-file` in step 3, the built-in table is still used.
- With a different table, the same seed gives different addresses.
- If the downloaded data is incomplete or in the wrong format, you get an error and the existing table is left as it was.

## 6. generate: data with duplicates and spelling variations

This imitates a real system: one person has several records because of moves, surname changes, new phone numbers and typing errors, alongside **different people** who are easy to confuse, such as twins and people with the same name. A separate file says who each record belongs to.

### 6.1 Make the data and look inside

```bash
jpsynth generate --households 100 --address-variety --out data/synth
```

`--households` counts households, not people. Expect about 2.2 people per household and about 2 records per person. This example gives 214 people and 451 records.

You get these files in `data/synth`:

| File | Contents |
|---|---|
| `records.csv` | The customer records. **This is the file to give to the system you are testing** |
| `truth.csv` | The correct answers: which person (`person_id`) each record (`record_id`) belongs to |
| `persons.csv` | Each person's household, family role, twins and other relations |
| `postal.csv` / `mergers.csv` / `jigyosyo.csv` | Tables of postal codes, municipal mergers and office postal codes. The first two need `--legacy-addresses`, the last needs `--address-variety` |

### 6.2 How to read the result

In the data above, `truth.csv` has three records with `person_id` P0000075. The same person was registered three times:

| record_id | Registered | Name | Address | Phone | `perturbations` |
|---|---|---|---|---|---|
| R00000001 | 2011-01-04 | 伊藤 太郎 | 群馬県印旛郡印旛村柿木沢3丁目20番13号 卯の里シャルム107 | 000-2519-2009 | (empty) |
| R00000004 | 2015-06-26 | 伊藤 太郎 | 群馬県印旛郡印旛村**大字**柿木沢3丁目20番13号 卯の里シャルム107 | 000-2519-2009 | `address_format;legacy_address` |
| R00000114 | 2026-01-15 | 伊藤 太郎 | 青森県長生郡長柄町脚折18番5号 | 000(2519)2009 | `move;phone_format:phone` |

The second record only writes the address differently. In the third, the person has moved, and the phone number is written differently. The `perturbations` column lists the changes applied to each record.

To run a test:

1. Load `records.csv` into the system and let it decide which records are the same person.
2. Compare with `truth.csv` by `record_id`. Records with the same `person_id` should be joined; the others should not.
3. Look at `perturbations` for the records it got wrong to see which changes the system handles badly.

### 6.3 Choose the difficulty

Each option adds to the ones above it and includes them, so you only need to give one:

| Option | What it adds |
|---|---|
| (none) | Households, twins, same-name strangers, shared houses, foreign nationals, moves, surname changes, new phone numbers, typing errors |
| `--life-events` | People who change surname on marriage move to their spouse's address |
| `--timeline` | Moves and surname changes happen at realistic ages; a new household moves in only after the previous one has left |
| `--legacy-addresses` | Pre-merger municipality names, old address styles, postal codes that do not match the address |
| `--address-variety` | Block numbers without a chome, other households in the same building, omitted room numbers, registration under a workplace address |

Other options:

| Option | Default | Description |
|---|---|---|
| `--households` | 1000 | Number of households |
| `--seed` | 42 | Random seed |
| `--out` | `data/synth` | Output folder |
| `--no-address-kana` | off | Do not write address kana. Without `[kana]` installed it is empty anyway |

### 6.4 What `perturbations` means

Several changes are separated by `;`. The part after `:` is the column that changed.

| Group | Tag | Meaning |
|---|---|---|
| Real changes | `move` | Moved house |
| | `surname_change` / `join_spouse` | Changed surname / moved to the spouse's address |
| | `new_mobile` / `employer_change` | New mobile number / new employer |
| Typing errors | `kana_typo` / `dob_typo` / `sex_typo` | Wrong kana / date of birth / sex |
| | `postal_mismatch` | Postal code does not match the address |
| Different spelling | `kanji_variant` | Variant character (such as 高 and 髙) |
| | `kana_format` | Half-width katakana or hiragana |
| | `address_format` / `legacy_address` / `old_city_name` | Address style / old style / pre-merger municipality name |
| | `phone_format` / `company_format` | Hyphens and brackets in the phone number / company name style |
| Foreign names | `alias_name` | Registered under a Japanese alias |
| | `kana_reading` / `foreign_kana` | Kana uses the Japanese reading / kana spelled differently |
| | `name_order` / `middle_name_drop` | Surname and given name swapped / middle name left out |
| Missing details | `missing` | One of the fields is empty |
| | `drop_room` / `office_address` | No room number / workplace address |

### 6.5 Columns of `persons.csv`

| Column | Description |
|---|---|
| `household_id` | Household number. The same number means one family (or housemates) |
| `role` | head, spouse, child, single (lives alone), housemate, homonym (a different person with the same name) |
| `nationality` | Nationality |
| `twin_of` / `homonym_of` | Whose twin / who shares the name |
| `prev_household` | The household that lived at the same address before |
| `building_id` | People with the same number have lived in different rooms of the same building |

> `generate` picks the prefecture, municipality and town separately, so its addresses do not exist (for example 群馬県印旛郡). If you need real place names, use `people`.

## 7. canary: canary records

Plant a few fictitious customers in your own system. Normal business never touches them, so if they turn up elsewhere, your data has leaked. Give each contractor different ones and you will also know where the leak came from.

**Step 1: make a key.** Keep it apart from the registry you make next.

```bash
jpsynth canary keygen --out canary.key
```

**Step 2: make the fictitious customers.** This makes 2 for each of two contractors (委託先A and 委託先B):

```bash
jpsynth canary make --key-file canary.key --recipients 委託先A,委託先B --per-recipient 2 --out data/canary
```

You get two files:

| File | Contents | What to do with it |
|---|---|---|
| `canaries.csv` | Names, addresses, phone numbers, emails and so on | Delete it after registering them in your system |
| `registry.csv` | The registry: ID, contractor, date, and keyed fingerprints | Keep it. It holds no names or other contents |

`canaries.csv` does not name the contractor. The part of the email before `@` is the `canary_id` in `registry.csv`; use it to look up which contractor a record is for.

**Step 3: register them.** Put each fictitious customer in the data you give to that contractor. Write the customer number your system assigns in the `record_id` column of `registry.csv`, and exclude those numbers from marketing, statistics and duplicate checks.

**Step 4: check suspicious data.** When you obtain a file that may have leaked, run:

```bash
# A CSV file
jpsynth canary scan --key-file canary.key --registry data/canary/registry.csv leaked.csv

# A file that is not a table, such as a log. Only emails and phone numbers are searched
jpsynth canary scan --key-file canary.key --registry data/canary/registry.csv --text dump.txt
```

A match shows the row number and the contractor:

```text
leaked.csv:1	canary=vrwwpdqac5	recipient=委託先A	matched=fp_name_dob,fp_phone,fp_email,fp_name_postal
見つかったカナリア: 1 件
```

This says that the first row is the fictitious customer given to 委託先A, and that name plus date of birth, phone, email, and name plus postal code all match. The last line is the number of matches. The exit code is 1 if anything is found and 0 if not, so you can use it in automated checks.

These options make the records look more real. **Use only phone numbers, domains and addresses that you own or manage**, never someone else's:

| Option of `canary make` | Description |
|---|---|
| `--phones FILE` | Your phone numbers, one per line, at least as many as there are records |
| `--email-domain DOMAIN` | Your email domain |
| `--addresses FILE` | Your addresses, one per line as `postal code,address` |
| `--avoid FILE` | A CSV of your customers, so that no record has the same name and date of birth as a real customer |

Without them, the values are obviously fictitious (phone numbers starting with 000, example.com and so on). [canary.md](canary.md) (Japanese) explains the design.

## 8. Use it from Python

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
rows = generate_people(cfg)                      # one dict per person; all values are strings
print(rows[0]["last_name_kanji"], rows[0]["phone"])
write_people(rows, "data/people.csv", people_fields(cfg))
```

For `generate`:

```python
from jpsynth import SynthConfig, generate, write_csv

data = generate(SynthConfig(n_households=100, seed=42))
print(len(data["records"]), len(data["persons"]))
write_csv(data, "data/synth")
```

A wrong setting raises `ValueError` with the reason.

## 9. Open the files in Excel

If you double-click a CSV file, the text may be garbled, leading zeros disappear, and the last digit of a 16-digit card number turns into 0. Open it this way instead:

1. In an empty workbook, choose Data > From Text/CSV and select the file.
2. Set File Origin to "65001: Unicode (UTF-8)".
3. Choose Transform Data, change the type of the account number, card number and phone columns to Text, and load.

## 10. Troubleshooting

| Message or symptom | Cause and fix |
|---|---|
| `command not found: jpsynth` | The virtual environment is not active. Enter the folder and run `source .venv/bin/activate` |
| `電話番号の範囲には 10 個しかなく、12 人に足りません` | The range has fewer numbers than people. Widen it, add another, or add `--allow-duplicate-phones` |
| `電話番号の範囲が重なっています` | Two phone ranges overlap. Merge them into one |
| `電話番号の範囲を読めません` / `x は番号の末尾にだけ使えます` | Write the range as `000-1234-xxxx` or `000-1234-0000:000-1234-9999` |
| `「名前:桁数」（1〜64 桁）で指定してください` | Write `--digits` as `口座番号:7` (name:length) |
| `列の名前が重なっています` | A `--digits` name is already a column. Choose another name |
| `国・地域のコードが分かりません` | Unknown code in `--foreign-mix`. Use the codes in 3.5 |
| `住所の表を読めません` | Give `--address-file` the file made by `addresses update`, not the downloaded zip |
| `zip が壊れています` / `ダウンロードが途中で切れました` | The address source data was not fully downloaded. Download it again; your existing table is unchanged |
| `注意: 000 以外の電話番号は…` | Not an error; the data has been made. It reminds you not to call the numbers |
| Address kana from `generate` is empty | Run `pip install -e ".[kana]"` and make the data again |
| `canary.key はすでにあります` | The key file exists and is not overwritten, so that you do not lose it. Use another name |

Add `--help` to any command to see its options, for example `jpsynth people --help`.

See [DATA_POLICY.md](../DATA_POLICY.md) for acceptable use, and [people.md](people.md) for data sources and limits (both in Japanese).
