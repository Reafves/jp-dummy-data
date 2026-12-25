# jp-dummy-data：日本个人信息虚拟数据生成工具

[日本語](README.md) | [English](README.en.md) | 中文

模拟日本个人信息的合成数据生成器。不使用任何真实人物或真实数据。

**[网页版](https://reafves.github.io/jp-dummy-data/)不用安装就能使用（界面为日文和英文）。** 填好人数等设置，点一下按钮，就能把个人数据或号码保存为 Excel 或 CSV。数据在浏览器里生成，不会上传。

要使用命令行时，请按下面的步骤安装。

**第一次使用请先看[使用指南](docs/guide.zh.md)。** 里面有安装方法、每个命令的操作步骤和实际输出、所有选项和列的含义，以及报错的处理方法。

| 能生成什么 | 命令 | 说明 |
|---|---|---|
| **通用个人数据** | `jpsynth people` | 每人一行：日本人和外国人的姓名、地址、电话号码、邮箱、银行账号和卡号等 |
| **指定位数的随机数字** | `jpsynth digits` | 虚构的银行账号等，每行一个 |
| **含重复和写法差异的数据** | `jpsynth generate` | 同一个人的多条记录（搬家、改姓、输入错误），以及容易混淆的不同人，附正确答案标签 |
| **金丝雀记录** | `jpsynth canary` | 埋在自己系统里的虚构客户，用来发现泄露并查出泄露来源 |

## 参考用途

- **测试业务系统**：登记、查询、导入、报表、性能测试、输入校验
- **演示和培训**：画面示例和操作培训不必使用真实客户数据
- **测试名寄せ（实体解析）和重复检查**：用正确答案标签检查同一个人能否合并、不同的人会不会被误合并
- **污染个人信息（混入假记录）**：在自己管理的数据里混入虚构记录，即使泄露也难以分辨哪些是真的
- **发现泄露**：通过金丝雀记录得知数据已泄露，以及从哪里泄露

允许的使用范围请看 [DATA_POLICY.md](DATA_POLICY.md)（日文）。特别注意：假记录只能混入自己管理的数据。

## 安装

需要 Python 3.10 或更高版本。

```bash
pip install -e .
```

## 通用个人数据

```bash
jpsynth people --count 1000 --out data/people.csv
jpsynth people --count 1000 --foreign-rate 0.1 --digits 口座番号:7 --digits カード番号:16
jpsynth digits --length 7 --count 10
```

- 前 400 位的姓氏，以及男女各 400 个名字。用 `--foreign-rate` 指定比例，可混入 19 个国家和地区的外国人（汉字或罗马字姓名）
- 地址到町域为止是真实地名，邮编也对应。可以用 `jpsynth addresses update` 更新到日本郵便的最新数据
- 电话号码范围、邮箱域名、随机数字列的位数都可以自由指定

操作步骤见[使用指南第 3 节](docs/guide.zh.md#3-people通用个人数据)。

## 含重复和写法差异的数据

```bash
jpsynth generate --households 1000 --seed 42 --out data/synth                    # 基本
jpsynth generate --households 1000 --seed 42 --address-variety --out data/synth  # 全部功能
```

| 文件 | 内容 |
|---|---|
| `records.csv` | 记录本身（不含正确答案标签） |
| `truth.csv` | record_id → person_id，以及所加的变化和噪声（perturbations） |
| `persons.csv` | 人物之间的关系：家庭、续柄、双胞胎、同名同姓、同一栋楼等 |
| `postal.csv` / `mergers.csv` / `jigyosyo.csv` | 邮编、市町村合并、大型事业所专用邮编的对照表（`--legacy-addresses` 及以上） |

| 选项 | 增加的内容 |
|---|---|
| （无） | 家庭、双胞胎、同名同姓、合租、外国人姓名（罗马字、汉字、通称名、夫妻不同姓）、输入噪声 |
| `--life-events` | 因结婚改姓的人搬到配偶的地址（也有少量入赘） |
| `--timeline` | 根据年龄和年数搬家，按初婚年龄改姓（依据公开统计） |
| `--legacy-addresses` | 合并前的旧市町村名、混乱的地址写法、与地址不符的邮编 |
| `--address-variety` | 没有丁目的番地、地番、同一栋楼其他房间的家庭、省略房间号、工作单位地址和事业所专用邮编 |

从 `--life-events` 开始，下面的选项包含上面的选项。设置和 seed 相同，输出就相同。

操作步骤和结果的读法见[使用指南第 6 节](docs/guide.zh.md#6-generate含重复和写法差异的数据)。

## 金丝雀记录

操作步骤见[使用指南第 7 节](docs/guide.zh.md#7-canary金丝雀记录)，设计说明见 [docs/canary.md](docs/canary.md)（日文）。

## 避免与真实的人重合

- 电话号码默认以日本国内不分配的 `000` 开头，邮箱使用保留域名 `example.com`。
- 姓名是常见姓氏和名字的组合，不代表真实人物。
- `generate` 和 `canary` 的都道府县、市区町村、町域是分别选取的，所以是现实中不存在的组合。
- `people` 的地址到町域为止是真实地名。位数与卡号或個人番号（My Number）相同的随机数字，校验位一定不正确
  （[详细说明](docs/people.md#実在の人番号との重なり)，日文）。

## 许可证

MIT。`generate` 和 `canary` 的地址、公司名素材来自 [Faker](https://github.com/joke2k/faker)（MIT）的 ja_JP。
`people` 的数据来源见 [docs/people.md](docs/people.md#元の資料)（日文）。
