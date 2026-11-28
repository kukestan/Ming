from __future__ import annotations

import ast
import json
import random
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from .rules import (
    CABINET,
    CAPITAL_CARDS,
    DEPARTMENTS,
    LOCAL_CARDS,
    PROVINCES,
    Card,
    Rank,
    RANK_SPECS,
    RuleConfig,
    department_neighbors,
    next_rank,
    province_neighbors,
    rank_spec,
)


class AIPersona(str, Enum):
    HONEST = "honest"
    GREEDY = "greedy"
    MEDIOCRE = "mediocre"


PERSONA_LABELS = {
    AIPersona.HONEST: "清官",
    AIPersona.GREEDY: "贪官",
    AIPersona.MEDIOCRE: "庸官",
}


@dataclass
class PlayerState:
    player_id: int
    name: str
    is_ai: bool
    persona: AIPersona = AIPersona.HONEST
    rank: Rank = Rank.COUNTY
    merit: int = 0
    money: int = 0
    location: str = "四川"
    draw_pile: list[int] = field(default_factory=list)
    discard_pile: list[int] = field(default_factory=list)

    @property
    def spec(self):
        return rank_spec(self.rank)

    def to_dict(self) -> dict[str, Any]:
        return {
            "player_id": self.player_id,
            "name": self.name,
            "is_ai": self.is_ai,
            "persona": self.persona.value,
            "rank": self.rank.value,
            "merit": self.merit,
            "money": self.money,
            "location": self.location,
            "draw_pile": list(self.draw_pile),
            "discard_pile": list(self.discard_pile),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PlayerState":
        return cls(
            player_id=int(data["player_id"]),
            name=str(data["name"]),
            is_ai=bool(data["is_ai"]),
            persona=AIPersona(data.get("persona", AIPersona.HONEST.value)),
            rank=Rank(data["rank"]),
            merit=int(data["merit"]),
            money=max(0, int(data["money"])),
            location=str(data["location"]),
            draw_pile=[int(value) for value in data["draw_pile"]],
            discard_pile=[int(value) for value in data["discard_pile"]],
        )


class GameEngine:
    """实现六步回合、三选一处理、补点、封顶与升迁。"""

    def __init__(
        self,
        player_setups: list[tuple[str, bool] | tuple[str, bool, AIPersona]],
        config: RuleConfig | None = None,
        seed: int | None = None,
        starting_province: str = "四川",
    ) -> None:
        if not 2 <= len(player_setups) <= 4:
            raise ValueError("游戏必须由 2—4 名玩家进行")
        if starting_province not in PROVINCES:
            raise ValueError("无效的起始省")
        self.config = config or RuleConfig.competition()
        self.seed = int(random.randrange(1, 2**63)) if seed is None else int(seed)
        self.rng = random.Random(self.seed)
        self.starting_province = starting_province
        self.players: list[PlayerState] = []
        for player_id, setup in enumerate(player_setups):
            name, is_ai = setup[:2]
            persona = AIPersona(setup[2]) if len(setup) == 3 else AIPersona.HONEST
            player = PlayerState(player_id, name, is_ai, persona=persona, location=starting_province)
            deck = [card.number for card in LOCAL_CARDS]
            self.rng.shuffle(deck)
            player.draw_pile = deck
            self.players.append(player)
        self.current_player_index = 0
        self.turn_number = 1
        self.phase = "move"
        self.current_card: Card | None = None
        self.die: int | None = None
        self.winner: int | None = None
        self.message = "选择左侧或右侧相邻职地。"
        self.history: list[str] = []
        self._record(self.message)

    @property
    def current(self) -> PlayerState:
        return self.players[self.current_player_index]

    @property
    def current_spec(self):
        return self.current.spec

    @property
    def is_local_player(self) -> bool:
        return self.current.rank in {Rank.COUNTY, Rank.PREFECT, Rank.PROVINCIAL}

    @property
    def neighbors(self) -> tuple[str, str]:
        return province_neighbors(self.current.location) if self.is_local_player else department_neighbors(self.current.location)

    @property
    def step(self) -> int:
        return {
            "move": 1,
            "salary": 2,
            "draw": 3,
            "decision": 5,
            "supplement": 5,
            "result": 6,
            "ministry_choice": 6,
            "end": 6,
            "game_over": 6,
        }.get(self.phase, 0)

    def _record(self, text: str) -> None:
        self.history.append(text)
        if len(self.history) > 200:
            self.history = self.history[-200:]

    def move_to(self, location: str) -> bool:
        if self.phase != "move" or location not in self.neighbors:
            return False
        self.current.location = location
        self.phase = "salary"
        self.message = f"{self.current.name}换任至{location}。"
        self._record(self.message)
        return True

    def collect_salary(self) -> bool:
        if self.phase != "salary":
            return False
        amount = self.current_spec.salary
        self.current.money += amount
        self.phase = "draw"
        self.message = f"领取俸禄 {amount} 两。"
        self._record(self.message)
        return True

    def draw_card(self) -> bool:
        if self.phase != "draw":
            return False
        if not self.current.draw_pile:
            self.current.draw_pile = self.current.discard_pile
            self.current.discard_pile = []
            self.rng.shuffle(self.current.draw_pile)
            self._record(f"{self.current.name}洗回了弃牌堆。")
        if not self.current.draw_pile:
            raise RuntimeError("牌堆为空，无法抽卡")
        card_number = self.current.draw_pile.pop()
        from .rules import CARD_BY_NUMBER

        self.current_card = CARD_BY_NUMBER[card_number]
        self.die = None
        card = self.current_card
        if card.location and card.location != self.current.location:
            self.current.location = card.location
            self.phase = "decision"
            self.message = f"人随案走，直接赴任{card.location}。"
        else:
            self.phase = "decision"
            self.message = f"翻出政务卡：{card.name}。"
        if self.phase == "decision":
            self.die = self.rng.randint(1, self.config.dice_sides)
            self.message += f" 掷骰 {self.die} 点，请选择处理方式。"
        self._record(self.message)
        return True

    def decide(self, action: str) -> bool:
        if self.phase not in {"decision", "supplement"} or self.current_card is None:
            return False
        card = self.current_card
        if action == "honest":
            if self.phase == "supplement":
                return False
            if self.die is None:
                self.die = self.rng.randint(1, self.config.dice_sides)
            self._record(f"{self.current.name}实办，使用已掷出的 {self.die} 点。")
            if self.die >= card.difficulty:
                self._succeed()
            else:
                self.phase = "supplement"
                self.message = f"掷骰 {self.die} 点，低于难度 {card.difficulty}。可选择补点或接受失败。"
        elif action == "corrupt":
            self._change_merit(-card.difficulty)
            self.current.money += card.oil
            self._discard_current()
            self.phase = "result"
            self.message = f"贪墨：政绩减少 {card.difficulty}（不低于本阶下限），取得油水 {card.oil} 两。"
        elif action == "neglect":
            salary = self.current_spec.salary
            self.current.money = max(0, self.current.money - salary)
            self._discard_current()
            self.phase = "result"
            self.message = f"摆烂：缴纳当月俸禄 {salary} 两，该卡作废，不扣政绩。"
        else:
            return False
        self._record(self.message)
        return True

    def supplement_cost(self) -> int:
        if self.current_card is None or self.die is None:
            return 0
        missing = max(0, self.current_card.difficulty - self.die)
        return missing * self.current_spec.supplement_cost

    def can_supplement(self) -> bool:
        return self.current.money >= self.supplement_cost()

    def resolve_supplement(self, pay: bool) -> bool:
        if self.phase != "supplement" or self.current_card is None:
            return False
        cost = self.supplement_cost()
        if pay and not self.can_supplement():
            return False
        if pay:
            self.current.money -= cost
            self._record(f"{self.current.name}补点办成，支付 {cost} 两。")
            self._succeed()
        else:
            difficulty = self.current_card.difficulty
            self._change_merit(-difficulty)
            self._discard_current()
            self.phase = "result"
            self.message = f"实办失败，政绩减少 {difficulty}（不低于本阶下限）。"
            self._record(self.message)
        return True

    def _succeed(self) -> None:
        if self.current_card is None:
            return
        card = self.current_card
        before = self.current.merit
        self.current.merit = min(self.current_spec.threshold, before + card.merit)
        gained = self.current.merit - before
        self.current.money += card.merit
        self._discard_current()
        self.phase = "result"
        capped = card.merit - gained
        suffix = f"，超额 {capped} 点政绩作废" if capped else ""
        self.message = f"实办成功：政绩 +{gained}{suffix}，赏银 +{card.merit} 两。"
        self._record(self.message)

    def _change_merit(self, delta: int) -> None:
        self.current.merit = max(self.current_spec.minimum, self.current.merit + delta)

    def _discard_current(self) -> None:
        if self.current_card is not None:
            self.current.discard_pile.append(self.current_card.number)
            self.current_card = None

    def finish_result(self) -> bool:
        if self.phase != "result":
            return False
        upcoming = next_rank(self.current.rank)
        if upcoming is None:
            self.phase = "end"
            return True
        upcoming_spec = rank_spec(upcoming)
        if self.current.merit < upcoming_spec.minimum:
            self.phase = "end"
            self.message = "政绩未达升官门槛。"
            return True
        bribe = self.current_spec.bribe
        if self.current.money < bribe:
            self.phase = "end"
            self.message = f"已达门槛，但贿赂尚缺 {bribe - self.current.money} 两，暂不升迁。"
            self._record(self.message)
            return True
        self.current.money -= bribe
        old_rank = self.current.rank
        self.current.rank = upcoming
        self.current.merit = upcoming_spec.minimum
        self._record(
            f"{self.current.name}缴纳贿赂 {bribe} 两，由{old_rank.value}升为{upcoming.value}，政绩重置为 {upcoming_spec.minimum}。"
        )
        if upcoming == Rank.CABINET:
            self.current.location = CABINET
            self.winner = self.current_player_index
            self.phase = "game_over"
            self.message = f"{self.current.name}入阁拜相，赢得本局！"
            self._record(self.message)
            return True
        if upcoming == Rank.MINISTRY:
            self.current.draw_pile = [card.number for card in CAPITAL_CARDS]
            self.current.discard_pile = []
            self.rng.shuffle(self.current.draw_pile)
            self._record(f"{self.current.name}改用京官牌堆。")
            self.current.location = ""
            self.phase = "ministry_choice"
            self.message = "升入六部，请自选一署起任。"
        else:
            self.phase = "end"
            self.message = f"升迁完成，现任{upcoming.value}。"
        self._record(self.message)
        return True

    def choose_ministry(self, location: str) -> bool:
        if self.phase != "ministry_choice" or location not in DEPARTMENTS:
            return False
        self.current.location = location
        self.phase = "end"
        self.message = f"定署为{location}，下回合从此处起算。"
        self._record(self.message)
        return True

    def end_turn(self) -> bool:
        if self.phase != "end" or self.winner is not None:
            return False
        self.current_player_index = (self.current_player_index + 1) % len(self.players)
        if self.current_player_index == 0:
            self.turn_number += 1
        self.phase = "move"
        self.current_card = None
        self.die = None
        self.message = f"轮到{self.current.name}，请选择相邻职地。"
        self._record(self.message)
        return True

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 2,
            "seed": self.seed,
            "rng_state": repr(self.rng.getstate()),
            "config": asdict(self.config),
            "starting_province": self.starting_province,
            "players": [player.to_dict() for player in self.players],
            "current_player_index": self.current_player_index,
            "turn_number": self.turn_number,
            "phase": self.phase,
            "current_card": self.current_card.number if self.current_card else None,
            "die": self.die,
            "winner": self.winner,
            "message": self.message,
            "history": list(self.history),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GameEngine":
        version = int(data.get("version", 1))
        if version not in {1, 2}:
            raise ValueError("不支持的存档版本")
        engine = cls.__new__(cls)
        engine.seed = int(data["seed"])
        engine.rng = random.Random(engine.seed)
        if data.get("rng_state"):
            engine.rng.setstate(ast.literal_eval(data["rng_state"]))
        engine.config = (
            RuleConfig.competition()
            if version == 1
            else RuleConfig(**data.get("config", {}))
        )
        engine.starting_province = str(data["starting_province"])
        engine.players = [PlayerState.from_dict(player) for player in data["players"]]
        engine.current_player_index = int(data["current_player_index"])
        if version == 1:
            player_count = len(data["players"])
            engine.turn_number = (int(data["turn_number"]) - 1) // player_count + 1
        else:
            engine.turn_number = int(data["turn_number"])
        engine.phase = str(data["phase"])
        card_number = data.get("current_card")
        from .rules import CARD_BY_NUMBER

        engine.current_card = CARD_BY_NUMBER[int(card_number)] if card_number is not None else None
        engine.die = int(data["die"]) if data.get("die") is not None else None
        if engine.phase == "decision" and engine.die is None and engine.current_card is not None:
            engine.die = engine.rng.randint(1, engine.config.dice_sides)
        engine.winner = int(data["winner"]) if data.get("winner") is not None else None
        engine.message = str(data.get("message", ""))
        engine.history = list(data.get("history", []))
        return engine

    def save(self, path: str | Path) -> None:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(destination)

    @classmethod
    def load(cls, path: str | Path) -> "GameEngine":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def ai_move(engine: GameEngine) -> str:
    return engine.rng.choice(engine.neighbors)


def ai_action(engine: GameEngine) -> str:
    card = engine.current_card
    player = engine.current
    if card is None:
        return "honest"
    missing = max(1, card.difficulty - (engine.die or 0))
    cost = missing * player.spec.supplement_cost
    if player.persona == AIPersona.GREEDY:
        if card.oil >= 12 and player.merit < player.spec.threshold and engine.rng.random() < 0.28:
            return "corrupt"
    if player.persona == AIPersona.MEDIOCRE:
        chance = 0.30 if card.oil == 0 or player.money < cost else 0.16
        if player.merit < player.spec.threshold and engine.rng.random() < chance:
            return "neglect"
    if engine.die is not None and engine.die >= card.difficulty:
        return "honest"
    at_floor = player.merit <= player.spec.minimum + card.difficulty
    if at_floor and card.oil > 0:
        return "corrupt"
    if player.money < cost and card.oil >= 12:
        return "corrupt"
    if card.oil == 0 and player.money < cost and player.merit == player.spec.minimum:
        return "neglect"
    return "honest"


def ai_supplement(engine: GameEngine) -> bool:
    if not engine.can_supplement() or engine.current_card is None or engine.die is None:
        return False
    if engine.current.persona == AIPersona.MEDIOCRE:
        missing = engine.current_card.difficulty - engine.die
        if missing > 1 and engine.rng.random() < 0.25:
            return False
    return True


def ai_ministry(engine: GameEngine) -> str:
    return engine.rng.choice(DEPARTMENTS)
