import json
import random
import re
import unicodedata
from pathlib import Path


VERSION = "v0.114.0 测试版"
ENTRIES = json.loads((Path(__file__).parent / "data" / "lexicon.json").read_text(encoding="utf-8"))
BY_TERM = {entry["term"]: entry for entry in ENTRIES}
DISTINCTIVE_TERMS = frozenset(entry["term"] for entry in ENTRIES if entry.get("distinctive"))

PREFIX = re.compile(r"^\s*/?尖塔梗(?:\s|$)")
GAME = re.compile(
    r"杀戮尖塔|尖塔|塔二|塔2|爬塔|\bsts2?\b|安东尼|东尼|封神|抓牌|删牌|烧牌|敲牌|抓位|"
    r"卡组|构筑|进阶|遗物|药水|发牌员|诅咒牌|能力牌|充能球|灾厄|君王之剑|鸡煲|"
    r"故障机器人|铁甲战士|静默猎手|亡灵契约师|储君|愚者|观者|奥斯提|涅奥|大鲸鱼|爽种|"
    r"xggg|破碎的星光|晓夫九|夫哥|白汐|白夕|豹豹|辉辉|辉哥|菜农|农神|青木|病姐|同族小队|蛇花小姐",
    re.I,
)
ASK = re.compile(
    r"黑话|梗是什么|什么意思|啥意思|啥梗|什么梗|是个梗|啥含义|怎么接|怎么用|解释|"
    r"出处|来源|哪来的|最早|搜[一搜下索]|查[一查下找]|联网|上网搜|\bonline\b",
    re.I,
)
SEARCH = re.compile(r"出处|来源|哪来的|最早|搜[一搜下索]|查[一查下找]|联网|上网|(?:^|\s)搜(?:\s|$)")
SERIOUS = re.compile(
    r"癌症|急诊|医院|就医|病情|手术|重病|抑郁|自杀|轻生|车祸|事故|(?<!光速)(?<!当场)去世|丧事|葬礼|"
    r"猝死|发烧|高烧|抢救|创伤|被骗|诈骗|报警|求救|破产|裁员|分手|失恋|"
    r"别(?:玩梗|开玩笑)|正经点|认真点"
)
SAFE_TERM = re.compile(r"[\u3400-\u9fffA-Za-z0-9！!，,]{1,30}(?: [\u3400-\u9fffA-Za-z0-9！!，,]{1,20}){0,2}")

CATEGORY_MAP = {
    "公式": {"公式句", "社区梗", "社区用语"},
    "社区": {"公式句", "社区梗", "社区用语"},
    "梗": {"公式句", "社区梗", "社区用语"},
    "主播": {"主播梗"},
    "主播梗": {"主播梗"},
    "口癖": {"主播梗"},
    "黑话": {"游戏黑话", "玩家评价"},
    "术语": {"游戏黑话", "玩家评价"},
    "牌名": {"牌名接梗"},
    "卡牌": {"牌名接梗"},
}


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", str(text or "")).strip().split())


def contains(text, term):
    term = normalize(term).casefold()
    if not term:
        return False
    if not term.isascii():
        return term in text.casefold()
    return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text, re.I) is not None


def visible_entry(entry, *, casual=False):
    if casual:
        result = {
            "term": entry["term"],
            "kind": entry["kind"],
            "meaning": entry["meaning"],
            "examples": entry.get("examples", [])[:2],
        }
        if entry.get("vibe"):
            result["vibe"] = entry["vibe"]
        if entry.get("card_type"):
            result["card_type"] = entry["card_type"]
        return result
    result = dict(entry)
    result.pop("distinctive", None)
    if "card_id" in result:
        result["card_version"] = VERSION
    return result


def find_entries(text, *, exact=False):
    text = normalize(text)
    if not text:
        return []
    if exact:
        return [visible_entry(entry) for entry in ENTRIES if any(
            text.casefold() == term.casefold() for term in (entry["term"], *entry.get("aliases", []))
        )]
    hits = [visible_entry(entry) for entry in ENTRIES if any(
        contains(text, term) for term in (entry["term"], *entry.get("aliases", []))
    )]
    hits.sort(key=lambda item: len(item["term"]), reverse=True)
    return hits


def grouped_terms():
    return {
        "公式句与社区梗": [e["term"] for e in ENTRIES if e["kind"] in {"公式句", "社区梗", "社区用语"}],
        "主播梗与口癖": [e["term"] for e in ENTRIES if e["kind"] == "主播梗"],
        "游戏黑话与评价": [e["term"] for e in ENTRIES if e["kind"] in {"游戏黑话", "玩家评价"}],
        "牌名接梗": [e["term"] for e in ENTRIES if e["kind"] == "牌名接梗"],
    }


def entries_by_category(name):
    kinds = CATEGORY_MAP.get(normalize(name))
    if not kinds:
        return []
    return [visible_entry(e) for e in ENTRIES if e["kind"] in kinds]


def random_entry():
    return visible_entry(random.choice(ENTRIES))


# Each rule tuple maps an entry term to groups of regex patterns that must all match
# within the recent chat window (with at least one pattern matching the current message).
RULES = (
    # ---- 时间 / 睡眠 / 精力 ----
    ("预借时间", (
        (r"借|透支|挤出|牺牲|拿.{0,15}换|先用|先占|少睡", r"明天|以后|未来|周末|假期|休息|睡眠|补觉|睡觉", r"赶|写完|交|进度|干完|搞完|腾|补回来|再还"),
        (r"今[晚天]|现在|先", r"赶完|赶工|做完|搞完|交稿|交作业|熬夜|通宵", r"明天.{0,10}(?:补觉|少睡|晚点起|再补|再还)|以后.{0,8}再补"),
    )),
    ("睡眠不佳", (
        (r"熬夜|晚睡|通宵|刷到半夜|凌晨.{0,12}(?:睡|躺)|[一二两三四1-4]点.{0,2}(?:睡|躺)|点.{0,5}才(?:睡|躺)|半夜才(?:睡|躺)", r"早起|早八|上早课|(?:早上|明早).{0,10}(?:起|上班|上课)|[五六七567]点.{0,5}(?:起|上课|上班)|没睡够|困死"),
        (r"没睡够|只睡了?\s*(?:[一二两三四1234]|[一二两三四1234]个半)[个半\s]*(?:小时|钟头)|一晚上没睡好|失眠到天亮|通宵没睡",),
    )),
    ("超频", (
        (r"咖啡|美式|拿铁|红牛|功能饮料|浓茶", r"两杯|三杯|连喝|续命|狂肝|赶工|硬撑|提速|通宵|熬夜"),
    )),
    ("精神过载", (
        (r"同时|一边.{0,12}一边|三线|好几个|一堆事|堆成山|压过来", r"脑子要炸|烧干了|过载|顶不住|忙疯|转不过来|嗡嗡"),
    )),
    ("强撑", (
        (r"困得不行|眼皮打架|累得要死|累趴|快撑不住", r"硬扛|硬撑|咬牙|顶着|熬过去|撑完|干完"),
    )),
    ("充电", (
        (r"午觉|小睡|眯一会|歇一会|歇会儿|放空|补个觉|回回血", r"下午|晚上|一会儿|再干|再战|续命|回血|恢复精力"),
    )),
    ("重振精神", (
        (r"睡了一觉|吃顿好的|喝完咖啡|缓过来了|缓过劲", r"满血复活|状态回来了|又有劲|活过来了|接着干"),
    )),
    ("启动流程", (
        (r"早上|刚醒|刚到工位|开工前|起床后", r"发呆|缓半小时|喝口咖啡|整理桌面|还没开机|进不了状态"),
    )),
    ("太需要启动了", (
        (r"半小时|一上午|老半天|磨蹭|磨叽|热身", r"还没进入状态|还没动笔|还没开始|开机太慢|起不来|没启动"),
    )),
    ("深度拉伸", (
        (r"坐了一下午|久坐|坐僵了|腰酸背痛|脖子僵|老腰", r"伸懒腰|拉伸|站起来活动|扭扭腰|活动肩颈"),
    )),

    # ---- 拖延 / 赶工 / 效率 / 摸鱼 ----
    ("拖延", (
        (r"报告|作业|论文|截止|ddl|任务|计划|工单|该做|早就该|PPT", r"一拖再拖|拖了又拖|又往后拖|拖到|又没写|一直没写|还没动笔|一直没做|先不写了|一直没开始|明天再写"),
    )),
    ("潦草急就", (
        (r"ddl|截止|死线|还有.{0,6}(?:小时|分钟)|卡点|临时抱佛脚", r"糊完|赶出来|交差|交上去|随便写写|狂补|凑完"),
    )),
    ("子弹时间", (
        (r"[一二两三四五六七八九1-9](?:个)?分钟|几分钟|十分钟|一眨眼|一口气", r"三件事|好几件|全搞定|全做完|全干完|全部做完|全部搞定|全清完"),
    )),
    ("肾上腺素", (
        (r"ddl|截止前|突然|莫名其妙|临门一脚", r"打鸡血|文思泉涌|效率拉满|来劲了|突然清醒|狂飙"),
    )),
    ("凡庸", (
        (r"干完.{0,8}(?:两|三|2|3)件事|做完这些|忙完这几件", r"额度用完|彻底动不了|今天到此为止|不想再干|电量归零"),
    )),
    ("懒惰", (
        (r"瘫在|躺平|窝在床上|一动不想动|根本不想出门|省电模式", r"干活|出门|起床|动弹|摸鱼|周末|啥也不想干"),
    )),
    ("逃脱计划", (
        (r"饭局|开会|聚餐|应酬|加班|这班|破班", r"找借口溜|想溜|先撤|提桶跑路|提前跑|怎么溜|开溜"),
    )),
    ("高速脱离", (
        (r"到点|下班|下课|散会|结束", r"秒走|秒关|拎包就跑|一秒不多留|光速撤|冲出公司|准时跑路"),
    )),
    ("重启", (
        (r"越改越乱|彻底卡死|写崩了|脑子乱成一团|全乱了", r"睡一觉|全部重来|推倒重来|删掉重写|明天再看|重开"),
    )),
    ("热修复", (
        (r"线上|bug|报错|出岔子|崩了|翻车", r"打个补丁|临时修|先顶住|紧急修|热更|凑合能跑"),
    )),
    ("应急按钮", (
        (r"突发|差点炸了|千钧一发|救火|紧急情况", r"先糊过去|先顶过去|勉强稳住|后面再说|极限救场"),
    )),
    ("内存清理", (
        (r"考完试|走出考场|一到下班|交完项目|刚背完", r"全忘光|一键清空|彻底忘了|啥也不记得|脑子空了"),
    )),
    ("你好世界", (
        (r"新环境|第一行代码|跑通了|环境配好了|hello\s*world",),
        (r"睡到下午|睡到.{0,4}点才醒", r"刚醒|上线了|早安|大家好"),
    )),

    # ---- 准备 / 反应 / 选择 / 登场 ----
    ("早有准备", (
        (r"幸好|还好|多亏|果然用上了", r"备用|备份|提前带|提前下|提前存|提前备|事先带|多带了"),
    )),
    ("计划妥当", (
        (r"攻略|行程|时间表|方案|预案", r"安排得明明白白|备选都写好了|全规划好了|井井有条|滴水不漏"),
    )),
    ("本能反应", (
        (r"下意识|肌肉记忆|手比脑子快|没过脑子就",),
    )),
    ("抉择，抉择", (
        (r"选择困难|纠结半天|选哪个好|拿不定主意|纠结死", r"外卖|买哪个|选A还是选B|这两个|几个选项|下单|挑花眼"),
    )),
    ("孤注一掷", (
        (r"梭哈|赌一把大的|破釜沉舟|不留后手|押上全部|成败在此一举",),
    )),
    ("闪亮登场", (
        (r"卡点进场|掐着最后一秒|压轴出场|突然冒泡|终于现身",),
    )),
    ("护驾！！！", (
        (r"大蟑螂|大虫子|救命啊|谁来救救我|顶不住了快来人|摇人来帮",),
    )),

    # ---- 情绪 / 社死 / 倒霉 / 省钱 / 干饭 ----
    ("宇宙冷漠", (
        (r"内心毫无波澜|彻底看淡|懒得生气|无所谓了|随便吧毁灭吧|情绪归零|心如止水",),
    )),
    ("倦怠", (
        (r"班味太重|干啥都提不起劲|好累好麻|精神电量不足|持续摆烂|莫名疲惫|不想上班",),
    )),
    ("耸肩无视", (
        (r"爱咋咋地|懒得理|不内耗|随他去吧|直接翻篇|不管了随便",),
    )),
    ("心神不宁", (
        (r"等结果|等通知|等成绩|等offer|等回复", r"坐立不安|心里发慌|老刷手机|悬着心|睡不着"),
    )),
    ("羞耻", (
        (r"发错群|撤不回来|社死|脚趾抠地|找地缝钻|当众出糗|叫错名字",),
    )),
    ("笨拙", (
        (r"手滑|平地摔|碰翻了|打翻了|摔了手机|刚倒满就洒|犯蠢",),
    )),
    ("失忆", (
        (r"拿起手机忘了|解锁手机忘了|走进房间忘了|刚说完就忘|转头就忘|突然断片|到嘴边忘了",),
    )),
    ("晕眩", (
        (r"密密麻麻|看晕了|脑袋嗡嗡|刚睡醒懵|睡懵了|转不动了",),
    )),
    ("霉运", (
        (r"连着倒霉|诸事不顺|出门踩雷|抽卡全歪|保底全歪|喝凉水塞牙|倒霉透顶",),
    )),
    ("悔恨", (
        (r"买完就后悔|早知道就不|拍断大腿|肠子悔青|冲动消费|后悔死了",),
    )),
    ("贪婪", (
        (r"凑满减|贪便宜|贪小便宜|非要多买|顺手多买", r"多花|买多了|翻车|亏了|踩坑|用不上"),
    )),
    ("执迷", (
        (r"上头了|越刷越停不下来|越玩越上头|明知该睡|只玩最后一把|只看五分钟", r"结果刷到|半夜|天亮|还在玩|停不住|沉迷|停不下来"),
    )),
    ("债务", (
        (r"花呗|信用卡|账单|分期|还贷|吃土", r"工资|发薪|月底|见底|扣光|全还了|钱包空"),
    )),
    ("我的小钱钱", (
        (r"钱包大出血|存款缩水|花了一大笔|肉痛|心疼钱包|发奖金了|到账一笔",),
    )),
    ("背刺", (
        (r"刚买完就降价|刚签收就降价|打骨折|买贵了|被商家背刺|被队友背刺|突然改需求",),
    )),
    ("疯狂进食", (
        (r"饿疯了|饿坏了|半夜|宵夜|夜宵|自助餐|干饭", r"暴风吸入|狂吃|吃回本|炫了|两碗|三碗|大餐|烧烤|停不下来"),
        (r"暴风吸入|自助餐吃回本|炫大餐|半夜炫",),
    )),
    ("黑洞", (
        (r"短视频|刷手机|逛淘宝|手办|谷子|抽卡", r"一抬头两小时|时间没了|天黑了|钱包空了|无底洞|吞时间"),
    )),
    ("相信着你", (
        (r"明天面试|马上答辩|要上场了|待会儿考试|紧张死了|心里没底", r"加油|祝我好运|希望顺利|稳住|好紧张"),
    )),
    ("活跃气氛", (
        (r"冷场了|没人说话|讲个冷笑话|试图暖场|尴尬得要命",),
    )),

    # ---- 主播梗与口癖 ----
    ("石板焚烧同族小队", (
        (r"铁甲战士|战士|xggg|破碎的星光", r"石板|开局", r"焚烧|同族小队|愤怒|余烬"),
        (r"石板", r"焚烧", r"同族小队|愤怒|余烬"),
        (r"同族小队", r"焚烧|愤怒|余烬"),
        (r"开局.{0,12}(?:石板|变二|遗物|抓|选)", r"(?:再抓|再拿|接着抓|然后抓|顺手抓|打同族).{0,16}(?:焚烧|愤怒|余烬|腐化|树枝|无限)"),
    )),
    ("不要打扰夫哥工作", (
        (r"别打扰|不要打扰|先别吵|埋头干活|专心工作|认真工作|别烦我干活|我在忙", r"工作|干活|写代码|赶方案|打牌|爬塔|冲分"),
        (r"晓夫九|夫哥", r"工作|干活|忙|直播|攻略|打牌"),
    )),
    ("蛇花小姐", (
        (r"蛇花|蛇植物", r"二层|三连咬|萎靡|难打|折磨|咬人|白汐|白夕|豹豹|小姐"),
        (r"白汐|白夕|豹豹", r"蛇花|cos|萎靡"),
    )),
    ("会员卡", (
        (r"会员卡|办卡|充会员", r"打折|半价|商店|钱包空|越买越穷|花光|买上头|白汐|白夕|豹豹"),
    )),
    ("豹毙", (
        (r"前一秒还|刚才还稳|看着挺稳|差点就赢", r"转眼就寄|光速去世|直接暴毙|当场翻车|光速没了|豹毙"),
    )),
    ("慧眼", (
        (r"提前猜中|神预判|料事如神|果然被你说中|预言家|事后复盘|马后炮", r"准|预判|猜中|复盘|看穿|神了|厉害|头头是道"),
        (r"辉辉|辉哥", r"慧眼|辉眼|冻眼|复盘|看牌"),
    )),
    ("每日一爽", (
        (r"爽种|大数字|平推|终于顺了一把|痛快了一把", r"解压|爽局|每日一爽|辉哥|辉辉"),
    )),
    ("基米", (
        (r"明知不稳|明知有坑|牌序.{0,6}烂|风险拉满|非要硬", r"头铁|硬冲|硬抓|硬刚|偏要|赌到底|不回头"),
        (r"菜农|农神", r"基米|农盒|头铁|嘴硬|暴毙"),
    )),
    ("特别强", (
        (r"其实很好用|我说了.{0,8}强|真不弱|绝对比.{0,6}强", r"打脸|翻车|嘴硬|你能反驳|硬吹"),
    )),
    ("蓝色职业天下第一", (
        (r"又坑又爱|难用但真爱|边挨打边|鸡煲|故障机器人", r"真爱|天下第一|就是喜欢|嘴硬|绝不放弃"),
    )),
    ("优势在我", (
        (r"血皮|残血|快输了|大逆风|一团糟", r"问题不大|还能打|优势在我|能翻盘|稳得很"),
    )),
    ("从夯到拉", (
        (r"排个序|排座次|分个档|梯度榜|锐评一下", r"外卖|奶茶|角色|游戏|食堂|卡牌|主播|从高到低|排行"),
    )),
    ("说话！！！", (
        (r"刚才还吹|怎么不吱声|装死|沉默了|哑火了", r"吹牛|翻车|打脸|不回话|装傻|跑哪去了"),
    )),

    # ---- 社区公式句日常自然触发 ----
    ("不要玩辣个", (
        (r"无限循环|又回到原点|改回第一版|来回改|来回切|一直重复|死循环",),
    )),
    ("XXX给我藏好了", (
        (r"宝藏|小众|好用|强得|实在太强|真香|绝了|神仙小店|摸鱼妙招", r"别让|别传开|千万别火|低调点|偷偷用|保密|别被砍|别排队"),
    )),
    ("绝不认输", (
        (r"再来一把|不服再来|我不信邪|删了重来|读档重来|偏要打过|死磕到底",),
    )),
    ("战个未来", (
        (r"先吃点苦|眼前先忍|画大饼|赌以后|长远来看|先亏着", r"以后起飞|未来可期|后面翻盘|以后就好了|稳赚"),
    )),
    ("死于贪婪", (
        (r"本来能赢|稳赢的局|明明够了|差一点就过", r"非要多贪|贪了一刀|贪了一口|结果翻车|直接暴毙|反杀"),
    )),
    ("发牌员", (
        (r"抽不到|全沉底|手气差到离谱|运气针对我|连着非酋|鬼抽",),
    )),
    ("坐牢", (
        (r"又慢又折磨|开了一下午会|逃不掉的烂活|憋屈死了|蹲大牢|太折磨了",),
    )),
    ("这把稳了", (
        (r"开局天胡|稳赢了|这波绝对稳|不可能输|半场开香槟",),
    )),
    ("奥斯提", (
        (r"脏活累活全我干|一个人扛所有|全靠我一个人顶|最强打工人",),
    )),
)

COMPILED_RULES = tuple(
    (term, tuple(tuple(re.compile(part, re.I) for part in group) for group in groups))
    for term, groups in RULES
)


def suggest(text, recent="", *, exclude_terms=()):
    """Find the most fitting Spire card/meme cue for the current chat turn.

    The current message must supply at least one cue; serious contexts are skipped.
    More specific multi-part rules take priority, and recently used terms are deprioritized.
    """
    text = normalize(text)
    recent = normalize(recent)
    if not text or SERIOUS.search(text) or (recent and SERIOUS.search(recent)):
        return None

    combined = f"{recent}\n{text}" if recent else text
    excluded = set(exclude_terms)
    matches = []
    for idx, (term, groups) in enumerate(COMPILED_RULES):
        if term not in BY_TERM:
            continue
        best_score = None
        for group in groups:
            if all(part.search(combined) for part in group):
                current_hits = sum(1 for part in group if part.search(text))
                if current_hits > 0:
                    score = len(group) * 10 + current_hits * 3
                    if best_score is None or score > best_score:
                        best_score = score
        if best_score is not None:
            fresh_bonus = 0 if term in excluded else 100
            matches.append((fresh_bonus + best_score, -idx, term))

    if not matches:
        return None
    matches.sort(reverse=True)
    chosen_term = matches[0][2]
    return visible_entry(BY_TERM[chosen_term], casual=True)


def public_term(term):
    entry = find_entries(term, exact=True)
    if entry:
        term = entry[0]["term"].replace("XXX", "")
    term = normalize(term)
    return term if 1 <= len(term) <= 40 and SAFE_TERM.fullmatch(term) else None


def permitted_search(text, term):
    text = normalize(text)
    if PREFIX.match(text):
        input_term = re.sub(r"^(?:联网搜|搜索|搜)\s+", "", PREFIX.sub("", text), count=1)
        normalized = public_term(input_term)
        return normalized is not None and normalized.casefold() == term.casefold()
    if not ASK.search(text) and not SEARCH.search(text):
        return False
    matched = [public_term(entry["term"]) for entry in find_entries(text)]
    if any(value and value.casefold() == term.casefold() for value in matched):
        return True
    return bool(GAME.search(text) and contains(text, term))
