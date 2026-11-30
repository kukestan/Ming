from __future__ import annotations

import os
import random
import shutil
import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, ttk

from .engine import (
    AIPersona,
    PERSONA_LABELS,
    GameEngine,
    ai_action,
    ai_ministry,
    ai_move,
    ai_supplement,
)
from .rules import (
    CABINET,
    DEPARTMENTS,
    PROVINCES,
    Rank,
    RuleConfig,
    province_map_subtitle,
)


class MingGameApp(tk.Tk):
    COLORS = {
        "bg": "#20272b",
        "panel": "#2c353a",
        "paper": "#f1e6cf",
        "paper_dark": "#ddc9a4",
        "ink": "#262a2c",
        "muted": "#aeb8ba",
        "gold": "#c7a365",
        "red": "#a44a3f",
        "jade": "#4f7b6b",
        "line": "#566267",
    }

    def __init__(self) -> None:
        super().__init__()
        self.title("大明官场 · 升迁记")
        self.geometry("1280x860")
        self.minsize(1120, 800)
        self.configure(bg=self.COLORS["bg"])
        self.engine: GameEngine | None = None
        self.handoff = False
        self.ai_scheduled = False
        self.ai_after_id: str | None = None
        project_root = Path(__file__).resolve().parent.parent
        self.save_path = project_root / "saves" / "save.json"
        legacy_save_path = Path(os.environ.get("APPDATA", Path.home())) / "MingOfficial" / "save.json"
        if not self.save_path.exists() and legacy_save_path.exists():
            try:
                self.save_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(legacy_save_path, self.save_path)
            except OSError:
                pass
        self.human_count = tk.IntVar(value=1)
        self.total_count = tk.IntVar(value=2)
        self.start_province = tk.StringVar(value="四川")
        self.ai_persona_choices: dict[str, str] = {}
        self.ai_persona_vars: dict[str, tk.StringVar] = {}
        self.ai_setup_frame: tk.Frame | None = None
        self.game_layout = False
        self.player_overview: ttk.Treeview | None = None
        self.steps_frame: tk.Frame | None = None
        self.step_labels: list[tk.Label] = []
        self.board_state: tuple | None = None
        self.total_count.trace_add("write", self._counts_changed)
        self.human_count.trace_add("write", self._counts_changed)
        self.font_name = self._detect_font()
        self.font_body = tkfont.Font(family=self.font_name, size=11)
        self.font_small = tkfont.Font(family=self.font_name, size=9)
        self.font_title = tkfont.Font(family=self.font_name, size=28, weight="bold")
        self.font_h2 = tkfont.Font(family=self.font_name, size=16, weight="bold")
        self.font_card = tkfont.Font(family=self.font_name, size=20, weight="bold")
        self.content = tk.Frame(self, bg=self.COLORS["bg"])
        self.content.pack(fill="both", expand=True, padx=18, pady=12)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_title()

    def _detect_font(self) -> str:
        available = set(tkfont.families(self))
        for name in ("Microsoft YaHei", "微软雅黑", "SimHei", "黑体"):
            if name in available:
                return name
        return "TkDefaultFont"

    def cancel_ai(self) -> None:
        if self.ai_after_id is not None:
            try:
                self.after_cancel(self.ai_after_id)
            except tk.TclError:
                pass
        self.ai_after_id = None
        self.ai_scheduled = False

    def clear(self) -> None:
        self.cancel_ai()
        for widget in self.content.winfo_children():
            widget.destroy()
        self.ai_setup_frame = None
        self.ai_persona_vars = {}
        self.game_layout = False
        self.player_overview = None
        self.steps_frame = None
        self.step_labels = []
        self.board_state = None

    def label(self, parent, text="", size="body", fg=None, bg=None, **kwargs):
        font = {"body": self.font_body, "small": self.font_small, "title": self.font_title, "h2": self.font_h2, "card": self.font_card}[size]
        return tk.Label(
            parent,
            text=text,
            font=font,
            fg=fg or self.COLORS["paper"],
            bg=bg or self.COLORS["panel"],
            anchor="w",
            **kwargs,
        )

    def button(self, parent, text, command, width=14, bg=None, state=tk.NORMAL):
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=self.font_body,
            width=width,
            relief="flat",
            bd=0,
            padx=10,
            pady=8,
            bg=bg or self.COLORS["jade"],
            fg=self.COLORS["paper"],
            activebackground=self.COLORS["gold"],
            activeforeground=self.COLORS["ink"],
            state=state,
            cursor="hand2",
        )

    def panel(self, parent, bg=None):
        return tk.Frame(parent, bg=bg or self.COLORS["panel"], padx=14, pady=14)

    def show_title(self) -> None:
        self.clear()
        self.handoff = False
        header = tk.Frame(self.content, bg=self.COLORS["bg"])
        header.pack(fill="x", pady=(0, 18))
        self.label(header, "大明官场 · 升迁记", "title", bg=self.COLORS["bg"]).pack(anchor="w")
        self.label(header, "Python 电脑版  |  2—4 人竞速升官  |  无淘汰、无降职", fg=self.COLORS["muted"], bg=self.COLORS["bg"]).pack(anchor="w", pady=(4, 0))

        body = tk.Frame(self.content, bg=self.COLORS["bg"])
        body.pack(fill="both", expand=True)
        setup = self.panel(body)
        setup.pack(side="left", fill="both", expand=True, padx=(0, 10))
        info = self.panel(body)
        info.pack(side="right", fill="both", expand=True, padx=(10, 0))

        self.label(setup, "开局设置", "h2").pack(anchor="w", pady=(0, 14))
        row = tk.Frame(setup, bg=self.COLORS["panel"])
        row.pack(fill="x", pady=5)
        self.label(row, "玩家人数").pack(side="left")
        ttk.Spinbox(row, from_=2, to=4, width=5, textvariable=self.total_count, font=self.font_body).pack(side="right")
        row = tk.Frame(setup, bg=self.COLORS["panel"])
        row.pack(fill="x", pady=5)
        self.label(row, "真人玩家（其余为电脑）").pack(side="left")
        ttk.Spinbox(row, from_=1, to=4, width=5, textvariable=self.human_count, font=self.font_body).pack(side="right")
        row = tk.Frame(setup, bg=self.COLORS["panel"])
        row.pack(fill="x", pady=5)
        self.label(row, "起始省").pack(side="left")
        ttk.Combobox(row, values=PROVINCES, width=10, state="readonly", textvariable=self.start_province, font=self.font_body).pack(side="right")
        self.label(setup, "电脑人设（逐名指定）", "h2").pack(anchor="w", pady=(12, 6))
        self.ai_setup_frame = tk.Frame(setup, bg=self.COLORS["panel"])
        self.ai_setup_frame.pack(fill="x")
        self.refresh_ai_setup()
        self.label(
            setup,
            "每名电脑可分别选择清官、贪官、庸官或随机；三者都以入阁为目标。",
            "small",
            fg=self.COLORS["muted"],
            wraplength=430,
            justify="left",
        ).pack(anchor="w", pady=(4, 10))

        self.label(setup, "竞赛定稿规则", "h2").pack(anchor="w", pady=(18, 8))
        self.label(
            setup,
            "属地不符：人随案走；升入六部：自选一署。",
            fg=self.COLORS["muted"],
            wraplength=430,
            justify="left",
        ).pack(anchor="w", pady=(0, 12))

        actions = tk.Frame(setup, bg=self.COLORS["panel"])
        actions.pack(fill="x", pady=(8, 0))
        self.button(actions, "开始新局", self.new_game, width=16, bg=self.COLORS["red"]).pack(side="left", padx=(0, 8))
        self.button(actions, "继续存档", self.load_game, width=16, state=tk.NORMAL if self.save_path.exists() else tk.DISABLED).pack(side="left", padx=(0, 8))
        self.button(actions, "退出", self.on_close, width=10).pack(side="right")

        self.label(info, "游戏目标", "h2").pack(anchor="w")
        self.label(
            info,
            "从七品知县做起，通过实办、贪墨或摆烂处理政务卡。"
            "政绩达到门槛且缴清贿赂即可升迁；先入阁者获胜。",
            wraplength=440,
            justify="left",
        ).pack(anchor="w", pady=(8, 16))
        self.label(info, "每回合六步", "h2").pack(anchor="w")
        self.label(
            info,
            "1 换任：地方官去隔壁省，京官去隔壁署\n"
            "2 领俸禄：按当前官阶领取\n"
            "3 抽卡：地方牌堆 54 张，京官牌堆 40 张\n"
            "4 赴任：特殊卡属地不符时人随案走\n"
            "5 处理：实办 / 贪墨 / 摆烂\n"
            "6 升迁：达到门槛并缴清贿赂",
            wraplength=440,
            justify="left",
        ).pack(anchor="w", pady=(8, 16))
        self.label(info, "棋盘资料", "h2").pack(anchor="w")
        self.label(
            info,
            "省 15 · 府 30 · 县 30 · 中央 9 格，共 84 格。\n"
            "地方官在 15 省环上逐格换任；六部官在 8 署环上逐格换任。",
            fg=self.COLORS["muted"],
            wraplength=440,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))

    def _counts_changed(self, *_args) -> None:
        if self.ai_setup_frame is not None:
            self.refresh_ai_setup()

    def refresh_ai_setup(self) -> None:
        assert self.ai_setup_frame is not None
        for widget in self.ai_setup_frame.winfo_children():
            widget.destroy()
        self.ai_persona_vars = {}
        humans = self.human_count.get()
        total = self.total_count.get()
        ai_names = ["电脑甲", "电脑乙", "电脑丙", "电脑丁"]
        options = [PERSONA_LABELS[persona] for persona in AIPersona] + ["随机"]
        for index in range(humans, total):
            name = ai_names[index - humans]
            row = tk.Frame(self.ai_setup_frame, bg=self.COLORS["panel"])
            row.pack(fill="x", pady=3)
            self.label(row, name).pack(side="left")
            variable = tk.StringVar(value=self.ai_persona_choices.get(name, PERSONA_LABELS[AIPersona.HONEST]))
            variable.trace_add(
                "write",
                lambda *_args, name=name, variable=variable: self.ai_persona_choices.__setitem__(name, variable.get()),
            )
            self.ai_persona_vars[name] = variable
            ttk.Combobox(row, values=options, width=10, state="readonly", textvariable=variable, font=self.font_body).pack(side="right")
        if humans >= total:
            self.label(self.ai_setup_frame, "本局没有电脑玩家。", "small", fg=self.COLORS["muted"]).pack(anchor="w")

    def new_game(self) -> None:
        total = self.total_count.get()
        humans = self.human_count.get()
        if humans > total:
            messagebox.showwarning("开局设置", "真人玩家人数不能超过总玩家人数。")
            return
        names = ["玩家甲", "玩家乙", "玩家丙", "玩家丁"]
        ai_names = ["电脑甲", "电脑乙", "电脑丙", "电脑丁"]
        setups = []
        for index in range(total):
            is_ai = index >= humans
            if is_ai:
                name = ai_names[index - humans]
                persona_choice = self.ai_persona_choices.get(name, PERSONA_LABELS[AIPersona.HONEST])
                selected_persona = next(
                    (persona for persona, label in PERSONA_LABELS.items() if label == persona_choice),
                    AIPersona.HONEST,
                )
                persona = random.choice(tuple(AIPersona)) if persona_choice == "随机" else selected_persona
                setups.append((name, True, persona))
            else:
                setups.append((names[index], False))
        self.engine = GameEngine(setups, RuleConfig.competition(), starting_province=self.start_province.get())
        self.handoff = False
        self.refresh()

    def load_game(self) -> None:
        try:
            self.engine = GameEngine.load(self.save_path)
            self.handoff = False
            self.refresh()
        except (OSError, ValueError, KeyError, TypeError):
            messagebox.showerror("读取失败", "存档不存在或已损坏。")

    def save_game(self, notify: bool = False) -> None:
        if self.engine is None:
            return
        try:
            self.engine.save(self.save_path)
            if notify:
                messagebox.showinfo("保存", "进度已保存。")
        except OSError:
            if notify:
                messagebox.showerror("保存失败", "无法写入存档目录。")

    def on_close(self) -> None:
        self.save_game()
        self.cancel_ai()
        self.destroy()

    def refresh(self) -> None:
        self.cancel_ai()
        if self.engine is None:
            self.show_title()
            return
        if self.handoff:
            self.show_handoff()
            return
        if self.engine.phase == "game_over":
            self.show_victory()
            return
        if not self.game_layout:
            self.show_game()
        else:
            self.update_game()
        self.save_game()
        if self.engine.current.is_ai:
            self.ai_scheduled = True
            engine = self.engine
            self.ai_after_id = self.after(650, lambda: self.ai_step(engine))

    def show_handoff(self) -> None:
        self.clear()
        assert self.engine is not None
        wrapper = self.panel(self.content)
        wrapper.pack(expand=True)
        self.label(wrapper, "回合交接", "title").pack(pady=(30, 16))
        self.label(wrapper, f"请将电脑交给 {self.engine.current.name}", "h2").pack(pady=8)
        self.label(wrapper, "其他玩家请勿查看屏幕。准备好后开始本回合。", fg=self.COLORS["muted"]).pack(pady=8)
        self.button(wrapper, f"我是{self.engine.current.name}，开始回合", self.begin_handoff, width=28, bg=self.COLORS["red"]).pack(pady=24)

    def begin_handoff(self) -> None:
        self.handoff = False
        self.refresh()

    def ai_step(self, expected_engine: GameEngine | None = None) -> None:
        if expected_engine is not None and expected_engine is not self.engine:
            return
        self.ai_after_id = None
        self.ai_scheduled = False
        if self.engine is None or not self.engine.current.is_ai or self.engine.phase == "game_over":
            return
        engine = self.engine
        phase = engine.phase
        if phase == "move":
            engine.move_to(ai_move(engine))
        elif phase == "salary":
            engine.collect_salary()
        elif phase == "draw":
            engine.draw_card()
        elif phase == "decision":
            engine.decide(ai_action(engine))
        elif phase == "supplement":
            if engine.can_supplement():
                engine.resolve_supplement(ai_supplement(engine))
            else:
                action = ai_action(engine)
                if action == "honest":
                    action = "corrupt" if engine.current_card.oil > 0 else "neglect"
                engine.decide(action)
        elif phase == "result":
            engine.finish_result()
        elif phase == "ministry_choice":
            engine.choose_ministry(ai_ministry(engine))
        elif phase == "end":
            engine.end_turn()
            if not engine.current.is_ai and sum(not player.is_ai for player in engine.players) > 1:
                self.handoff = True
        self.refresh()

    def show_game(self) -> None:
        self.clear()
        assert self.engine is not None
        engine = self.engine
        header = tk.Frame(self.content, bg=self.COLORS["bg"])
        header.pack(fill="x", pady=(0, 6))
        self.label(header, "大明官场 · 升迁记", "h2", bg=self.COLORS["bg"]).pack(side="left")
        self.turn_label = self.label(header, "", fg=self.COLORS["gold"], bg=self.COLORS["bg"])
        self.turn_label.pack(side="left", padx=18)
        self.button(header, "保存", lambda: self.save_game(True), width=8).pack(side="right", padx=5)
        self.button(header, "规则", self.show_rules, width=8).pack(side="right", padx=5)
        self.button(header, "标题", self.return_title, width=8, bg=self.COLORS["red"]).pack(side="right", padx=5)

        body = tk.Frame(self.content, bg=self.COLORS["bg"])
        body.pack(fill="both", expand=True)
        board_panel = self.panel(body)
        board_panel.pack(side="left", fill="both", expand=True, padx=(0, 10))
        side = self.panel(body)
        side.pack(side="right", fill="y", padx=(10, 0))
        side.configure(width=430)
        self.side = side

        self.label(board_panel, "职地棋盘", "h2").pack(anchor="w")
        self.board = tk.Canvas(
            board_panel,
            width=720,
            height=530,
            bg=self.COLORS["paper"],
            highlightthickness=0,
        )
        self.board.pack(fill="both", expand=True, pady=(8, 4))
        self.board.bind("<Button-1>", self.board_click)
        self.label(board_panel, "点击金色相邻职地即可换任；特殊卡赴任不受相邻限制。", "small", fg=self.COLORS["muted"]).pack(anchor="w")

        self.draw_player_overview(side)
        self.current_title = self.label(side, "", "h2")
        self.current_title.pack(anchor="w", pady=(6, 0))
        self.current_persona = self.label(side, "", fg=self.COLORS["gold"])
        self.current_persona.pack(anchor="w")
        spec = engine.current_spec
        stats = tk.Frame(side, bg=self.COLORS["panel"])
        stats.pack(fill="x", pady=5)
        self.stats_label = self.label(stats, "", wraplength=390, justify="left")
        self.stats_label.pack(anchor="w")
        self.draw_steps(side)
        self.message_label = self.label(side, "", fg=self.COLORS["gold"], wraplength=390, justify="left")
        self.message_label.pack(anchor="w", pady=8)
        self.action_area = tk.Frame(side, bg=self.COLORS["panel"])
        self.action_area.pack(fill="both", expand=True, pady=(4, 0))

        history = tk.Frame(self.content, bg=self.COLORS["bg"])
        history.pack(fill="x", pady=(6, 0))
        self.label(history, "最近记录", "small", fg=self.COLORS["muted"], bg=self.COLORS["bg"]).pack(anchor="w")
        self.history_text = tk.Text(history, height=3, wrap="char", font=self.font_small, bg=self.COLORS["panel"], fg=self.COLORS["paper"], relief="flat", padx=8, pady=6)
        self.history_text.pack(fill="x")
        self.game_layout = True
        self.update_game()

    def update_game(self) -> None:
        assert self.engine is not None
        engine = self.engine
        self.turn_label.configure(text=f"第 {engine.turn_number} 回合  ·  当前：{engine.current.name}")
        board_state = (engine.current.rank, engine.current.location, engine.phase, engine.neighbors if engine.phase == "move" else ())
        if board_state != self.board_state:
            self.draw_board()
            self.board_state = board_state
        self.draw_player_overview(self.side)
        self.current_title.configure(text=f"{engine.current.name}  ·  {engine.current.rank.value}")
        persona_text = f"人设：{PERSONA_LABELS[engine.current.persona]}" if engine.current.is_ai else "真人玩家"
        self.current_persona.configure(text=f"{persona_text}  ·  目标：入阁")
        spec = engine.current_spec
        stat_lines = [
            f"政绩：{engine.current.merit}  /  本阶 {spec.minimum}—{spec.maximum}  /  门槛 {spec.threshold}",
            f"俸禄：{spec.salary} 两    补点：{spec.supplement_cost} 两／点    贿赂：{spec.bribe} 两",
            f"牌堆：抽 {len(engine.current.draw_pile)} / 弃 {len(engine.current.discard_pile)}",
        ]
        self.stats_label.configure(text="\n".join(stat_lines))
        self.draw_steps(self.side)
        self.message_label.configure(text=engine.message)
        for widget in self.action_area.winfo_children():
            widget.destroy()
        self.draw_actions()
        self.history_text.configure(state="normal")
        self.history_text.delete("1.0", "end")
        self.history_text.insert("1.0", "\n".join(engine.history[-8:]))
        self.history_text.configure(state="disabled")

    def draw_player_overview(self, parent) -> None:
        assert self.engine is not None
        columns = ("player", "status", "merit", "money", "location")
        headings = ("玩家", "人设 / 官阶", "政绩", "银两", "职地")
        widths = (78, 112, 52, 52, 66)
        if self.player_overview is None:
            self.label(parent, "玩家概况（实时）", "small", fg=self.COLORS["gold"]).pack(anchor="w")
            style = ttk.Style()
            style.configure(
                "PlayerOverview.Treeview",
                font=self.font_small,
                rowheight=22,
                background=self.COLORS["panel"],
                foreground=self.COLORS["paper"],
                fieldbackground=self.COLORS["panel"],
                borderwidth=0,
            )
            style.configure("PlayerOverview.Treeview.Heading", font=self.font_small)
            table = ttk.Treeview(parent, columns=columns, show="headings", height=len(self.engine.players), style="PlayerOverview.Treeview")
            table.tag_configure("current", background=self.COLORS["gold"], foreground=self.COLORS["ink"])
            for column, heading, width in zip(columns, headings, widths):
                table.heading(column, text=heading)
                table.column(column, width=width, anchor="center", stretch=False)
            table.pack(fill="x", pady=(2, 0))
            self.player_overview = table
        table = self.player_overview
        rows = table.get_children()
        if len(rows) != len(self.engine.players):
            table.delete(*rows)
            rows = [table.insert("", "end", values=()) for _ in self.engine.players]
        for index, (row, player) in enumerate(zip(rows, self.engine.players)):
            persona = PERSONA_LABELS[player.persona] if player.is_ai else "真人"
            name = f"{player.name}{'（当前）' if index == self.engine.current_player_index else ''}"
            values = (
                name,
                f"{persona}·{player.rank.value}",
                f"{player.merit}/{player.spec.threshold}",
                player.money,
                player.location or "待定署",
            )
            table.item(row, values=values, tags=("current",) if index == self.engine.current_player_index else ())

    def draw_steps(self, parent) -> None:
        names = ("换任", "领俸", "抽卡", "赴任", "处理", "升迁")
        current = self.engine.step if self.engine else 0
        if self.steps_frame is None:
            self.steps_frame = tk.Frame(parent, bg=self.COLORS["panel"])
            self.steps_frame.pack(fill="x", pady=4)
            self.step_labels = []
            for index, name in enumerate(names, 1):
                label = self.label(self.steps_frame, f"{index} {name}", "small", fg=self.COLORS["muted"])
                label.pack(side="left", padx=(0, 8))
                self.step_labels.append(label)
        for index, label in enumerate(self.step_labels, 1):
            label.configure(fg=self.COLORS["gold"] if index == current else self.COLORS["muted"])

    def draw_actions(self) -> None:
        assert self.engine is not None
        engine = self.engine
        if engine.current.is_ai:
            self.label(self.action_area, "电脑正在思考……", "h2", fg=self.COLORS["gold"]).pack(pady=30)
            return
        phase = engine.phase
        if phase == "move":
            left, right = engine.neighbors
            self.label(self.action_area, "选择相邻职地", "h2").pack(anchor="w", pady=(0, 10))
            row = tk.Frame(self.action_area, bg=self.COLORS["panel"])
            row.pack(fill="x")
            self.button(row, f"← {left}", lambda: self.human_move(left), width=16).pack(side="left", padx=(0, 8))
            self.button(row, f"{right} →", lambda: self.human_move(right), width=16).pack(side="left")
        elif phase == "salary":
            self.label(self.action_area, f"领取本月俸禄 {engine.current_spec.salary} 两", "h2").pack(anchor="w", pady=(0, 10))
            self.button(self.action_area, "领俸禄", self.human_salary, width=18).pack(anchor="w")
        elif phase == "draw":
            deck_name = engine.current_spec.deck
            self.label(self.action_area, f"从{deck_name}抽取一张政务卡", "h2").pack(anchor="w", pady=(0, 10))
            self.button(self.action_area, "抽卡", self.human_draw, width=18).pack(anchor="w")
        elif phase == "decision":
            self.draw_card_panel(engine.current_card)
            row = tk.Frame(self.action_area, bg=self.COLORS["panel"])
            row.pack(fill="x", pady=(12, 0))
            self.button(row, "实办", lambda: self.human_decide("honest"), width=12, bg=self.COLORS["jade"]).pack(side="left", padx=(0, 6))
            self.button(row, "贪墨", lambda: self.human_decide("corrupt"), width=12, bg=self.COLORS["red"]).pack(side="left", padx=(0, 6))
            self.button(row, "摆烂", lambda: self.human_decide("neglect"), width=12).pack(side="left")
        elif phase == "supplement":
            card = engine.current_card
            missing = card.difficulty - engine.die
            cost = engine.supplement_cost()
            self.label(self.action_area, "实办判定", "h2").pack(anchor="w")
            self.label(self.action_area, f"掷骰 {engine.die} 点  /  难度 {card.difficulty}\差 {missing} 点，补点需 {cost} 两。", wraplength=390).pack(anchor="w", pady=6)
            self.label(self.action_area, f"当前银两 {engine.current.money} 两，单价 {engine.current_spec.supplement_cost} 两／点。", "small", fg=self.COLORS["muted"], wraplength=390).pack(anchor="w")
            row = tk.Frame(self.action_area, bg=self.COLORS["panel"])
            row.pack(fill="x", pady=12)
            self.button(row, "补点办成", lambda: self.human_supplement(True), width=14, state=tk.NORMAL if engine.can_supplement() else tk.DISABLED).pack(side="left", padx=(0, 8))
            self.button(row, "接受失败", lambda: self.human_supplement(False), width=14, bg=self.COLORS["red"]).pack(side="left")
            choices = tk.Frame(self.action_area, bg=self.COLORS["panel"])
            choices.pack(fill="x", pady=(0, 8))
            self.label(choices, "也可改选", "small", fg=self.COLORS["muted"]).pack(side="left", padx=(0, 8))
            self.button(choices, "贪墨", lambda: self.human_decide("corrupt"), width=10, bg=self.COLORS["red"]).pack(side="left", padx=(0, 6))
            self.button(choices, "摆烂", lambda: self.human_decide("neglect"), width=10).pack(side="left")
        elif phase == "result":
            self.label(self.action_area, "本卡处理完毕", "h2").pack(anchor="w")
            self.label(self.action_area, engine.message, wraplength=390, justify="left").pack(anchor="w", pady=6)
            self.button(self.action_area, "升迁判定", self.human_finish_result, width=18).pack(anchor="w", pady=(10, 0))
        elif phase == "ministry_choice":
            self.label(self.action_area, "升入六部：自选一署起任", "h2").pack(anchor="w", pady=(0, 10))
            grid = tk.Frame(self.action_area, bg=self.COLORS["panel"])
            grid.pack(fill="x")
            for index, department in enumerate(DEPARTMENTS):
                self.button(grid, department, lambda value=department: self.human_ministry(value), width=10).grid(row=index // 4, column=index % 4, padx=5, pady=5)
        elif phase == "end":
            self.label(self.action_area, "回合即将结束", "h2").pack(anchor="w")
            self.button(self.action_area, "结束回合", self.human_end_turn, width=18, bg=self.COLORS["red"]).pack(anchor="w", pady=12)

    def draw_card_panel(self, card) -> None:
        frame = tk.Frame(self.action_area, bg=self.COLORS["paper"], padx=12, pady=12)
        frame.pack(fill="x")
        self.label(frame, f"No.{card.number:03d}  ·  {card.category}", "small", fg=self.COLORS["red"], bg=self.COLORS["paper"]).pack(anchor="w")
        self.label(frame, card.name, "card", fg=self.COLORS["ink"], bg=self.COLORS["paper"]).pack(anchor="w", pady=4)
        location = card.location or "无属地"
        self.label(frame, f"属地：{location}    难度：{'★' * card.difficulty}", fg=self.COLORS["ink"], bg=self.COLORS["paper"]).pack(anchor="w")
        self.label(frame, f"已掷骰：{self.engine.die} 点", fg=self.COLORS["red"], bg=self.COLORS["paper"]).pack(anchor="w")
        self.label(frame, f"政绩 +{card.merit}    赏银 +{card.merit}    油水 +{card.oil}", fg=self.COLORS["ink"], bg=self.COLORS["paper"]).pack(anchor="w", pady=(4, 0))

    def draw_board(self) -> None:
        assert self.engine is not None
        canvas = self.board
        canvas.delete("all")
        engine = self.engine
        if engine.is_local_player:
            self.draw_province_ring(canvas)
        else:
            self.draw_capital_grid(canvas)

    def draw_province_ring(self, canvas: tk.Canvas) -> None:
        import math

        engine = self.engine
        center_x, center_y = 360, 265
        radius_x, radius_y = 292, 205
        points = []
        for index, _ in enumerate(PROVINCES):
            angle = -math.pi / 2 + index * 2 * math.pi / len(PROVINCES)
            points.append((center_x + radius_x * math.cos(angle), center_y + radius_y * math.sin(angle)))
        canvas.create_polygon(*[coordinate for point in points for coordinate in point], outline=self.COLORS["line"], width=3, fill="")
        self.board_nodes = []
        for index, (province, (x, y)) in enumerate(zip(PROVINCES, points)):
            left, right = engine.neighbors
            available = engine.phase == "move" and province in {left, right}
            current = province == engine.current.location
            fill = self.COLORS["red"] if current else self.COLORS["gold"] if available else self.COLORS["paper_dark"]
            text_color = self.COLORS["paper"] if current else self.COLORS["ink"]
            rect = (x - 48, y - 23, x + 48, y + 23)
            canvas.create_rectangle(rect, fill=fill, outline=self.COLORS["ink"], width=2)
            canvas.create_text(x, y - 4, text=province, font=self.font_body, fill=text_color)
            subtitle = province_map_subtitle(engine.current.rank, province)
            canvas.create_text(x, y + 13, text=subtitle, font=self.font_small, fill=text_color)
            self.board_nodes.append((province, rect))
        canvas.create_text(center_x, center_y - 22, text=f"{engine.current.rank.value}辖地", font=self.font_h2, fill=self.COLORS["ink"])
        canvas.create_text(center_x, center_y + 12, text="15 省同心环", font=self.font_body, fill=self.COLORS["red"])
        canvas.create_text(center_x, center_y + 42, text="每回合移去隔壁省，左右任选", font=self.font_small, fill=self.COLORS["ink"])

    def draw_capital_grid(self, canvas: tk.Canvas) -> None:
        engine = self.engine
        positions = {
            "吏部": (250, 125), "户部": (360, 125), "礼部": (470, 125),
            "兵部": (470, 235), "刑部": (470, 345), "工部": (360, 345),
            "都察院": (250, 345), "大理寺": (250, 235),
            CABINET: (360, 235),
        }
        ring = ["吏部", "户部", "礼部", "兵部", "刑部", "工部", "都察院", "大理寺"]
        for index, name in enumerate(ring):
            x1, y1 = positions[name]
            x2, y2 = positions[ring[(index + 1) % len(ring)]]
            canvas.create_line(x1, y1, x2, y2, fill=self.COLORS["line"], width=3)
        self.board_nodes = []
        neighbors = set(engine.neighbors) if engine.phase == "move" else set()
        for name, (x, y) in positions.items():
            if name == CABINET:
                fill = self.COLORS["red"]
                text_color = self.COLORS["paper"]
            elif name == engine.current.location:
                fill = self.COLORS["jade"]
                text_color = self.COLORS["paper"]
            elif name in neighbors:
                fill = self.COLORS["gold"]
                text_color = self.COLORS["ink"]
            else:
                fill = self.COLORS["paper_dark"]
                text_color = self.COLORS["ink"]
            rect = (x - 48, y - 28, x + 48, y + 28)
            canvas.create_rectangle(rect, fill=fill, outline=self.COLORS["ink"], width=2)
            canvas.create_text(x, y, text=name, font=self.font_body, fill=text_color)
            self.board_nodes.append((name, rect))
        canvas.create_text(360, 445, text="六部官在八署环上逐格换任", font=self.font_body, fill=self.COLORS["ink"])
        canvas.create_text(360, 475, text="内阁：政绩 150 并缴纳 400 两即刻获胜", font=self.font_small, fill=self.COLORS["red"])

    def board_click(self, event) -> None:
        if self.engine is None or self.engine.phase != "move" or self.engine.current.is_ai:
            return
        for name, (left, top, right, bottom) in self.board_nodes:
            if left <= event.x <= right and top <= event.y <= bottom:
                self.human_move(name)
                return

    def human_move(self, location: str) -> None:
        self.engine.move_to(location)
        self.refresh()

    def human_salary(self) -> None:
        self.engine.collect_salary()
        self.refresh()

    def human_draw(self) -> None:
        self.engine.draw_card()
        self.refresh()

    def human_decide(self, action: str) -> None:
        self.engine.decide(action)
        self.refresh()

    def human_supplement(self, pay: bool) -> None:
        self.engine.resolve_supplement(pay)
        self.refresh()

    def human_finish_result(self) -> None:
        self.engine.finish_result()
        self.refresh()

    def human_ministry(self, location: str) -> None:
        self.engine.choose_ministry(location)
        self.refresh()

    def human_end_turn(self) -> None:
        previous_human = not self.engine.current.is_ai
        self.engine.end_turn()
        if not self.engine.current.is_ai and previous_human and sum(not player.is_ai for player in self.engine.players) > 1:
            self.handoff = True
        self.refresh()

    def return_title(self) -> None:
        if messagebox.askyesno("返回标题", "当前进度已自动保存，是否返回标题？"):
            self.show_title()

    def show_victory(self) -> None:
        self.clear()
        assert self.engine is not None
        winner = self.engine.players[self.engine.winner]
        wrapper = self.panel(self.content)
        wrapper.pack(expand=True)
        self.label(wrapper, "入阁拜相", "title", fg=self.COLORS["gold"]).pack(pady=(24, 12))
        self.label(wrapper, f"{winner.name} 赢得本局！", "h2").pack(pady=8)
        if winner.is_ai:
            self.label(wrapper, f"电脑人设：{PERSONA_LABELS[winner.persona]}", fg=self.COLORS["gold"]).pack(pady=4)
        self.label(wrapper, f"共进行 {self.engine.turn_number} 回合，最终银两 {winner.money} 两。", fg=self.COLORS["muted"]).pack(pady=8)
        row = tk.Frame(wrapper, bg=self.COLORS["panel"])
        row.pack(pady=24)
        self.button(row, "再来一局", self.new_game, width=16, bg=self.COLORS["red"]).pack(side="left", padx=8)
        self.button(row, "返回标题", self.show_title, width=16).pack(side="left", padx=8)

    def show_rules(self) -> None:
        window = tk.Toplevel(self)
        window.title("规则说明")
        window.geometry("720x680")
        window.configure(bg=self.COLORS["panel"])
        frame = self.panel(window)
        frame.pack(fill="both", expand=True, padx=16, pady=16)
        self.label(frame, "《大明官场·升迁记》规则摘要", "h2").pack(anchor="w", pady=(0, 10))
        text = (
            "目标：2—4 人从七品知县竞速升迁，先入阁者获胜。无淘汰、无降职。\n\n"
            "回合：所有玩家各行动一次算一回合；每名玩家依次进行换任 → 领俸禄 → 抽卡 → 赴任 → 处理 → 升迁判定。\n\n"
            "处理顺序：抽出可处理的卡后先掷 D6 并展示点数，再选择实办、贪墨或摆烂。\n\n"
            "实办：使用已掷出的点数判定；达到难度即成功。不足时可一次补足差额，费用为本阶单价 × 差数。"
            "银两不足不能部分补点。成功增加卡面政绩与同额赏银；失败扣卡面难度等量政绩。\n\n"
            "贪墨：不使用骰点，政绩扣卡面难度，取得卡面油水。\n"
            "摆烂：缴纳当月俸禄，卡作废，不扣政绩。\n\n"
            "政绩最低为本阶下限；达到下一阶门槛后封顶，超额政绩作废但赏银照常。"
            "达到门槛且缴清贿赂自动升迁，政绩重置为新阶下限。\n\n"
            "官阶：知县 0—9；知府 10—29；布政使 30—69；六部官 70—149；入阁 150。\n"
            "贿赂：50 / 100 / 200 / 400 两，合计 750 两。\n\n"
            "采用竞赛定稿规则：属地不符时人随案走；升入六部时自选一署。\n\n"
            "电脑人设：清官偏实办，贪官偏贪墨，庸官偏摆烂；只改变选择概率。"
            "所有电脑使用相同骰子与规则，目标都是入阁。"
        )
        self.label(frame, text, wraplength=660, justify="left").pack(anchor="w", fill="both", expand=True)
        self.button(frame, "关闭", window.destroy, width=12).pack(anchor="e", pady=(10, 0))
