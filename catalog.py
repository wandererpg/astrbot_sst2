"""Read-only lookup for the bundled Slay the Spire 2 gameplay snapshot."""

import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path


CATEGORIES = {
    "cards": ("卡牌", "卡", "牌", "card"),
    "relics": ("遗物", "relic"),
    "potions": ("药水", "药剂", "potion"),
    "characters": ("角色", "人物", "character"),
    "monsters": ("怪物", "敌人", "首领", "精英", "boss", "monster"),
    "powers": ("能力状态", "状态", "能力", "增益", "减益", "power"),
    "events": ("事件", "event"),
    "encounters": ("遭遇", "战斗", "encounter"),
    "enchantments": ("附魔", "enchantment"),
    "keywords": ("关键词", "关键字", "keyword"),
    "intents": ("意图", "intent"),
    "orbs": ("充能球", "球", "orb"),
    "afflictions": ("灾厄", "蚀刻", "affliction"),
    "modifiers": ("修饰符", "规则", "modifier"),
    "achievements": ("成就", "achievement"),
    "epochs": ("纪元", "时间线", "epoch"),
}
ROLES = {
    "ironclad": ("铁甲战士", "铁甲", "战士", "红战", "红战士", "小红"),
    "silent": ("静默猎手", "静默", "猎手", "猎人", "绿贼", "绿皮", "贼"),
    "defect": ("故障机器人", "故障", "机器人", "鸡煲", "机煲", "机宝"),
    "necrobinder": ("亡灵契约师", "亡灵", "契约师", "死灵", "死灵法师", "死灵契约师", "巫妖"),
    "regent": ("储君", "王子", "摄政王", "摄政者"),
    "fool": ("愚者", "The Fool", "小丑"),
    "colorless": ("无色", "无色牌"),
    "curse": ("诅咒", "诅咒牌"),
    "status": ("状态牌",),
}
TYPES = {
    "攻击": ("attack", "攻击牌"),
    "技能": ("skill", "技能牌"),
    "能力": ("power", "能力牌"),
    "状态": ("status", "状态牌"),
    "诅咒": ("curse", "诅咒牌"),
    "任务": ("quest", "任务牌"),
}
RARITIES = {
    "基础": ("basic", "起始牌", "初始", "初始遗物"),
    "普通": ("common", "白卡", "普通遗物"),
    "罕见": ("uncommon", "蓝卡", "罕见遗物"),
    "稀有": ("rare", "金卡", "稀有遗物"),
    "先古": ("ancient", "先古遗物"),
    "商店": ("shop", "商店遗物"),
    "事件": ("event", "事件遗物"),
    "衍生": ("token",),
    "任务": ("quest",),
}
PREFIX = re.compile(r"^(?:杀戮尖塔\s*[2二]|尖塔\s*[2二]|塔\s*[2二]|爬塔\s*[2二]|slay the spire\s*2|sts\s*2)\s*[:：-]?\s*", re.I)

# Common everyday Chinese phrases that also happen to be STS2 card/entity names;
# excluded from passive auto-detection so daily chat does not trigger game lookups.
COMMON_EVERYDAY_NAMES = frozenset({
    "睡眠不佳", "预借时间", "早有准备", "子弹时间", "本能反应", "宇宙冷漠",
    "孤注一掷", "心神不宁", "闪亮登场", "内存清理", "计划妥当", "你好世界",
    "深度拉伸", "相信着你", "活跃气氛", "疯狂进食", "精神过载", "重振精神",
    "耸肩无视", "潦草急就", "应急按钮", "逃脱计划", "高速脱离", "启动流程",
    "热修复", "机器学习", "我的小钱钱", "华丽收场", "声东击西", "万事无忧",
    "不喜欢你", "与我一战", "深谋远虑", "势不可当", "坚定不移", "所向无敌",
    "无处可逃", "无惧疼痛", "时候未到", "末日降临", "花样百出", "触不可及",
    "跃跃欲试", "连根拔起", "群情激愤", "群起攻之", "好勇斗狠", "如此甚好",
    "既定事项", "欣喜若狂", "大树将倾", "大爆炸", "大合唱", "协同配合",
    "独门技术", "战利品", "战略大师", "战术大师", "秘密武器", "得力助手",
    "白噪声", "自动化", "生产制造", "模仿学习", "碎片整理", "疯狂科学",
    "倒数计时", "双倍能量", "吸引仇恨", "信号增强", "人工合成", "冷静头脑",
    "准备时间", "必备工具", "全息影像", "战斗专注", "计算下注", "抢占先机",
    "拖延", "债务", "霉运", "贪婪", "悔恨", "羞耻", "笨拙", "执迷", "凡庸",
    "懒惰", "失忆", "晕眩", "倦怠", "超频", "充电", "重启", "强撑", "背刺",
    "肾上腺素", "黑洞", "放松", "力量", "愤怒", "悲伤", "喜悦", "防御", "打击",
    "友谊", "乐观", "受伤", "嫉妒", "恐惧", "忧郁", "怀旧", "急躁", "怨恨",
    "愧疚", "苦恼", "苦闷", "苦难", "疑虑", "休息", "睡眠", "发现", "同步",
    "循环", "爆发", "突破", "精准", "纠缠", "缓冲", "腐败", "节制", "预判",
    "预言", "领会", "领域", "骚动", "重构", "迭代", "许愿", "说笑", "筹划",
    "指导", "挑衅", "招架", "拦截", "抱团", "压制", "压缩", "净化", "冲刺",
    "切割", "切断", "刺杀", "剥夺", "劫掠", "劫难", "刮削", "击倒", "击掌",
    "出击", "分离", "共鸣", "休眠", "倾泻", "偏折", "傻瓜", "刻薄", "主宰",
    "中和", "不死", "下砸", "交锋", "亮剑", "世界", "太阳", "月亮", "星星",
    "愚者", "皇帝", "女皇", "恋人", "恶魔", "死神", "正义", "隐者", "战车",
    "教皇", "高塔", "魔术师", "倒吊人", "命运之轮",
})
ENTITY_CATEGORIES = ("cards", "relics", "monsters", "potions", "events", "encounters", "characters")


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKC", str(value)).casefold() if c.isalnum())


def normalize_rarity(value):
    key = normalized(value)
    mapped = RARITY_BY_NAME.get(key, key)
    return normalized(mapped).removesuffix("遗物")


def alias_lookup(groups):
    return {
        normalized(alias): canonical
        for canonical, variants in groups.items()
        for alias in (canonical, *variants)
    }


CATEGORY_BY_NAME = alias_lookup(CATEGORIES)
ROLE_BY_NAME = alias_lookup(ROLES)
TYPE_BY_NAME = alias_lookup(TYPES)
RARITY_BY_NAME = alias_lookup(RARITIES)
ROLE_LABEL = {key: names[0] for key, names in ROLES.items()}


class Catalog:
    def __init__(self, snapshot_path=None):
        path = snapshot_path or Path(__file__).with_name("data") / "snapshot.json"
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        self.version = snapshot["version"]
        self.channel = snapshot["channel"]
        self.channel_label = "测试版" if self.channel == "beta" else "正式分支"
        self.captured_at = snapshot["captured_at"]
        self.source = snapshot["source"]
        self.counts = {key: len(rows) for key, rows in snapshot["catalog"].items()}
        self.rows = []
        self._entity_index = []  # (raw_name, category, row) sorted longest-first
        self._distinctive_names = []  # 3+ char non-everyday CJK entity names

        seen_entity_keys = set()
        seen_distinctive = set()
        for category, rows in snapshot["catalog"].items():
            for row in rows:
                aliases = ROLES.get(row["id"].casefold(), ()) if category == "characters" else ()
                variants = row.get("name_variants") or ()
                if isinstance(variants, dict):
                    variants = variants.values()
                elif isinstance(variants, str):
                    variants = (variants,)
                names = tuple(
                    dict.fromkeys(normalized(x) for x in (row["name"], row["name_en"], row["id"], *aliases, *variants))
                )
                details = normalized(" ".join(str(row.get(key, "")) for key in (
                    "effect", "upgrade_description", "keywords", "tags", "moves", "options", "unlock_info"
                )))
                self.rows.append((category, row, names, details))

                if category in ENTITY_CATEGORIES:
                    raw = str(row.get("name", "")).strip()
                    norm_raw = normalized(raw)
                    if len(norm_raw) >= 2 and not raw.isascii() and (norm_raw, category, row["id"]) not in seen_entity_keys:
                        seen_entity_keys.add((norm_raw, category, row["id"]))
                        self._entity_index.append((raw, norm_raw, category, row))
                    if (
                        len(norm_raw) >= 3
                        and not raw.isascii()
                        and raw not in COMMON_EVERYDAY_NAMES
                        and norm_raw not in COMMON_EVERYDAY_NAMES
                        and norm_raw not in seen_distinctive
                    ):
                        seen_distinctive.add(norm_raw)
                        self._distinctive_names.append(norm_raw)

        self._entity_index.sort(key=lambda item: len(item[1]), reverse=True)
        self._distinctive_names.sort(key=len, reverse=True)

    def summary(self):
        return {
            "game": "杀戮尖塔 2", "version": self.version, "channel": self.channel,
            "captured_at": self.captured_at, "source": self.source,
        }

    def has_distinctive_entity(self, text):
        target = normalized(text)
        if len(target) < 3:
            return False
        return any(name in target for name in self._distinctive_names)

    def has_catalog_entity(self, text):
        target = normalized(text)
        if len(target) < 2:
            return False
        return any(
            norm_raw in target and raw not in COMMON_EVERYDAY_NAMES
            for raw, norm_raw, _, _ in self._entity_index
        )

    def extract_matches(self, text, *, limit=6):
        """Extract exact catalog entities mentioned inside a longer natural-language query."""
        target = normalized(text)
        if not target:
            return []
        found = []
        seen_ids = set()
        for raw, norm_raw, cat, row in self._entity_index:
            if norm_raw in target and (cat, row["id"]) not in seen_ids:
                seen_ids.add((cat, row["id"]))
                entry = {"category": CATEGORIES[cat][0], "match": "句中实体匹配", **row}
                if row.get("color") in ROLE_LABEL:
                    entry["character"] = ROLE_LABEL[row["color"]]
                found.append(entry)
                if len(found) >= limit:
                    break
        return found

    def find(self, query="", category="", character="", rarity="", card_type="", cost=-1, limit=6):
        query = PREFIX.sub("", str(query).strip())[:120]
        cat_arg = normalized(category)
        kind = CATEGORY_BY_NAME.get(cat_arg)
        role_arg = normalized(character)
        role = ROLE_BY_NAME.get(role_arg)
        result = {**self.summary(), "query": query}
        if cat_arg and cat_arg not in {"全部", "不限", "auto", "all"} and not kind:
            return {**result, "error": "未知类别", "categories": [x[0] for x in CATEGORIES.values()]}
        if role_arg and not role:
            return {**result, "error": "未知角色", "characters": list(ROLE_LABEL.values())}
        if not kind and (cost >= 0 or card_type):
            kind = "cards"
        target = normalized(query)
        if not (kind or role or target or rarity):
            return {**result, "counts": self.counts, "matches": []}
        rarity_key = normalize_rarity(rarity) if rarity else ""
        type_key = normalized(TYPE_BY_NAME.get(normalized(card_type), card_type))
        hits = []
        for cat, row, names, details in self.rows:
            if kind and kind != cat:
                continue
            if role and role not in {row.get("color"), row.get("pool"), row["id"].casefold() if cat == "characters" else None}:
                continue
            if rarity_key:
                row_rarity = normalize_rarity(row.get("rarity", ""))
                if rarity_key != row_rarity:
                    continue
            if type_key and type_key != normalized(row.get("type", "")):
                continue
            if cost >= 0 and (row.get("is_x_cost") or row.get("cost") != cost):
                continue
            rank = self.rank(target, names, details)
            if rank is not None:
                hits.append((*rank, cat, row))

        hits.sort(key=lambda item: (-item[0], item[2], item[3]["id"]))
        if target and hits and hits[0][0] == 100:
            hits = [item for item in hits if item[0] == 100]
        limit = min(12, max(1, limit))
        matches = []
        for _, match, cat, row in hits[:limit]:
            entry = {"category": CATEGORIES[cat][0], "match": match, **row}
            if row.get("color") in ROLE_LABEL:
                entry["character"] = ROLE_LABEL[row["color"]]
            matches.append(entry)
        return {**result, "total": len(hits), "matches": matches}

    @staticmethod
    def rank(query, names, details):
        if not query:
            return 0, "筛选"
        if query in names:
            return 100, "名称或 ID 精确匹配"
        if len(query) >= 2 and any(query in name for name in names):
            return 80, "名称包含关键词"
        if len(query) >= 2 and query in details:
            return 65, "机制或效果包含关键词"
        if len(query) >= 3:
            score = max(SequenceMatcher(None, query, name).ratio() for name in names)
            if score >= 0.76:
                return 50 * score, "可能匹配，需核对名称"
        return None
