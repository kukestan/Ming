from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Rank(str, Enum):
    COUNTY = "知县"
    PREFECT = "知府"
    PROVINCIAL = "布政使"
    MINISTRY = "六部官"
    CABINET = "入阁"


RANK_ORDER = tuple(Rank)


@dataclass(frozen=True)
class RankSpec:
    rank: Rank
    minimum: int
    maximum: int
    threshold: int
    salary: int
    supplement_cost: int
    bribe: int
    deck: str


RANK_SPECS: dict[Rank, RankSpec] = {
    Rank.COUNTY: RankSpec(Rank.COUNTY, 0, 9, 10, 10, 5, 50, "地方牌堆"),
    Rank.PREFECT: RankSpec(Rank.PREFECT, 10, 29, 30, 20, 10, 100, "地方牌堆"),
    Rank.PROVINCIAL: RankSpec(Rank.PROVINCIAL, 30, 69, 70, 40, 20, 200, "地方牌堆"),
    Rank.MINISTRY: RankSpec(Rank.MINISTRY, 70, 149, 150, 80, 40, 400, "京官牌堆"),
    Rank.CABINET: RankSpec(Rank.CABINET, 150, 150, 150, 0, 0, 0, "—"),
}


@dataclass(frozen=True)
class Card:
    number: int
    category: str
    location: str | None
    name: str
    difficulty: int
    merit: int
    oil: int

    @property
    def is_local(self) -> bool:
        return self.category.startswith("地方")

    @property
    def is_special(self) -> bool:
        return self.category.endswith("特殊") or self.category.endswith("特案")


_CARD_DATA = """
001|地方一般|-|水旱灾伤|5|5|14
002|地方一般|-|蝗蝻为害|4|4|10
003|地方一般|-|盗匪劫掠|4|4|12
004|地方一般|-|瘟疫流行|5|5|16
005|地方一般|-|河堤溃决|6|7|24
006|地方一般|-|漕运阻滞|4|4|18
007|地方一般|-|仓廪亏空|5|5|20
008|地方一般|-|词讼积压|3|3|8
009|地方一般|-|驿道失修|3|3|9
010|地方一般|-|学宫倾圮|3|3|8
011|地方一般|-|盐枭贩私|5|5|22
012|地方一般|-|矿课拖欠|4|4|16
013|地方一般|-|田赋逋欠|4|4|14
014|地方一般|-|流民入境|5|5|12
015|地方一般|-|军屯被占|4|4|16
016|地方一般|-|驿马倒毙|3|3|8
017|地方一般|-|城垣坍塌|4|4|18
018|地方一般|-|保甲废弛|3|3|8
019|地方一般|-|孤寡无依|3|3|8
020|地方一般|-|火耗加派|5|5|24
021|地方一般|-|灾民请赈|5|5|20
022|地方一般|-|商税短缺|4|4|14
023|地方一般|-|僧道度牒|3|3|9
024|地方一般|-|讼师把持|3|3|8
025|地方特殊|陕西|边镇缺饷|6|7|18
026|地方特殊|陕西|马政亏空|5|5|16
027|地方特殊|山西|盐池争界|5|5|20
028|地方特殊|山西|票号倒账|4|4|18
029|地方特殊|北直隶|皇庄侵地|6|7|22
030|地方特殊|北直隶|京官请托|5|5|14
031|地方特殊|山东|运河挑夫|5|5|16
032|地方特殊|山东|孔庙祀典|4|4|10
033|地方特殊|河南|黄河决口|6|7|28
034|地方特殊|河南|藩府庄田|5|5|22
035|地方特殊|南直隶|织造加派|5|5|26
036|地方特殊|南直隶|漕粮改折|4|4|20
037|地方特殊|浙江|海塘冲溃|6|7|22
038|地方特殊|浙江|丝织贡御|4|4|18
039|地方特殊|福建|海禁弛张|6|7|20
040|地方特殊|福建|倭寇犯境|6|7|12
041|地方特殊|江西|御器烧造|4|4|20
042|地方特殊|江西|税监横索|5|5|24
043|地方特殊|湖广|洞庭水患|6|7|24
044|地方特殊|湖广|苗疆抚剿|6|7|14
045|地方特殊|广东|市舶抽分|4|4|22
046|地方特殊|广东|海盗袭掠|5|5|16
047|地方特殊|广西|土司争袭|5|5|18
048|地方特殊|广西|狼兵征调|4|4|12
049|地方特殊|云南|矿课不足|5|5|16
050|地方特殊|云南|土司叛乱|6|7|10
051|地方特殊|贵州|苗乱蜂起|6|7|8
052|地方特殊|贵州|驿道断绝|5|5|12
053|地方特殊|四川|井盐壅滞|4|4|18
054|地方特殊|四川|木政采办|5|5|20
055|京官一般|-|廷议争执|5|5|20
056|京官一般|-|票拟留中|4|4|15
057|京官一般|-|言官纠劾|6|7|10
058|京官一般|-|九边告急|6|8|25
059|京官一般|-|宗藩请禄|5|5|30
060|京官一般|-|京察拾遗|5|6|35
061|京官一般|-|考选失公|6|7|40
062|京官一般|-|太仓告匮|6|8|30
063|京官一般|-|漕粮改折议|4|4|25
064|京官一般|-|盐引壅积|5|5|30
065|京官一般|-|会试提调|4|5|25
066|京官一般|-|朝贡失仪|4|4|10
067|京官一般|-|郊祀斋戒|3|3|0
068|京官一般|-|武举校射|3|3|8
069|京官一般|-|边饷冒领|6|7|45
070|京官一般|-|军械朽坏|4|4|25
071|京官一般|-|大狱久系|5|5|20
072|京官一般|-|秋审矜疑|5|6|15
073|京官一般|-|赃罚追比|4|4|20
074|京官一般|-|河工估销|6|7|50
075|京官一般|-|营缮冒估|6|7|45
076|京官一般|-|采木扰民|5|5|30
077|京官一般|-|经筵进讲|3|3|0
078|京官一般|-|弹章相攻|6|7|15
079|京官特案|吏部|京察大计|6|8|100
080|京官特案|户部|太仓盘库|6|8|200
081|京官特案|礼部|会试舞弊|6|8|80
082|京官特案|兵部|边饷核销|6|8|120
083|京官特案|刑部|钦定大狱|6|8|90
084|京官特案|工部|大工报销|6|8|180
085|京官特案|都察院|风闻奏事|6|8|100
086|京官特案|大理寺|冤狱平反|4|6|40
087|京官特案|吏部|铨选请托|5|6|45
088|京官特案|户部|钱法壅滞|5|5|60
089|京官特案|礼部|藩使入贡|5|6|35
090|京官特案|兵部|卫所清军|5|5|40
091|京官特案|刑部|律例修订|5|6|30
092|京官特案|工部|河工岁修|5|5|55
093|京官特案|都察院|巡按复命|5|6|40
094|京官特案|大理寺|疑狱驳正|5|5|30
"""


def _parse_cards() -> tuple[Card, ...]:
    cards: list[Card] = []
    for line in _CARD_DATA.strip().splitlines():
        number, category, location, name, difficulty, merit, oil = line.split("|")
        cards.append(
            Card(
                int(number),
                category,
                None if location == "-" else location,
                name,
                int(difficulty),
                int(merit),
                int(oil),
            )
        )
    return tuple(cards)


CARDS = _parse_cards()
CARD_BY_NUMBER = {card.number: card for card in CARDS}
LOCAL_CARDS = tuple(card for card in CARDS if card.is_local)
CAPITAL_CARDS = tuple(card for card in CARDS if not card.is_local)

PROVINCES = (
    "陕西", "山西", "北直隶", "山东", "河南", "南直隶", "浙江",
    "福建", "江西", "湖广", "广东", "广西", "云南", "贵州", "四川",
)
DEPARTMENTS = ("吏部", "户部", "礼部", "兵部", "刑部", "工部", "都察院", "大理寺")
CABINET = "内阁"

PROVINCE_DETAILS: dict[str, tuple[tuple[str, str], tuple[str, str]]] = {
    "陕西": (("西安府", "长安县"), ("延安府", "肤施县")),
    "山西": (("太原府", "阳曲县"), ("大同府", "大同县")),
    "北直隶": (("顺天府", "大兴县"), ("保定府", "清苑县")),
    "山东": (("济南府", "历城县"), ("兖州府", "滋阳县")),
    "河南": (("开封府", "祥符县"), ("河南府", "洛阳县")),
    "南直隶": (("应天府", "上元县"), ("苏州府", "吴县")),
    "浙江": (("杭州府", "钱塘县"), ("宁波府", "鄞县")),
    "福建": (("福州府", "闽县"), ("泉州府", "晋江县")),
    "江西": (("南昌府", "南昌县"), ("赣州府", "赣县")),
    "湖广": (("武昌府", "江夏县"), ("荆州府", "江陵县")),
    "广东": (("广州府", "南海县"), ("潮州府", "海阳县")),
    "广西": (("桂林府", "临桂县"), ("柳州府", "马平县")),
    "云南": (("云南府", "昆明县"), ("大理府", "太和县")),
    "贵州": (("贵阳府", "新贵县"), ("黎平府", "开泰县")),
    "四川": (("成都府", "成都县"), ("重庆府", "巴县")),
}


@dataclass(frozen=True)
class RuleConfig:
    dice_sides: int = 6

    @classmethod
    def competition(cls) -> "RuleConfig":
        return cls()


def rank_spec(rank: Rank) -> RankSpec:
    return RANK_SPECS[rank]


def next_rank(rank: Rank) -> Rank | None:
    index = RANK_ORDER.index(rank)
    return RANK_ORDER[index + 1] if index + 1 < len(RANK_ORDER) else None


def ring_neighbors(location: str, ring: tuple[str, ...]) -> tuple[str, str]:
    if location not in ring:
        raise ValueError(f"{location} 不在该环形地图中")
    index = ring.index(location)
    return ring[(index - 1) % len(ring)], ring[(index + 1) % len(ring)]


def province_neighbors(location: str) -> tuple[str, str]:
    return ring_neighbors(location, PROVINCES)


def province_map_subtitle(rank: Rank, province: str) -> str:
    details = PROVINCE_DETAILS[province]
    if rank == Rank.COUNTY:
        return f"{details[0][1]}·{details[1][1]}"
    if rank == Rank.PREFECT:
        return f"{details[0][0]}·{details[1][0]}"
    return "省治"


def department_neighbors(location: str) -> tuple[str, str]:
    return ring_neighbors(location, DEPARTMENTS)
