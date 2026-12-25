"""汎用の個人データに入れる、日本に住む外国人の氏名の表。

- 国籍の割合の既定値は、出入国在留管理庁「在留外国人統計」令和7年末の人数（上位 20 のうち 19 の国・地域）
- 氏名は、国・地域ごとによく使われる姓と名を一般知識で選んだもの。実在の人物を表すものではない
- 中国・台湾・韓国は漢字とローマ字の両方を持ち、ほかはローマ字だけ。漢字は在留カードと同じく、簡体字ではなく正字で書く
- 姓と名の区別がない国（ミャンマー・インドネシア・モンゴルなど）は、先に書く語を姓の欄、残りを名の欄に入れる
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from functools import cache
from itertools import accumulate

# 国・地域コード → (名称, 令和7年末の在留者数)
NATIONALITIES: dict[str, tuple[str, int]] = {
    "CN": ("中国", 930428), "VN": ("ベトナム", 681100), "KR": ("韓国", 407341), "PH": ("フィリピン", 356579),
    "NP": ("ネパール", 300992), "ID": ("インドネシア", 266069), "BR": ("ブラジル", 210014),
    "MM": ("ミャンマー", 182567), "LK": ("スリランカ", 79128), "TW": ("台湾", 73256), "US": ("米国", 69787),
    "TH": ("タイ", 67097), "IN": ("インド", 58999), "PE": ("ペルー", 49020), "BD": ("バングラデシュ", 44938),
    "PK": ("パキスタン", 34911), "KH": ("カンボジア", 28957), "GB": ("英国", 22428), "MN": ("モンゴル", 21359),
}

# 国・地域 → (姓, 男性の名, 女性の名)。姓は多い順のおおよその並び。
#   ローマ字だけ: 「ローマ字:カナ」   漢字あり: 「漢字:ローマ字:カナ」   氏名の中の空白は _ で書く
_NAMES: dict[str, tuple[str, str, str]] = {
    "CN": (
        "王:WANG:ワン 李:LI:リー 張:ZHANG:チャン 劉:LIU:リウ 陳:CHEN:チェン 楊:YANG:ヤン 黄:HUANG:ホアン 趙:ZHAO:ジャオ "
        "呉:WU:ウー 周:ZHOU:ジョウ 徐:XU:シュー 孫:SUN:スン 馬:MA:マー 朱:ZHU:ジュー 胡:HU:フー 郭:GUO:グオ 何:HE:ホー "
        "林:LIN:リン 高:GAO:ガオ 羅:LUO:ルオ 鄭:ZHENG:ジョン 梁:LIANG:リャン 謝:XIE:シエ 宋:SONG:ソン 唐:TANG:タン "
        "許:XU:シュー 韓:HAN:ハン 馮:FENG:フォン 鄧:DENG:ドン 曹:CAO:ツァオ",
        "偉:WEI:ウェイ 強:QIANG:チャン 磊:LEI:レイ 軍:JUN:ジュン 洋:YANG:ヤン 勇:YONG:ヨン 傑:JIE:ジエ 濤:TAO:タオ "
        "明:MING:ミン 超:CHAO:チャオ 平:PING:ピン 剛:GANG:ガン 浩然:HAORAN:ハオラン 志強:ZHIQIANG:ジーチャン "
        "建国:JIANGUO:ジエングオ 志明:ZHIMING:ジーミン 宇航:YUHANG:ユーハン 子軒:ZIXUAN:ズーシュエン 俊傑:JUNJIE:ジュンジエ "
        "文博:WENBO:ウェンボー",
        "芳:FANG:ファン 娜:NA:ナー 敏:MIN:ミン 静:JING:ジン 麗:LI:リー 艶:YAN:イエン 娟:JUAN:ジュエン 霞:XIA:シア "
        "婷:TING:ティン 雪:XUE:シュエ 玲:LING:リン 秀英:XIUYING:シウイン 桂英:GUIYING:グイイン 雪梅:XUEMEI:シュエメイ "
        "欣怡:XINYI:シンイー 詩涵:SHIHAN:シーハン 雨桐:YUTONG:ユートン 佳琪:JIAQI:ジアチー 思雨:SIYU:スーユー "
        "暁燕:XIAOYAN:シャオイエン",
    ),
    "TW": (
        "陳:CHEN:チェン 林:LIN:リン 黄:HUANG:ホアン 張:CHANG:チャン 李:LEE:リー 王:WANG:ワン 呉:WU:ウー 劉:LIU:リウ "
        "蔡:TSAI:ツァイ 楊:YANG:ヤン 許:HSU:シュー 鄭:CHENG:ジョン 謝:HSIEH:シエ 郭:KUO:グオ 洪:HUNG:ホン 曽:TSENG:ゾン "
        "邱:CHIU:チウ 廖:LIAO:リャオ 頼:LAI:ライ 周:CHOU:ジョウ",
        "家豪:CHIA_HAO:ジアハオ 志明:CHIH_MING:ジーミン 俊傑:CHUN_CHIEH:ジュンジエ 建宏:CHIEN_HUNG:ジエンホン "
        "俊宏:CHUN_HUNG:ジュンホン 志豪:CHIH_HAO:ジーハオ 志偉:CHIH_WEI:ジーウェイ 承翰:CHENG_HAN:チョンハン "
        "冠宇:KUAN_YU:グアンユー 柏翰:PO_HAN:ボーハン 宗翰:TSUNG_HAN:ゾンハン 彦廷:YEN_TING:イエンティン",
        "淑芬:SHU_FEN:シューフェン 淑恵:SHU_HUI:シューホイ 美玲:MEI_LING:メイリン 雅婷:YA_TING:ヤーティン "
        "怡君:YI_CHUN:イージュン 美恵:MEI_HUI:メイホイ 雅雯:YA_WEN:ヤーウェン 心怡:HSIN_YI:シンイー 佳穎:CHIA_YING:ジアイン "
        "詩涵:SHIH_HAN:シーハン 欣怡:HSIN_YI:シンイー 宜庭:YI_TING:イーティン",
    ),
    "KR": (
        "金:KIM:キム 李:LEE:イ 朴:PARK:パク 崔:CHOI:チェ 鄭:JUNG:チョン 姜:KANG:カン 趙:CHO:チョ 尹:YOON:ユン 張:JANG:チャン "
        "林:LIM:イム 韓:HAN:ハン 呉:OH:オ 徐:SEO:ソ 申:SHIN:シン 権:KWON:クォン 黄:HWANG:ファン 安:AN:アン 宋:SONG:ソン "
        "柳:RYU:リュ 洪:HONG:ホン 全:JEON:チョン 高:KO:コ 文:MOON:ムン 梁:YANG:ヤン 孫:SON:ソン 裵:BAE:ペ 白:BAEK:ペク "
        "許:HEO:ホ 南:NAM:ナム 盧:NOH:ノ",
        "民俊:MINJUN:ミンジュン 志勲:JIHOON:ジフン 成浩:SUNGHO:ソンホ 俊浩:JUNHO:ジュンホ 賢宇:HYUNWOO:ヒョヌ "
        "東賢:DONGHYUN:ドンヒョン 尚賢:SANGHYUN:サンヒョン 永哲:YOUNGCHUL:ヨンチョル 正勲:JUNGHOON:ジョンフン "
        "在賢:JAEHYUN:ジェヒョン 成民:SUNGMIN:ソンミン 俊赫:JUNHYUK:ジュンヒョク 永洙:YOUNGSOO:ヨンス 相哲:SANGCHUL:サンチョル "
        "泰賢:TAEHYUN:テヒョン 承賢:SEUNGHYUN:スンヒョン",
        "智恩:JIEUN:ジウン 秀賢:SOOHYUN:スヒョン 恩珠:EUNJU:ウンジュ 美英:MIYOUNG:ミヨン 智英:JIYOUNG:ジヨン 恵珍:HYEJIN:ヘジン "
        "秀珍:SOOJIN:スジン 銀美:EUNMI:ウンミ 貞淑:JUNGSOOK:ジョンスク 英姫:YOUNGHEE:ヨンヒ 瑞妍:SEOYEON:ソヨン 智媛:JIWON:ジウォン "
        "敏智:MINJI:ミンジ 有珍:YUJIN:ユジン 順子:SOONJA:スンジャ 賢珠:HYUNJU:ヒョンジュ",
    ),
    "VN": (
        "NGUYEN:グエン TRAN:チャン LE:レ PHAM:ファム HOANG:ホアン PHAN:ファン VU:ヴ VO:ヴォ DANG:ダン BUI:ブイ DO:ド HO:ホ "
        "NGO:ゴ DUONG:ズオン LY:リ DINH:ディン TRINH:チン LUONG:ルオン DAO:ダオ MAI:マイ",
        "VAN_HUNG:ヴァン_フン VAN_NAM:ヴァン_ナム DUC_MINH:ドゥック_ミン QUANG_HUY:クアン_フイ TUAN_ANH:トゥアン_アイン "
        "VAN_DUC:ヴァン_ドゥック VAN_THANH:ヴァン_タイン HUU_PHUOC:ヒュー_フオック MINH_QUAN:ミン_クアン VAN_TUAN:ヴァン_トゥアン "
        "TRUNG_KIEN:チュン_キエン VAN_LONG:ヴァン_ロン XUAN_TRUONG:スアン_チュオン VAN_DUNG:ヴァン_ズン HOANG_NAM:ホアン_ナム "
        "THANH_TUNG:タイン_トゥン",
        "THI_LAN:ティ_ラン THI_HOA:ティ_ホア THI_MAI:ティ_マイ NGOC_ANH:ゴック_アイン THI_HUONG:ティ_フオン THI_THU:ティ_トゥ "
        "THI_THAO:ティ_タオ THI_LINH:ティ_リン THU_HA:トゥ_ハ PHUONG_THAO:フオン_タオ THI_HONG:ティ_ホン THI_TRANG:ティ_チャン "
        "THI_NGA:ティ_ガ THI_YEN:ティ_イエン KHANH_LINH:カイン_リン THI_HANG:ティ_ハン",
    ),
    "PH": (
        "SANTOS:サントス REYES:レイエス CRUZ:クルス BAUTISTA:バウティスタ GARCIA:ガルシア MENDOZA:メンドーサ TORRES:トーレス "
        "FLORES:フローレス RAMOS:ラモス GONZALES:ゴンザレス VILLANUEVA:ビリャヌエバ FERNANDEZ:フェルナンデス AQUINO:アキノ "
        "CASTILLO:カスティーリョ RIVERA:リベラ DELA_CRUZ:デラ_クルス NAVARRO:ナバロ MERCADO:メルカド DOMINGO:ドミンゴ PASCUAL:パスクアル",
        "JOHN_PAUL:ジョン_ポール MARK_ANTHONY:マーク_アンソニー JOSE:ホセ RYAN:ライアン JAYSON:ジェイソン MICHAEL:マイケル "
        "CHRISTIAN:クリスチャン ANGELO:アンジェロ JOSHUA:ジョシュア RONALD:ロナルド ROMEO:ロメオ JERICHO:ジェリコ",
        "MARIA_CRISTINA:マリア_クリスティーナ ANGELICA:アンジェリカ MARY_ANN:メアリー_アン JENNIFER:ジェニファー "
        "MARY_JANE:メアリー_ジェーン MARICEL:マリセル ROSE_ANN:ローズ_アン JOY:ジョイ LORNA:ローナ ROWENA:ロウェナ CHERRY:チェリー "
        "ANA_MARIE:アナ_マリー",
    ),
    "NP": (
        "SHRESTHA:シュレスタ TAMANG:タマン GURUNG:グルン THAPA:タパ RAI:ライ MAGAR:マガル KARKI:カルキ ADHIKARI:アディカリ "
        "POUDEL:ポウデル KHADKA:カドカ BHANDARI:バンダリ LAMA:ラマ K_C:ケー_シー BASNET:バスネット GHIMIRE:ギミレ "
        "ACHARYA:アチャリヤ SHARMA:シャルマ LIMBU:リンブ",
        "BIKASH:ビカス SURESH:スレス RAM:ラム ANIL:アニル RAJESH:ラジェス SANTOSH:サントス PRAKASH:プラカス DIPAK:ディパク "
        "KRISHNA:クリシュナ SAGAR:サガル NABIN:ナビン ROSHAN:ロサン",
        "SITA:シタ ANJALI:アンジャリ PUJA:プジャ SUNITA:スニタ ANITA:アニタ SARITA:サリタ GITA:ギタ BINITA:ビニタ "
        "KABITA:カビタ SABINA:サビナ LAXMI:ラクシュミ RITA:リタ",
    ),
    "ID": (
        "DWI:ドゥウィ TRI:トリ NUR:ヌル RIZKY:リズキ EKA:エカ DIAN:ディアン ADE:アデ ARI:アリ INDRA:インドラ REZA:レザ",
        "SANTOSO:サントソ WIJAYA:ウィジャヤ SAPUTRA:サプトラ HIDAYAT:ヒダヤット SETIAWAN:スティアワン PRASETYO:プラセティヨ "
        "KURNIAWAN:クルニアワン NUGROHO:ヌグロホ RAMADHAN:ラマダン GUNAWAN:グナワン SUSANTO:スサント FIRMANSYAH:フィルマンシャ",
        "LESTARI:レスタリ RAHAYU:ラハユ WULANDARI:ウランダリ RAHMAWATI:ラフマワティ ANGGRAINI:アングライニ PERMATASARI:プルマタサリ "
        "HANDAYANI:ハンダヤニ SAFITRI:サフィトリ WAHYUNI:ワフユニ NURHALIZA:ヌルハリザ SUSANTI:スサンティ KARTIKA:カルティカ",
    ),
    "BR": (
        "SILVA:シルバ SANTOS:サントス OLIVEIRA:オリヴェイラ SOUZA:ソウザ PEREIRA:ペレイラ LIMA:リマ COSTA:コスタ FERREIRA:フェレイラ "
        "RODRIGUES:ロドリゲス ALMEIDA:アルメイダ TANAKA:タナカ SATO:サトウ SUZUKI:スズキ NAKAMURA:ナカムラ RIBEIRO:リベイロ "
        "CARVALHO:カルヴァーリョ YAMAMOTO:ヤマモト GOMES:ゴメス",
        "LUCAS:ルーカス GABRIEL:ガブリエル RAFAEL:ハファエル JOAO_PEDRO:ジョアン_ペドロ MARCOS:マルコス "
        "CARLOS_EDUARDO:カルロス_エドゥアルド FELIPE:フェリペ BRUNO:ブルーノ THIAGO:チアゴ RODRIGO:ホドリゴ "
        "LUIZ_HENRIQUE:ルイス_エンリケ PAULO:パウロ",
        "ANA_PAULA:アナ_パウラ JULIANA:ジュリアナ FERNANDA:フェルナンダ MARIANA:マリアナ PATRICIA:パトリシア CAMILA:カミラ "
        "LETICIA:レチシア AMANDA:アマンダ BEATRIZ:ベアトリス MARIA_EDUARDA:マリア_エドゥアルダ LARISSA:ラリッサ CRISTINA:クリスチーナ",
    ),
    "MM": (
        "AUNG:アウン WIN:ウィン NAY:ネイ HTET:テッ MIN:ミン KHIN:キン THET:テッ YE:イェー MYO:ミョー MYAT:ミャッ THIN:ティン SU:スー",
        "KYAW_MOE:チョー_モー MIN_TUN:ミン_トゥン ZIN_OO:ジン_ウー MYINT_THEIN:ミン_テイン LIN_HTUN:リン_トゥン KO_KO:コ_コ "
        "NAING_WIN:ナイン_ウィン THU_RA:トゥ_ヤ PAING_SOE:パイン_ソー MOE_AUNG:モー_アウン",
        "MYAT_NOE:ミャッ_ノー HNIN_WAI:ニン_ウェー MON_THAN:モン_タン PHYU_PHYU:ピュー_ピュー THANDAR_AYE:タンダー_エー "
        "YADANAR_HTWE:ヤダナー_トゥエ SANDAR_LWIN:サンダー_ルウィン WAI_PHYO:ウェー_ピョー ZIN_MAR:ジン_マー THIRI_SOE:ティリ_ソー",
    ),
    "LK": (
        "PERERA:ペレラ FERNANDO:フェルナンド SILVA:シルワ DE_SILVA:デ_シルワ BANDARA:バンダーラ JAYASINGHE:ジャヤシンハ "
        "DISSANAYAKE:ディサナーヤカ HERATH:ヘーラト RATHNAYAKE:ラトナーヤカ GUNAWARDENA:グナワルダナ WICKRAMASINGHE:ウィクラマシンハ KUMARA:クマーラ",
        "NUWAN:ヌワン KASUN:カスン CHAMARA:チャマラ LAHIRU:ラヒル DILSHAN:ディルシャン SAMPATH:サンパト RUWAN:ルワン SANJEEWA:サンジーワ",
        "NIMALI:ニマリ CHATHURIKA:チャトゥリカ DILRUKSHI:ディルクシ SANDUNI:サンドゥニ KUMARI:クマーリ TILINI:ティリニ MADHAVI:マダヴィ HANSIKA:ハンシカ",
    ),
    "US": (
        "SMITH:スミス JOHNSON:ジョンソン WILLIAMS:ウィリアムズ BROWN:ブラウン JONES:ジョーンズ MILLER:ミラー DAVIS:デイビス "
        "WILSON:ウィルソン ANDERSON:アンダーソン TAYLOR:テイラー THOMAS:トーマス MOORE:ムーア MARTIN:マーティン LEE:リー "
        "THOMPSON:トンプソン WHITE:ホワイト CLARK:クラーク LEWIS:ルイス",
        "MICHAEL:マイケル DAVID:デイビッド JAMES:ジェームズ DANIEL:ダニエル JOHN:ジョン ROBERT:ロバート WILLIAM:ウィリアム "
        "CHRISTOPHER:クリストファー MATTHEW:マシュー JOSEPH:ジョセフ ANDREW:アンドリュー KEVIN:ケビン BRIAN:ブライアン ERIC:エリック",
        "EMILY:エミリー SARAH:サラ JESSICA:ジェシカ ASHLEY:アシュリー JENNIFER:ジェニファー ELIZABETH:エリザベス AMANDA:アマンダ "
        "RACHEL:レイチェル MEGAN:メーガン LAUREN:ローレン MARY:メアリー LINDA:リンダ KAREN:カレン NICOLE:ニコール",
    ),
    "TH": (
        "SAETANG:セータン SRISUK:シースック CHAIYASIT:チャイヤシット WONGSAWAT:ウォンサワット SOMBOON:ソムブーン RATTANAPORN:ラッタナポーン "
        "SUWAN:スワン THONGCHAI:トンチャイ BOONMEE:ブンミー KHAMDEE:カムディー PHROMMA:プロムマー INTHARA:インタラ",
        "SOMCHAI:ソムチャイ SOMSAK:ソムサック ANAN:アナン PRASERT:プラサート WICHAI:ウィチャイ NATTAPONG:ナッタポン "
        "KITTISAK:キッティサック THANAKORN:タナコーン",
        "SOMYING:ソムイン SUDA:スダー MALEE:マリー SIRIPORN:シリポーン WANIDA:ワニダ NATTAYA:ナッタヤー PIMCHANOK:ピムチャノック KANYA:カンヤー",
    ),
    "IN": (
        "SHARMA:シャルマ SINGH:シン KUMAR:クマール PATEL:パテル GUPTA:グプタ VERMA:ヴァルマ REDDY:レッディ NAIR:ナイル "
        "IYER:アイヤル MEHTA:メータ JOSHI:ジョシ RAO:ラオ DAS:ダス MISHRA:ミシュラ",
        "RAHUL:ラーフル AMIT:アミット RAJESH:ラジェーシュ VIJAY:ヴィジャイ SANJAY:サンジャイ ARJUN:アルジュン ROHIT:ローヒット "
        "VIKRAM:ヴィクラム SURESH:スレーシュ ANIL:アニル",
        "PRIYA:プリヤ ANJALI:アンジャリ NEHA:ネハ POOJA:プージャ DEEPIKA:ディーピカ KAVITA:カヴィタ SUNITA:スニタ DIVYA:ディヴィヤ "
        "SNEHA:スネハ LAKSHMI:ラクシュミ",
    ),
    "PE": (
        "QUISPE:キスペ FLORES:フローレス SANCHEZ:サンチェス GARCIA:ガルシア RODRIGUEZ:ロドリゲス ROJAS:ロハス HUAMAN:ワマン "
        "MAMANI:ママニ RAMOS:ラモス CASTRO:カストロ TORRES:トーレス VASQUEZ:バスケス HIGA:ヒガ OSHIRO:オオシロ",
        "JOSE_LUIS:ホセ_ルイス JUAN_CARLOS:フアン_カルロス LUIS_ALBERTO:ルイス_アルベルト CARLOS:カルロス JORGE:ホルヘ MIGUEL_ANGEL:ミゲル_アンヘル "
        "CESAR:セサル VICTOR:ビクトル",
        "MARIA_ELENA:マリア_エレナ ROSA:ロサ ANA_MARIA:アナ_マリア CARMEN:カルメン PATRICIA:パトリシア CLAUDIA:クラウディア "
        "LUZ_MARINA:ルス_マリナ MILAGROS:ミラグロス",
    ),
    "BD": (
        "RAHMAN:ラーマン ISLAM:イスラム HOSSAIN:ホサイン AHMED:アーメド KHAN:カーン ALAM:アラム HASAN:ハサン UDDIN:ウッディン "
        "CHOWDHURY:チョウドリ AKTER:アクテル SARKAR:サルカル MIAH:ミア",
        "MD_RAFIQUL:エムディ_ラフィクル MD_KAMAL:エムディ_カマル MOHAMMAD:モハンマド ABDUL:アブドゥル TANVIR:タンヴィル SAIFUL:サイフル "
        "MD_SHAHIN:エムディ_シャヒン ARIF:アリフ",
        "FATEMA:ファテマ NUSRAT:ヌスラト SHARMIN:シャルミン TASLIMA:タスリマ NASRIN:ナスリン FARHANA:ファルハナ RUMANA:ルマナ SABINA:サビナ",
    ),
    "PK": (
        "KHAN:カーン AHMED:アーメド ALI:アリ HUSSAIN:フセイン MALIK:マリク BUTT:バット IQBAL:イクバル SHAH:シャー AKHTAR:アクタル "
        "MAHMOOD:マフムード CHAUDHRY:チョードリー SIDDIQUI:シッディーキー",
        "MUHAMMAD:ムハンマド IMRAN:イムラン ASIF:アシフ USMAN:ウスマン BILAL:ビラール TARIQ:タリク ADNAN:アドナン FAISAL:ファイサル",
        "AYESHA:アイシャ FATIMA:ファティマ SANA:サナ SADIA:サディア NADIA:ナディア RABIA:ラビア MARYAM:マリヤム ZAINAB:ザイナブ",
    ),
    "KH": (
        "SOK:ソック CHAN:チャン CHEA:チア KIM:キム HENG:ヘン LIM:リム SENG:セン KEO:ケオ PICH:ピッチ MEAS:ミアス NHEM:ニェム OUK:ウック",
        "SOPHEAP:ソピアップ VANNAK:ワンナック DARA:ダラ RITHY:リティ VUTHY:ヴティ SAMNANG:サムナン PISETH:ピセット VEASNA:ヴィアスナー",
        "SREYMOM:スレイモム SOPHEA:ソピア CHANTHA:チャンター BOPHA:ボパー KUNTHEA:クンティア SREYNICH:スレイニッチ KALYAN:カリヤン THIDA:ティダー",
    ),
    "GB": (
        "SMITH:スミス JONES:ジョーンズ TAYLOR:テイラー WILLIAMS:ウィリアムズ BROWN:ブラウン DAVIES:デイヴィス EVANS:エヴァンス "
        "WILSON:ウィルソン ROBERTS:ロバーツ WALKER:ウォーカー WRIGHT:ライト HUGHES:ヒューズ GREEN:グリーン EDWARDS:エドワーズ",
        "JAMES:ジェームズ THOMAS:トーマス OLIVER:オリバー PAUL:ポール ANDREW:アンドリュー SIMON:サイモン PETER:ピーター STEPHEN:スティーブン",
        "EMMA:エマ CHARLOTTE:シャーロット SARAH:サラ LUCY:ルーシー CLAIRE:クレア HELEN:ヘレン OLIVIA:オリビア VICTORIA:ビクトリア",
    ),
    "MN": (
        "BATBAYAR:バトバヤル GANBOLD:ガンボルド DORJ:ドルジ ENKHBAYAR:エンフバヤル TSERENDORJ:ツェレンドルジ "
        "BATSAIKHAN:バトサイハン MUNKHBAT:ムンフバト ERDENE:エルデネ PUREV:プレブ",
        "BAT_ERDENE:バト_エルデネ TEMUULEN:テムーレン GANZORIG:ガンゾリグ BATBOLD:バトボルド OTGONBAYAR:オトゴンバヤル TUGULDUR:トゥグルドゥル "
        "ANAND:アナンド BILGUUN:ビルグーン",
        "OYUNCHIMEG:オユンチメグ ENKHTUYA:エンフトヤー NOMIN:ノミン SARNAI:サルナイ ALTANTSETSEG:アルタンツェツェグ BOLORMAA:ボロルマー "
        "ANU:アヌ NANDIN:ナンディン",
    ),
}


@dataclass(frozen=True)
class NamePart:
    kanji: str      # 漢字の氏名を持たない国では空
    roman: str
    kana: str


@cache
def name_parts(code: str) -> tuple[tuple[NamePart, ...], tuple[NamePart, ...], tuple[NamePart, ...]]:
    """(姓, 男性の名, 女性の名)。"""
    def parse(text: str) -> tuple[NamePart, ...]:
        out = []
        for item in text.split():
            *kanji, roman, kana = item.split(":")
            out.append(NamePart(kanji[0] if kanji else "", roman.replace("_", " "), kana.replace("_", " ")))
        return tuple(out)
    surnames, male, female = map(parse, _NAMES[code])
    return surnames, male, female


def parse_mix(text: str) -> dict[str, float]:
    """「CN=5,VN=3」を読む。書いた国だけを、その比で使う。"""
    mix: dict[str, float] = {}
    for item in text.split(","):
        code, sep, value = (x.strip() for x in item.partition("="))
        code = code.upper()
        if code not in NATIONALITIES:
            raise ValueError(f"国・地域のコードが分かりません: {code or item}（使えるもの: {', '.join(NATIONALITIES)}）")
        try:
            weight = float(value) if sep else 1.0
        except ValueError:
            weight = -1.0
        if not 0 <= weight < float("inf") or code in mix:
            raise ValueError(f"国・地域の比は「CN=5,VN=3」のように、0 以上の数で 1 回ずつ書いてください: {text}")
        mix[code] = weight
    if not sum(mix.values()):
        raise ValueError(f"国・地域の比がすべて 0 です: {text}")
    return mix


@cache
def _cum_weights(n: int) -> list[float]:
    """よくある姓ほど多く出るようにする（順位 r の重みは 1/(r+1)）。"""
    return list(accumulate(1 / (r + 1) for r in range(1, n + 1)))


def pick_name(code: str, sex: str, rng: random.Random) -> tuple[NamePart, NamePart]:
    surnames, male, female = name_parts(code)
    return rng.choices(surnames, cum_weights=_cum_weights(len(surnames)))[0], rng.choice(male if sex == "M" else female)
