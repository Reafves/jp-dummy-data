# jp-dummy-data: Japanese Personal Dummy Data Generator

[日本語](README.md) | English | [中文](README.zh.md)

A generator of synthetic personal data modelled on Japan. It uses no real people and no real records.

**The [browser version](https://reafves.github.io/jp-dummy-data/) needs no installation.** Choose the number of people and press a button to save people or numbers as Excel or CSV. The data is made inside your browser and is not sent anywhere.

To use the commands instead, install the tool as described below.

**New here? Start with the [user guide](docs/guide.en.md).** It covers installation, step-by-step instructions with real output for every command, all options and columns, and how to fix errors.

| What you can make | Command | Description |
|---|---|---|
| **General-purpose personal data** | `jpsynth people` | One row per person: Japanese and foreign names, address, phone number, email, bank account and card numbers, and so on |
| **Random digits of a given length** | `jpsynth digits` | Fictitious account numbers and the like, one per line |
| **Data with duplicates and spelling variations** | `jpsynth generate` | Several records of the same person (moves, surname changes, typing errors) and confusingly similar strangers, with ground-truth labels |
| **Canary records** | `jpsynth canary` | Fictitious customers you plant in your own systems to detect a leak and trace where it came from |

## Example uses

- **Testing business systems**: registration, search, import, printed forms, load tests, input validation
- **Demos and training**: sample screens and hands-on training without real customer data
- **Testing record linkage (名寄せ) and duplicate checks**: use the ground-truth labels to check that records of one person are joined and different people are not
- **Polluting personal data (mixing in dummies)**: add fictitious records to data you control, so that if it leaks it is hard to tell which records are real
- **Detecting leaks**: canary records tell you that data has leaked, and from where

See [DATA_POLICY.md](DATA_POLICY.md) (Japanese) for what is and is not acceptable use. In particular, put dummy records only into data you control.

## Installation

Python 3.10 or later is required.

```bash
pip install -e .
```

## General-purpose personal data

```bash
jpsynth people --count 1000 --out data/people.csv
jpsynth people --count 1000 --foreign-rate 0.1 --digits 口座番号:7 --digits カード番号:16
jpsynth digits --length 7 --count 10
```

- The 400 most common surnames, plus 400 male and 400 female given names. `--foreign-rate` mixes in foreign residents from 19 countries and regions, with names in kanji or Latin letters
- Addresses use real place names down to the town level, with matching postal codes. `jpsynth addresses update` refreshes the table from the latest Japan Post data
- You choose the phone number range, the email domain, and the length of each random-digit column

See [section 3 of the guide](docs/guide.en.md#3-people-general-purpose-personal-data) for the steps.

## Data with duplicates and spelling variations

```bash
jpsynth generate --households 1000 --seed 42 --out data/synth                    # basic
jpsynth generate --households 1000 --seed 42 --address-variety --out data/synth  # everything
```

| File | Contents |
|---|---|
| `records.csv` | The records themselves (no ground-truth labels) |
| `truth.csv` | record_id → person_id, and the changes and noise applied (perturbations) |
| `persons.csv` | Relations between people: household, family role, twins, same-name strangers, same building |
| `postal.csv` / `mergers.csv` / `jigyosyo.csv` | Tables of postal codes, municipal mergers, and postal codes specific to large offices (`--legacy-addresses` and above) |

| Option | What it adds |
|---|---|
| (none) | Households, twins, same-name strangers, shared houses, foreign names (Latin letters, kanji, Japanese aliases, couples with different surnames), input noise |
| `--life-events` | People who change surname on marriage move to their spouse's address (including a few husbands who take the wife's surname) |
| `--timeline` | Moves that depend on age and elapsed years, and surname changes that follow the age at first marriage (based on public statistics) |
| `--legacy-addresses` | Pre-merger municipality names, inconsistent address formats, mismatched postal codes |
| `--address-variety` | Block numbers without a chome, lot numbers, other households in the same building, omitted room numbers, workplace addresses and office postal codes |

Each option includes the ones above it, starting from `--life-events`. The same settings and seed always give the same output.

See [section 6 of the guide](docs/guide.en.md#6-generate-data-with-duplicates-and-spelling-variations) for the steps and how to read the results.

## Canary records

See [section 7 of the guide](docs/guide.en.md#7-canary-canary-records) for the steps, and [docs/canary.md](docs/canary.md) (Japanese) for the design.

## Avoiding overlap with real people

- Phone numbers start with `000` by default, which is not assigned in Japan. Emails use the reserved domain `example.com`.
- Names are combinations of common surnames and given names and do not represent real people.
- `generate` and `canary` pick the prefecture, city and town separately, so the addresses are combinations that do not exist.
- `people` addresses are real down to the town level. Random digits with the length of a card number or an Individual Number (My Number) never have a valid check digit
  ([details](docs/people.md#実在の人番号との重なり), Japanese).

## License

MIT. `generate` and `canary` use address and company-name parts from the ja_JP locale of [Faker](https://github.com/joke2k/faker) (MIT).
The sources for `people` are listed in [docs/people.md](docs/people.md#元の資料) (Japanese).
