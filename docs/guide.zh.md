# 使用指南

[日本語](guide.md) | [English](guide.en.md) | 中文

按顺序读完第 1、2 节就能生成第一份数据。之后按需要查看对应的章节。

1. [安装](#1-安装)
2. [生成第一份数据](#2-生成第一份数据)
3. [people：通用个人数据](#3-people通用个人数据)
4. [digits：随机数字](#4-digits随机数字)
5. [addresses：更新地址库](#5-addresses更新地址库)
6. [generate：含重复和写法差异的数据](#6-generate含重复和写法差异的数据)
7. [canary：金丝雀记录](#7-canary金丝雀记录)
8. [在 Python 中使用](#8-在-python-中使用)
9. [用 Excel 打开](#9-用-excel-打开)
10. [常见问题](#10-常见问题)

**该用哪个命令？**

| 想做的事 | 命令 |
|---|---|
| 要一批互不相同的假客户，用来测试系统或做演示 | `people` |
| 只要一串假账号、假编号 | `digits` |
| 要测试“能不能找出同一个人”，需要同一人的多条记录和正确答案 | `generate` |
| 想在自己的系统里埋假客户，用来发现数据泄露 | `canary` |

## 1. 安装

需要 Python 3.10 或更高版本。在终端里依次执行：

```bash
# 1) 下载代码，进入文件夹
git clone https://github.com/Reafves/jp-dummy-data.git
cd jp-dummy-data

# 2) 创建并启用虚拟环境（Windows 的启用命令是 .venv\Scripts\activate）
python3 -m venv .venv
source .venv/bin/activate

# 3) 安装
pip install -e .
```

执行 `jpsynth digits --length 7`，出现一个 7 位数字就说明安装成功。

- 每次新开终端，都要先进入文件夹，再执行一次 `source .venv/bin/activate`。
- 更新到新版本：在文件夹里执行 `git pull`，再执行 `pip install -e .`。
- 如果 `generate` 也要生成地址假名，安装时改用 `pip install -e ".[kana]"`。

## 2. 生成第一份数据

生成 3 个人，约三成是外国人，并加一列 7 位的账号：

```bash
jpsynth people --count 3 --foreign-rate 0.3 --digits 口座番号:7
```

屏幕上显示：

```text
3 人: data/people.csv
```

数据保存在当前文件夹的 `data/people.csv` 里，每人一行。前两行的内容如下（为了方便阅读，这里竖着排）：

| 列 | 第 1 行 | 第 2 行 |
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

再执行一次同样的命令，得到的数据完全相同。想要另一批数据，就加上 `--seed` 换一个数字，例如 `--seed 7`。

> 输出文件已存在时会直接覆盖。想保留旧文件，请用 `--out` 指定别的文件名。

## 3. people：通用个人数据

### 3.1 人数、保存位置、随机种子

```bash
jpsynth people --count 5000 --seed 7 --out data/customers.csv
```

`--count` 是人数，`--out` 是保存位置（文件夹不存在会自动创建），`--seed` 是随机种子。

### 3.2 指定手机号的范围

有两种写法，效果相同的例子：

```bash
# 写法 1：末尾用 x 表示任意数字
jpsynth people --count 100 --phone-range 000-1234-xxxx

# 写法 2：开始:结束（结束的号码也包含在内）
jpsynth people --count 100 --phone-range 000-1234-0000:000-1234-9999
```

指定多段时，把选项重复写几次：

```bash
jpsynth people --count 100 --phone-range 000-1000-0000:000-1000-4999 --phone-range 000-2000-xxxx
```

- 号码必须以 0 开头，共 10 位或 11 位。`x` 只能放在末尾。
- 横线的位置和你写的一样。写成 `0001234xxxx`，输出就不带横线。
- 号码不会重复，所以范围里的号码数要不少于人数。`000-1234-xxxx` 有 10,000 个号码，最多 10,000 人。人数更多时请扩大范围；允许重复的话加 `--allow-duplicate-phones`。
- 默认范围以 000 开头，日本国内不分配这种号码。改成其他号段后，可能碰上真实的人的号码，执行时会显示提醒。**请勿拨打或发送短信。**

### 3.3 添加账号、卡号等数字列

写成 `--digits 列名:位数`，需要几列就写几次：

```bash
jpsynth people --count 100 --digits 支店番号:3 --digits 口座番号:7 --digits カード番号:16
```

列名可以自由取，但不能和已有的列重名。位数是 1 到 64。数字的规则见[第 4 节](#4-digits随机数字)。

### 3.4 指定邮箱域名

```bash
jpsynth people --count 100 --email-domain test.example.com
```

`@` 前面的部分由姓名的罗马字和生日组成，不会重复。默认的 `example.com` 是专供测试和文档使用的保留域名，邮件不会寄到任何人那里。

### 3.5 混入外国人

```bash
# 10% 是外国人，各国比例按日本的在留外国人统计
jpsynth people --count 1000 --foreign-rate 0.1

# 30% 是外国人，其中 中国:越南:韩国 = 5:3:2
jpsynth people --count 1000 --foreign-rate 0.3 --foreign-mix CN=5,VN=3,KR=2

# 全部是外国人，中国、台湾、韩国的人都用汉字姓名
jpsynth people --count 1000 --foreign-rate 1 --foreign-kanji-rate 1
```

| 选项 | 含义 |
|---|---|
| `--foreign-rate` | 外国人占全体的比例。0 是没有，0.1 是 10%，1 是全部 |
| `--foreign-mix` | 各国的比例。只会出现你写的国家和地区，数字是相对比例，不必凑成 100 |
| `--foreign-kanji-rate` | 中国、台湾、韩国的人里，用汉字姓名的比例。其余用罗马字。默认 0.7 |

可用的代码（括号里是默认比例所依据的人数，2025 年末）：

| 代码 | 国家和地区 | 代码 | 国家和地区 | 代码 | 国家和地区 |
|---|---|---|---|---|---|
| CN | 中国（930,428） | MM | 缅甸（182,567） | BD | 孟加拉国（44,938） |
| VN | 越南（681,100） | LK | 斯里兰卡（79,128） | PK | 巴基斯坦（34,911） |
| KR | 韩国（407,341） | TW | 台湾（73,256） | KH | 柬埔寨（28,957） |
| PH | 菲律宾（356,579） | US | 美国（69,787） | GB | 英国（22,428） |
| NP | 尼泊尔（300,992） | TH | 泰国（67,097） | MN | 蒙古（21,359） |
| ID | 印度尼西亚（266,069） | IN | 印度（58,999） | | |
| BR | 巴西（210,014） | PE | 秘鲁（49,020） | | |

姓名会这样写入：

| 种类 | `last_name_kanji` | `first_name_kanji` | `last_name_kana` | `first_name_kana` |
|---|---|---|---|---|
| 汉字（中国、台湾、韩国） | 陳 | 文博 | チェン | ウェンボー |
| 罗马字 | NGUYEN | VAN HUNG | グエン | ヴァン フン |

罗马字姓名也写在 `_kanji` 列里。这和许多日本业务系统把罗马字写进姓名栏的做法一致。

### 3.6 指定年龄段、增加姓氏种类

```bash
# 只要 1987 年到 2006 年出生的人
jpsynth people --count 1000 --birth-from 1987-01-01 --birth-to 2006-12-31

# 400 个姓氏出现的机会相同（默认是人口越多的姓氏出现越多）
jpsynth people --count 1000 --uniform-surnames
```

### 3.7 全部选项

| 选项 | 默认 | 说明 |
|---|---|---|
| `--count` | 1000 | 人数 |
| `--seed` | 42 | 随机种子（整数） |
| `--out` | `data/people.csv` | 保存位置 |
| `--phone-range` | `000-0000-0000:000-9999-9999` | 手机号范围，可重复写 |
| `--allow-duplicate-phones` | 关 | 允许手机号重复 |
| `--email-domain` | `example.com` | 邮箱域名 |
| `--digits` | 无 | `列名:位数`，可重复写 |
| `--foreign-rate` | 0 | 外国人的比例（0 到 1） |
| `--foreign-mix` | 在留外国人统计 | 各国的比例 |
| `--foreign-kanji-rate` | 0.7 | 汉字姓名的比例（0 到 1） |
| `--birth-from` / `--birth-to` | 1940-01-01 / 2008-12-31 | 出生日期的范围（含两端） |
| `--uniform-surnames` | 关 | 所有姓氏机会相同 |
| `--address-file` | 自带的地址库 | 使用自己更新过的地址库（见第 5 节） |

### 3.8 全部列

| 列 | 说明 |
|---|---|
| `id` | 从 P0000001 开始的编号 |
| `last_name_kanji` / `first_name_kanji` | 姓 / 名（汉字，外国人可能是罗马字） |
| `last_name_kana` / `first_name_kana` | 姓 / 名的片假名读音 |
| `birth_date` | 出生日期（年-月-日） |
| `sex` | M 是男性，F 是女性 |
| `nationality` | 日本人是 JP，外国人是 3.5 节的代码 |
| `postal_code` | 邮编，与町域对应 |
| `prefecture` / `city` / `town` | 都道府县 / 市区町村 / 町域。真实存在的地名。市区町村名后直接接番地的地方（如岡谷市的一部分），`town` 为空 |
| `street` / `building` | 番地 / 建筑名和房间号。随机生成，没有建筑名时为空 |
| `address_kanji` | 以上地址连成一行 |
| `address_kana` | 地址的片假名（到町域为止） |
| `phone` / `email` | 手机号 / 邮箱 |
| 用 `--digits` 添加的列 | 指定位数的随机数字，排在最后 |

各列的随机数互相独立。种子不变时，增加一列或改变手机号范围，不会影响其他列。

## 4. digits：随机数字

不需要个人信息，只要一串数字时使用。每行输出一个：

```bash
jpsynth digits --length 7 --count 3 --seed 1
```

```text
2254257
9549656
1058756
```

保存到文件：

```bash
jpsynth digits --length 16 --count 100 > data/numbers.txt
```

| 选项 | 默认 | 说明 |
|---|---|---|
| `--length` | 必填 | 位数（1 到 64） |
| `--count` | 1 | 个数 |
| `--seed` | 无 | 不写时每次结果都不同 |
| `--any` | 关 | 不避开校验位正确的号码（见下） |

数字的规则（`people` 的 `--digits` 也一样）：

- 开头的 0 会保留。只要组合够用就不会重复；像 3 位支店号这样组合比人数少时会重复。
- 13 到 19 位（卡号的长度）和 12 位（個人番号的长度）只输出**校验位不正确**的号码，避免碰巧等于真实号码。因此用这些号码测试卡号输入框，会被判为错误。要测试“输入正确”的情况，请用支付公司公开的测试卡号。
- 要完全随机的数字，`people` 写成 `--digits カード番号:16:any`，`digits` 加 `--any`。

## 5. addresses：更新地址库

地名和邮编来自日本郵便的[邮编数据](https://www.post.japanpost.jp/service/search/zipcode/download/utf-zip.html)，那边每月月底左右更新。本工具自带一份，**不会自动更新**。市町村合并或町名变更后，按下面的步骤更新：

```bash
# 1) 查看现在用的是哪一版
jpsynth addresses info

# 2) 从日本郵便网站下载最新数据，生成地址库
jpsynth addresses update --out data/addresses.tsv.gz

# 3) 生成数据时指定新的地址库
jpsynth people --count 1000 --address-file data/addresses.tsv.gz
```

如果公司网络不能直接下载，用浏览器打开上面的页面，下载 `utf_ken_all.zip`，再指定这个文件：

```bash
jpsynth addresses update --source ~/Downloads/utf_ken_all.zip --out data/addresses.tsv.gz
```

- 第 3 步不写 `--address-file` 时，用的仍是自带的地址库。
- 换了地址库后，种子相同，地址也会不同。
- 下载的数据不完整或格式不对时会报错，原来的地址库保持不变。

## 6. generate：含重复和写法差异的数据

模拟真实系统里的情况：同一个人因为搬家、改姓、换手机、输入错误而有多条记录，同时还有双胞胎、同名同姓等容易混淆的**不同的人**。每条记录属于谁，写在另一个文件里。

### 6.1 生成并查看

```bash
jpsynth generate --households 100 --address-variety --out data/synth
```

`--households` 是家庭数，不是人数。人数约为家庭数的 2.2 倍，每人平均约 2 条记录。这个例子有 214 人、451 条记录。

`data/synth` 里会有以下文件：

| 文件 | 内容 |
|---|---|
| `records.csv` | 客户记录。**交给被测试的系统的是这个文件** |
| `truth.csv` | 正确答案：每条记录（`record_id`）属于哪个人（`person_id`） |
| `persons.csv` | 每个人的家庭、角色、双胞胎等关系 |
| `postal.csv` / `mergers.csv` / `jigyosyo.csv` | 邮编、市町村合并、事业所专用邮编的对照表。前两个需要 `--legacy-addresses`，最后一个需要 `--address-variety` |

### 6.2 看懂结果

上面的数据里，`truth.csv` 中 `person_id` 为 P0000075 的有 3 条记录，也就是同一个人登记了 3 次：

| record_id | 登记日 | 姓名 | 地址 | 电话 | `perturbations` |
|---|---|---|---|---|---|
| R00000001 | 2011-01-04 | 伊藤 太郎 | 群馬県印旛郡印旛村柿木沢3丁目20番13号 卯の里シャルム107 | 000-2519-2009 | （空） |
| R00000004 | 2015-06-26 | 伊藤 太郎 | 群馬県印旛郡印旛村**大字**柿木沢3丁目20番13号 卯の里シャルム107 | 000-2519-2009 | `address_format;legacy_address` |
| R00000114 | 2026-01-15 | 伊藤 太郎 | 青森県長生郡長柄町脚折18番5号 | 000(2519)2009 | `move;phone_format:phone` |

第 2 条只是地址写法不同，第 3 条搬了家，电话写法也变了。`perturbations` 列说明了每条记录加了哪些变化。

测试步骤：

1. 把 `records.csv` 导入要测试的系统，让它判断哪些记录是同一个人。
2. 用 `record_id` 对照 `truth.csv`。`person_id` 相同的记录应当合并，不同的不应当合并。
3. 查看 `perturbations`，就知道系统在哪种变化上容易出错。

### 6.3 选择难度

越往下内容越多，下面的选项包含上面的全部内容，所以只写一个就够：

| 选项 | 增加的内容 |
|---|---|
| （不写） | 家庭、双胞胎、同名同姓、合租、外国人、搬家、改姓、换手机、输入错误 |
| `--life-events` | 因结婚改姓的人搬到配偶的地址 |
| `--timeline` | 搬家和改姓的时间符合年龄，前一户搬走后才有新住户 |
| `--legacy-addresses` | 合并前的旧市町村名、旧式地址写法、与地址不符的邮编 |
| `--address-variety` | 没有丁目的番地、同一栋楼的其他住户、省略房间号、用公司地址登记 |

其他选项：

| 选项 | 默认 | 说明 |
|---|---|---|
| `--households` | 1000 | 家庭数 |
| `--seed` | 42 | 随机种子 |
| `--out` | `data/synth` | 保存的文件夹 |
| `--no-address-kana` | 关 | 不生成地址假名。没有安装 `[kana]` 时，地址假名本来就是空的 |

### 6.4 `perturbations` 的含义

一条记录有多个变化时用 `;` 隔开，`:` 后面是发生变化的列。

| 分类 | 标记 | 含义 |
|---|---|---|
| 情况真的变了 | `move` | 搬家 |
| | `surname_change` / `join_spouse` | 改姓 / 搬到配偶的地址 |
| | `new_mobile` / `employer_change` | 换手机号 / 换工作 |
| 输入错误 | `kana_typo` / `dob_typo` / `sex_typo` | 假名 / 出生日期 / 性别写错 |
| | `postal_mismatch` | 邮编与地址不符 |
| 写法不同 | `kanji_variant` | 異体字（如 高 和 髙） |
| | `kana_format` | 半角假名或平假名 |
| | `address_format` / `legacy_address` / `old_city_name` | 地址写法 / 旧式写法 / 合并前的市町村名 |
| | `phone_format` / `company_format` | 电话的横线和括号 / 公司名写法 |
| 外国人姓名 | `alias_name` | 用通称名登记 |
| | `kana_reading` / `foreign_kana` | 假名用了日语音读 / 假名写法不同 |
| | `name_order` / `middle_name_drop` | 姓和名颠倒 / 省略中间名 |
| 信息不全 | `missing` | 某一项为空 |
| | `drop_room` / `office_address` | 没写房间号 / 写的是公司地址 |

### 6.5 `persons.csv` 的列

| 列 | 说明 |
|---|---|
| `household_id` | 家庭编号。相同的是一家人（或合租者） |
| `role` | head 户主、spouse 配偶、child 孩子、single 单身、housemate 合租者、homonym 同名同姓的其他人 |
| `nationality` | 国籍 |
| `twin_of` / `homonym_of` | 是谁的双胞胎 / 与谁同名同姓 |
| `prev_household` | 同一地址之前住的家庭 |
| `building_id` | 编号相同的人住过同一栋楼的不同房间 |

> `generate` 的地址是把都道府县、市区町村、町域分别随机组合的，所以现实中不存在（例如“群馬県印旛郡”）。需要真实地名时请用 `people`。

## 7. canary：金丝雀记录

在自己的系统里埋几条假客户。正常业务不会用到它们，所以一旦它们在外面出现，就说明数据泄露了。给每个委托方不同的假客户，还能知道是从哪里泄露的。

**第 1 步：生成密钥。** 密钥要和后面的登记簿分开保管。

```bash
jpsynth canary keygen --out canary.key
```

**第 2 步：生成假客户。** 下面的例子为两个委托方各生成 2 条：

```bash
jpsynth canary make --key-file canary.key --recipients 委託先A,委託先B --per-recipient 2 --out data/canary
```

会得到两个文件：

| 文件 | 内容 | 处理方法 |
|---|---|---|
| `canaries.csv` | 假客户的姓名、地址、电话、邮箱等 | 登记到系统后删除 |
| `registry.csv` | 登记簿：编号、委托方、日期、加密后的指纹 | 妥善保管。里面没有姓名等内容 |

`canaries.csv` 里没有委托方的名字。看邮箱 `@` 前面的部分，它就是 `registry.csv` 里的 `canary_id`，由此可以查到这条记录该给哪个委托方。

**第 3 步：登记。** 把每条假客户放进交给对应委托方的数据里。把系统给它的客户编号填到 `registry.csv` 的 `record_id` 列，并从营销、统计、重复检查中排除这些编号。

**第 4 步：检查可疑数据。** 拿到疑似泄露的文件后执行：

```bash
# CSV 文件
jpsynth canary scan --key-file canary.key --registry data/canary/registry.csv leaked.csv

# 不是表格的文件（日志等），只查找邮箱和电话
jpsynth canary scan --key-file canary.key --registry data/canary/registry.csv --text dump.txt
```

找到时会显示行号和委托方，例如：

```text
leaked.csv:1	canary=vrwwpdqac5	recipient=委託先A	matched=fp_name_dob,fp_phone,fp_email,fp_name_postal
見つかったカナリア: 1 件
```

这表示第 1 条数据是给“委託先A”的假客户，姓名加生日、电话、邮箱、姓名加邮编都吻合。找到时退出码是 1，没找到是 0，可以用在自动检查里。

让假客户更逼真的选项。**只能用自己拥有或管理的电话、域名和地址**，不要用别人的：

| `canary make` 的选项 | 说明 |
|---|---|
| `--phones 文件` | 自己的电话号码，每行一个，数量不少于记录数 |
| `--email-domain 域名` | 自己的邮箱域名 |
| `--addresses 文件` | 自己的地址，每行写 `邮编,地址` |
| `--avoid 文件` | 自己的客户 CSV。避免生成与真实客户同名且同生日的记录 |

不指定时会使用一看就知道是虚构的值（000 开头的电话、example.com 等）。设计上的考虑见 [canary.md](canary.md)（日文）。

## 8. 在 Python 中使用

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
rows = generate_people(cfg)                      # 每人一个 dict，值都是字符串
print(rows[0]["last_name_kanji"], rows[0]["phone"])
write_people(rows, "data/people.csv", people_fields(cfg))
```

`generate` 对应的写法：

```python
from jpsynth import SynthConfig, generate, write_csv

data = generate(SynthConfig(n_households=100, seed=42))
print(len(data["records"]), len(data["persons"]))
write_csv(data, "data/synth")
```

设置有误时会抛出 `ValueError`，错误信息会说明原因。

## 9. 用 Excel 打开

直接双击 CSV，可能出现乱码、开头的 0 消失、16 位卡号的末位变成 0。请这样打开：

1. 新建空白工作簿，选择“数据”→“从文本/CSV”，选中文件。
2. 文件编码选“65001: Unicode (UTF-8)”。
3. 点“转换数据”，把账号、卡号、电话等列的类型改成“文本”，再加载。

## 10. 常见问题

| 显示或现象 | 原因和处理 |
|---|---|
| `command not found: jpsynth` | 没有启用虚拟环境。进入文件夹执行 `source .venv/bin/activate` |
| `電話番号の範囲には 10 個しかなく、12 人に足りません` | 手机号范围比人数小。扩大范围、再加一段，或加 `--allow-duplicate-phones` |
| `電話番号の範囲が重なっています` | 两段手机号有重叠。合并成一段 |
| `電話番号の範囲を読めません` / `x は番号の末尾にだけ使えます` | 改成 `000-1234-xxxx` 或 `000-1234-0000:000-1234-9999` 的形式 |
| `「名前:桁数」（1〜64 桁）で指定してください` | `--digits` 要写成 `口座番号:7` 的形式 |
| `列の名前が重なっています` | `--digits` 的列名和已有的列重名。换一个名字 |
| `国・地域のコードが分かりません` | `--foreign-mix` 里有不认识的代码。使用 3.5 节的代码 |
| `住所の表を読めません` | `--address-file` 要指定 `addresses update` 生成的文件，不是下载的 zip |
| `zip が壊れています` / `ダウンロードが途中で切れました` | 地址表的源数据没有完整下载。重新下载即可，现有的表不受影响 |
| `注意: 000 以外の電話番号は…` | 这不是错误，数据已经生成。只是提醒不要拨打 |
| `generate` 的地址假名是空的 | 执行 `pip install -e ".[kana]"` 后重新生成 |
| `canary.key はすでにあります` | 为了不丢失旧密钥，不会覆盖。请换一个文件名 |

每个命令都可以加 `--help` 查看选项，例如 `jpsynth people --help`。

使用范围和注意事项见 [DATA_POLICY.md](../DATA_POLICY.md)，数据来源和局限见 [people.md](people.md)（均为日文）。
