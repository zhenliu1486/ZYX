#!/usr/bin/env python3
"""route.py — zyx 语义路由打分器（第 1 层的"真路由"，route.sh 只做查表兜底）。

为什么有它：description 只承载约 8% 的路由信号（SkillRouter, 2026：隐藏正文后路由准确率
下降 31–44 个百分点），而人类手写的关键词查表无法覆盖新说法。本脚本对每个已安装技能的
name + description + SKILL.md 正文做 BM25 召回，再按最小集规则收敛，输出候选与置信度。

用法：
  route.py "帮我看下我最近五条作品，评论回一下"        # 人类可读
  route.py --json "..."                              # 给 agent 解析
  route.py --explain "..."                           # 附每个候选的命中词
  route.py --top 5 "..."                             # 看更多候选
  route.py --route douyin                            # 只把路由代号映射成技能路径（等价 route.sh）
  route.py --list                                    # 打印索引到的技能与路由归属

设计约束：
- 只用标准库；离线；单次查询 < 200ms（22 个技能规模）。
- 默认排除 zyx 自身：它的 description 含全部触发词，纳入索引会压过所有子技能。
- 只做"建议"，不执行、不改文件；判定仍由 SKILL.md 的 Step 1 与 routing-table 复核。

退出码：0 有候选；1 无候选（低于阈值）；2 参数/索引错误。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from collections import Counter

HUB_BOOST = 1.25  # 聚合层加权（R5 video-studio / R8 四维总控）

# 领域外闸门：这些请求明确不属于 ZYX 技能域（翻译/写代码/纯天气/订票/路线导航…）。
# 命中且没有领域内目的词时直接返回"无候选"，让人去追问或交给地图/搜索——比硬塞一个技能强。
OUT_OF_SCOPE = re.compile(
    r"(翻译|译成|英文邮件|写(个|段)?代码|python|sql|mysql|excel|表格公式|简历|"
    r"天气预报|下雨|气温|订机票|订酒店|外卖|快递|报销|"
    r"美食|好吃的|餐厅|饭馆|农家乐|"
    r"怎么走|自驾|高速|导航|路线|车程|几公里|多少公里|几个小时|地铁|公交|换乘|"
    r"文字识别|识别.{0,6}文字|ocr|提取文字)", re.I)
IN_SCOPE_HINT = re.compile(
    r"(分镜|镜头|剧本|短剧|漫剧|人物|角色|场景|打斗|运镜|机位|表情|"
    r"股票|仓位|涨停|板块|大盘|游资|K线|"
    r"抖音|作品|评论|粉丝|完播|"
    r"知识库|库里|笔记|"
    r"LUT|预设|直出|色调|"
    r"拍|拍照|摄影|出片|云海|日出|日落|晚霞|星空|银河|雾凇|"
    r"图片|视频|片子|素材|手机|文件|硬盘|字体|网站)", re.I)


def apply_aliases(query: str) -> tuple[str, list[str]]:
    """口语扩展：把"割肉/该先走"这类说法映射到技能里真实存在的标准词。

    只追加不替换——原始字面仍然是有效信号。词表外部可维护，改 aliases.json 不用改代码。
    """
    try:
        path = os.path.join(ZYX_DIR, "deps", "aliases.json")
        table = json.load(open(path, encoding="utf-8")).get("expand", {})
    except (OSError, ValueError):
        return query, []
    hits, extra = [], []
    for slang, canon in table.items():
        if slang and slang in query:
            hits.append(slang)
            extra.append(canon)
    return (query + " " + " ".join(extra)).strip() if extra else query, hits


def out_of_scope(query: str) -> bool:
    return bool(OUT_OF_SCOPE.search(query)) and not IN_SCOPE_HINT.search(query)


HERE = os.path.dirname(os.path.abspath(__file__))
ZYX_DIR = os.path.dirname(HERE)
VERSION = "1.19.0"
MANIFEST = os.path.join(ZYX_DIR, "deps", "manifest.json")

# ---- 分词：中文按字 bigram，英文按词 ----
CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
LAT_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_+#.\-]*")
FM_RE = re.compile(r"^---\n(.*?)\n---\n?", re.S)
FENCE_RE = re.compile(r"```.*?```", re.S)

# 高频虚词/口语填充词，做 bigram 前先剔除，避免"帮我""这个"这类词把分数拉平
ZH_STOP_CHARS = "的了是我你他她它们这那吗呢吧啊呀哦嗯么怎和与及就都也还很太要把被给对从到会能可想要说您"
ZH_STOP_BIGRAMS = {
    "帮我", "一下", "这个", "那个", "什么", "怎么", "可以", "我的", "你的", "现在",
    "然后", "还有", "就是", "不要", "需要", "一个", "我们", "你们", "他们", "这些",
    "直接", "已经", "接进", "目录", "文件", "东西", "时候", "之前", "之后", "这样",
    "那样", "如何", "是否", "真的", "其实", "需要", "给我", "告诉", "到底", "里已",
    # 功能词组合：不承载领域信息，但会在 matched 里凑数，让"命中两个词"的精度闸门失效
    "只有", "没有", "有没", "多少", "为什么", "为什么", "觉得", "知道", "应该",
    "还是", "但是", "因为", "所以", "如果", "明天", "今天", "上周", "本周", "时候",
    "一份", "一点", "有点", "比较", "非常", "特别", "或者", "而且", "不过",
    "还要", "都会", "我要", "你能", "不能", "是不", "不是", "有没有", "哪些",
    "都在", "在哪", "列个", "整理", "统计", "看看", "看下", "怎样", "怎么办",
    "为什", "么不", "为啥", "么样", "别人", "咋",
}
# 虚词/代词：bigram 里只要含一个就丢（"的目""里已""我的"这类组合没有区分度）
ZH_PARTICLES = set("的了着过是我你他她它们这那就都也还很太吧吗呢啊呀哦嗯")
# 单字动词/代词：只在"整段只有一个汉字"时丢弃（"用《书名》"里的"用"），不影响"使用/费用"
ZH_SINGLE_DROP = set("用看做写想让给帮请有在说个把被对从到和与及很太就更也还都")
EN_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "you",
    "your", "use", "using", "used", "when", "how", "what", "will", "can", "not", "but",
    "into", "out", "all", "any", "may", "should", "must", "they", "them", "its",
}


# 量词：查询里的"个镜""条视""部片"是跨词边界的碎片，不是词。
# 只在查询侧丢（文档侧保留），避免误伤"条件""组织"这类真正的词。
QUANTIFIERS = set("个条部张次场支只件批套组段份篇项")


def tokenize(text: str, query_side: bool = False) -> list[str]:
    text = text or ""
    toks: list[str] = []
    for m in CJK_RE.finditer(text):
        s = m.group()
        if len(s) == 1:
            if s not in ZH_STOP_CHARS and s not in ZH_SINGLE_DROP:
                toks.append(s)
            continue
        for i in range(len(s) - 1):
            bg = s[i:i + 2]
            if bg in ZH_STOP_BIGRAMS:
                continue
            # 两端都是虚词的 bigram 丢掉
            if bg[0] in ZH_STOP_CHARS and bg[1] in ZH_STOP_CHARS:
                continue
            if bg[0] in ZH_PARTICLES or bg[1] in ZH_PARTICLES:
                continue
            if query_side and bg[0] in QUANTIFIERS:
                continue
            toks.append(bg)
    for m in LAT_RE.finditer(text.lower()):
        w = m.group()
        if len(w) >= 2 and w not in EN_STOP:
            toks.append(w)
    return toks


def read_frontmatter(text: str) -> dict:
    m = FM_RE.match(text)
    if not m:
        return {}
    meta = {}
    for line in m.group(1).splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        k, v = line.split(":", 1)
        if line[:1] in (" ", "\t"):
            continue
        meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta


# ---- 索引 ----
def load_manifest() -> dict:
    try:
        with open(MANIFEST, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return {}


def candidate_roots(extra: list[str]) -> list[str]:
    """技能搜索根：zyx 的同级目录（仓库/安装态）→ manifest host_dirs → 显式追加。"""
    roots = [os.path.dirname(ZYX_DIR)]
    data = load_manifest()
    for d in data.get("host_dirs", []):
        roots.append(d.replace("$HOME", os.path.expanduser("~")))
    for d in extra:
        roots.append(d)
    seen, out = set(), []
    for r in roots:
        rp = os.path.realpath(r)
        if rp in seen or not os.path.isdir(rp):
            continue
        seen.add(rp)
        out.append(rp)
    return out


def build_index(roots: list[str], include_self: bool = False,
                include_missing: bool = False) -> list[dict]:
    docs, seen = [], set()
    for root in roots:
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for name in names:
            path = os.path.join(root, name)
            skill_md = os.path.join(path, "SKILL.md")
            if not os.path.isfile(skill_md):
                continue
            if name == "zyx" and not include_self:
                continue
            # 按目录名去重：同一个技能可能同时存在于仓库与多个宿主目录（路径不同、内容相同），
            # 只保留先命中的那一份，否则同一技能会占满候选并让置信度恒为低分。
            if name in seen:
                continue
            seen.add(name)
            try:
                text = open(skill_md, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            meta = read_frontmatter(text)
            body = FM_RE.sub("", text, count=1)
            body = FENCE_RE.sub(" ", body)
            body = re.sub(r"\s+", " ", body)[:3500]
            desc = meta.get("description", "")
            docs.append({
                "name": meta.get("name") or name,
                "dir": name,
                "path": os.path.realpath(path),
                "description": desc,
                "body": body,
                "text": " ".join([desc, body]),
                "_self_text": " ".join([desc, body]),
                "missing": False,
                "hub": False,
            })

    mf = load_manifest().get("dependencies", [])
    hubs = {dep.get("dir") for dep in mf if dep.get("hub")}
    # 聚合层要把子技能的路由面并进来，否则"买哪只几点买"只会命中某个子维而看不到总控
    children: dict[str, list[str]] = {}
    for dep in mf:
        if dep.get("parent"):
            children.setdefault(dep["parent"], []).append(dep.get("dir", ""))
    by_dir = {d["dir"]: d for d in docs}
    for dirname, kids in children.items():
        hub_doc = by_dir.get(dirname)
        if not hub_doc:
            continue
        # 只并入子技能的 description，不并入正文：并入正文会让聚合层对每个子技能的
        # 细节词都拿满分（A06 "反派设定" 曾被 video-studio 以 12.7 分抢走）。
        extra = [by_dir[k]["description"][:300] for k in kids if k in by_dir]
        if extra:
            hub_doc["text"] = hub_doc["text"] + " " + " ".join(extra)
    # 清单里的 keywords 是路由词表覆盖：不改上游 SKILL.md，也能补口语说法
    for dep in mf:
        d = by_dir.get(dep.get("dir") or "")
        if d and dep.get("keywords"):
            d["text"] = d["text"] + " " + dep["keywords"] * 2
    parent_of = {dep.get("dir"): dep.get("parent") for dep in mf}
    cards = {dep.get("dir"): dep.get("card") for dep in mf if dep.get("card")}
    for d in docs:
        d["hub"] = d["dir"] in hubs
        d["parent"] = parent_of.get(d["dir"])
        d["card"] = cards.get(d["dir"])
        if d["card"]:
            # 技能卡加权两次：卡是"路由专用摘要"，比正文更少噪声
            d["text"] = (d["card"] + " ") * 2 + d["text"]
            if d["hub"]:
                # 聚合层只用卡片做索引面：既含子能力概览，又不搬子技能的细节词，
                # 这样"这场戏机位怎么摆"不会被 hub 以 24 分抢走。
                # 用「自己的原始正文」而不是已被子技能 description 扩张过的 text
                d["text"] = (d["card"] + " ") * 3 + d.get("_self_text", d["description"])

    # R10 library 不是独立技能目录（只有 README + catalog.json），单独建伪文档，
    # 否则"我的网站库/把这几个站收进库"会被别的技能抢走。
    if "library" not in seen and os.path.isdir(os.path.join(ZYX_DIR, "library")):
        chunks = []
        for fn in ("README.md", "catalog.json"):
            p = os.path.join(ZYX_DIR, "library", fn)
            if os.path.isfile(p):
                try:
                    chunks.append(open(p, encoding="utf-8", errors="replace").read()[:2500])
                except OSError:
                    pass
        if chunks:
            seen.add("library")
            body = re.sub(r"\s+", " ", " ".join(chunks))
            desc = "本机网站收藏库：我的网站库、摄影网站库、把这几个站收进库、收藏的网站、书签库"
            docs.append({"name": "library", "dir": "library",
                         "path": os.path.join(ZYX_DIR, "library"),
                         "description": desc, "body": body,
                         "text": desc + " " + body, "missing": False, "hub": False,
                         "parent": None})
        lib_kw = next((dep.get("keywords") for dep in mf if dep.get("dir") == "library"), "")
        if lib_kw:
            docs[-1]["text"] += " " + lib_kw * 2
        lib_card = next((dep.get("card") for dep in mf if dep.get("dir") == "library"), "")
        if lib_card:
            docs[-1]["card"] = lib_card
            docs[-1]["text"] = (lib_card + " ") * 2 + docs[-1]["text"]

    # local/：用户自己的私有技能，默认进索引（不需要额外 --skills-dir）
    local_root = os.path.join(ZYX_DIR, "local")
    if os.path.isdir(local_root):
        for entry in sorted(os.listdir(local_root)):
            sp = os.path.join(local_root, entry, "SKILL.md")
            if entry in seen or not os.path.isfile(sp):
                continue
            try:
                raw = open(sp, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            meta = read_frontmatter(raw)
            fm = FM_RE.match(raw)
            body = raw[fm.end():] if fm else raw
            desc = meta.get("description", "")
            seen.add(entry)
            docs.append({"name": meta.get("name") or entry, "dir": entry, "path": os.path.realpath(sp),
                         "description": desc, "body": body[:2000],
                         "text": " ".join([desc, body[:2000]]), "_self_text": " ".join([desc, body[:2000]]),
                         "missing": False, "hub": False, "parent": None, "local": True})

    # 清单里声明但本机没装的外部蒸馏器：默认不进索引（不该路由到不存在的技能）。
    # --include-missing 时用清单的 route/notes 建占位文档，供评测与"该装哪个"的规划使用。
    if include_missing:
        for dep in load_manifest().get("dependencies", []):
            d = dep.get("dir")
            if not d or d in seen or dep.get("source") == "bundled":
                continue
            desc = " ".join(x for x in (dep.get("route"), dep.get("keywords"),
                                        dep.get("notes")) if x)
            seen.add(d)
            docs.append({"name": d, "dir": d, "path": "", "description": desc,
                         "body": desc, "text": desc, "missing": True, "hub": d in hubs,
                         "parent": dep.get("parent")})
    return docs


INDEX_CACHE_VERSION = 1  # 索引结构/构建逻辑变化时手动 +1


def _index_fingerprint(roots: list[str], include_self: bool, include_missing: bool) -> str:
    """只 stat 实际会被 build_index 读取的文件（不读内容）。
    刻意不纳入 state/route-log：每次路由都写日志，纳入会让缓存永远失效。"""
    import hashlib

    files: list[tuple] = []

    def add(path: str) -> None:
        try:
            st = os.stat(path)
            files.append((path, st.st_mtime_ns, st.st_size))
        except OSError:
            pass

    for root in roots:
        try:
            names = os.listdir(root)
        except OSError:
            continue
        for name in names:
            skill_md = os.path.join(root, name, "SKILL.md")
            if os.path.isfile(skill_md):
                add(skill_md)

    local_root = os.path.join(ZYX_DIR, "local")
    if os.path.isdir(local_root):
        try:
            entries = os.listdir(local_root)
        except OSError:
            entries = []
        for entry in entries:
            skill_md = os.path.join(local_root, entry, "SKILL.md")
            if os.path.isfile(skill_md):
                add(skill_md)

    for fn in ("README.md", "catalog.json"):
        add(os.path.join(ZYX_DIR, "library", fn))
    add(MANIFEST)
    files.sort()

    payload = json.dumps({
        "v": INDEX_CACHE_VERSION,
        "roots": roots,
        "self": include_self,
        "missing": include_missing,
        "files": files,
    }, ensure_ascii=False, sort_keys=True)
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


def build_index_cached(roots: list[str], include_self: bool = False,
                       include_missing: bool = False) -> list[dict]:
    """build_index 的磁盘缓存。命中跳过全量读文件与正则解析；任何异常都回退全量构建。"""
    cache_path = os.path.join(ZYX_DIR, "state", "index-cache.json")
    fp = _index_fingerprint(roots, include_self, include_missing)
    try:
        with open(cache_path, encoding="utf-8") as f:
            cached = json.load(f)
        if cached.get("fp") == fp and isinstance(cached.get("docs"), list) and cached["docs"]:
            return cached["docs"]
    except (OSError, ValueError):
        pass

    docs = build_index(roots, include_self=include_self, include_missing=include_missing)

    try:
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        tmp = cache_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"fp": fp, "docs": docs}, f, ensure_ascii=False)
        os.replace(tmp, cache_path)
    except OSError:
        pass
    return docs


def fit(docs: list[dict]) -> dict:
    """建 BM25 统计量。name 权重 ×3（名称比正文更能定位技能本身）。"""
    postings: list[Counter] = []
    lengths: list[int] = []
    df: Counter = Counter()
    for d in docs:
        toks = tokenize(d["text"])
        toks += tokenize(d["name"]) * 3
        tf = Counter(toks)
        postings.append(tf)
        lengths.append(max(1, len(toks)))
        for t in tf:
            df[t] += 1
    n = len(docs)
    avgdl = sum(lengths) / n if n else 1.0
    idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
    max_idf = max(idf.values()) if idf else 1.0
    # 专精度：技能自身词表的平均 idf（越"专"越优先，避免通用技能抢专业问题）
    spec = []
    for tf in postings:
        vals = [idf[t] for t in tf if t in idf]
        spec.append(sum(vals) / len(vals) / max_idf if vals else 0.0)
    return {"postings": postings, "lengths": lengths, "df": df, "idf": idf,
            "avgdl": avgdl, "spec": spec, "n": n}


# 规则先验：BM25 只看词，抓不到"书名号=书""某人的视角=人物"这类结构信号。
# 只做小幅乘性加权（1.2–1.6），并如实写进输出，便于复核与推翻。
PRIORS = [
    ("书名号", r"《[^》]{1,40}》", {"zhenliu": 1.90, "cangjie-skill": 1.25}),
    ("人名+视角", r"[\u4e00-\u9fff]{2,5}的(视角|看法|思路)", {"zhenliu": 1.55, "nuwa-skill": 1.40}),  # 先查库：库里有人物包就不重造
    ("人物视角", r"(视角|会怎么看|怎么想|思维方式)", {"zhenliu": 1.50, "nuwa-skill": 1.45}),
    ("扮演模仿", r"(扮演|模仿|像.{0,8}那样(说|写|想)|口吻|会怎么说)", {"nuwa-skill": 1.60}),
    ("抖音平台", r"(抖音|作品|评论|粉丝|播放量|完播|选题|账号)", {"douyin-ops": 1.55}),
    # A 股：大类词只给总控层小幅加成；具体维度各自有专属信号，否则总控层会把子维度全吃掉
    ("A股交易", r"(股票|个股|仓位|打板|超短|波段|大盘|买哪只|几点买)", {"ashare-four-dim-decision": 1.20}),
    ("情绪温度", r"(涨停家数|几家涨停|赚钱效应|亏钱效应|情绪(分|温度|周期)?|能不能接|还能接|接力意愿)",
     {"ashare-sentiment-cycle": 1.45}),
    ("交易决策", r"(\d+\s*(块|万|千)|本金|滚到|复利|几成仓|仓位|该不该|能不能买|四维|闸门|低吸|打板|明天有没有)",
     {"ashare-four-dim-decision": 1.50}),
    ("题材风口", r"(退潮|主线|题材|风口|扩散|龙头是谁|还能不能涨)", {"ashare-theme-wind": 1.40}),
    ("资源文件", r"(硬盘|本地文件|字体|素材库|资源库|文件都(在|放)哪|列个索引|整理成一份清单)",
     {"library": 1.55}),
    ("二次迭代", r"(已经生成|生成了|重做一版|再改一版|改一版|不满意|节奏太(慢|快)|二次迭代)",
     {"f2r-feedback-iteration": 1.55}),
    ("影视制作", r"(分镜|镜头|机位|运镜|短剧|剧本|场景|打斗|转场)", {"video-studio": 1.20}),
    ("景别语言", r"(特写|过肩|近景|中景|全景|景别)", {"ai-camera-shots": 1.45}),
    ("剧本创作", r"(写.{0,8}剧本|故事大纲|人物弧光|三幕|节拍表)", {"screenplay-development": 1.40}),
    ("流程SOP", r"(全流程|六步|SOP|从剧本到成片|排期)", {"manju-production-pipeline": 1.35}),
    ("影像色彩", r"(LUT|cube|预设|直出|色温|色调|胶片感|数码感)", {"look-preset-lab": 1.40}),
    ("知识库", r"(知识库|库里的|建个.{0,6}库|能问|归档|摄入|存进.{0,8}库|都存)", {"wiki-vault": 1.55}),
    ("网站收藏", r"(网站库|收藏夹|书签|网站清单|收进库|网址库)", {"library": 1.40}),
    ("蒸馏成技能", r"(蒸馏|做成.{0,6}skill|造个.{0,6}skill|可复用)", {"nuwa-skill": 1.20, "cangjie-skill": 1.15, "master-skill": 1.15}),
    ("拆书", r"(拆书|拆成.{0,6}技能|技能包|提炼成方法)", {"cangjie-skill": 1.50}),
    ("行业打法", r"(行业|这行|产业链|打法|竞品格局)", {"master-skill": 1.25}),
]


def apply_priors(query: str, results: list[dict]) -> list[str]:
    fired = []
    for name, pattern, factors in PRIORS:
        if not re.search(pattern, query, re.I):
            continue
        fired.append(name)
        for r in results:
            f = factors.get(r["doc"]["dir"])
            if f:
                r["score"] *= f
                r.setdefault("priors", []).append(name)
    results.sort(key=lambda r: r["score"], reverse=True)
    return fired


def score_query(query: str, docs: list[dict], idx: dict) -> list[dict]:
    q_tokens = tokenize(query, query_side=True)
    if not q_tokens:
        return []
    qtf = Counter(q_tokens)
    k1, b = 1.4, 0.72
    results = []
    for i, d in enumerate(docs):
        tf, dl = idx["postings"][i], idx["lengths"][i]
        s, matched = 0.0, []
        for term, qn in qtf.items():
            f = tf.get(term)
            if not f:
                continue
            idf = idx["idf"].get(term, 0.0)
            s += min(qn, 2) * idf * (f * (k1 + 1)) / (f + k1 * (1 - b + b * dl / idx["avgdl"]))
            matched.append(term)
        if s <= 0:
            continue
        s *= 1 + 0.25 * idx["spec"][i]
        if d.get("hub"):  # 聚合/总控层：负责编排，命中子技能时应同时进入候选
            s *= HUB_BOOST
        results.append({"doc": d, "score": s, "matched": matched})
    results.sort(key=lambda r: r["score"], reverse=True)
    return results


HUB_YIELD = 0.60          # 子技能达到 hub 分数的 60% 即让位
HUB_STAY = re.compile(r"(整体|统筹|总控|把控|整部|怎么安排|怎么规划|仓位|空仓|轻仓|半仓|加仓|减仓)")


def load_config() -> dict:
    """路由调参集中在一个文件里，避免散落在常量中难以对照实测。"""
    path = os.path.join(ZYX_DIR, "deps", "router-config.json")
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def hub_yield(results: list[dict], query: str = "", threshold: float = HUB_YIELD) -> str | None:
    """聚合层让位：问题已经明确落在某个环节时，别让总控层占着第一位。

    hub 的分里既有 HUB_BOOST，又把全部子技能正文并进了自己的索引面，天然压过子技能。
    但"整体怎么统筹"和"这场戏机位怎么摆"是两个问题：后者应交给子技能。
    返回被让位的 hub 目录名（便于写进解释），没发生让位返回 None。
    """
    if not results or not results[0]["doc"].get("hub"):
        return None
    if query and HUB_STAY.search(query):
        return None
    head = results[0]
    hub_dir = head["doc"]["dir"]
    for r in results[1:]:
        # 问的是"整体怎么统筹"时不让位：那正是聚合层该答的
        if r["doc"].get("parent") == hub_dir \
                and len(set(r["matched"])) >= 2 \
                and r["score"] >= head["score"] * threshold:
            results.remove(r)
            results.insert(0, r)
            r["yielded_from"] = hub_dir
            return hub_dir
    return None


def cosine(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / math.sqrt(len(a) * len(b))


def select_minimal(results: list[dict], max_skills: int = 3,
                   min_score: float = 0.8, dropoff: float = 0.35,
                   overlap: float = 0.60) -> list[dict]:
    """最小集：一条专业选手优于多个泛化选手（skillfish-router 的同一取舍）。"""
    if not results:
        return []
    top = results[0]["score"]
    floor = max(min_score, top * dropoff)
    picked, picked_terms = [], []
    for r in results:
        if r["score"] < floor:
            break
        if len(picked) >= max_skills:
            break
        # 精度闸门：只命中一个词、且分数不高时多半是词表巧合（"今天天气怎么样"里的"天气"
        # 命中场景库），宁可不出候选，让上游追问，也不要硬塞一个分类。
        if len(set(r["matched"])) < 2 and r["score"] < 8.0:
            r["weak"] = True
            continue
        terms = set(tokenize(r["doc"]["text"])) | set(tokenize(r["doc"]["name"]))
        if any(cosine(terms, pt) > overlap for pt in picked_terms):
            r["redundant_with"] = picked[-1]["doc"]["dir"] if picked else ""
            continue
        picked.append(r)
        picked_terms.append(terms)
    return picked


def confidence(results: list[dict]) -> int:
    """0–100。绝对强度（饱和）+ 与第二名的差距，各占 0.6/0.4。

    分档沿用 main-router 的经验阈值：≥80 直接走，60–79 告知后走，<60 先追问。
    """
    if not results:
        return 0
    ordered = sorted(results, key=lambda r: r["score"], reverse=True)
    top = ordered[0]["score"]
    sat = top / (top + 0.5) if top > 0 else 0.0
    sep = 0.0
    if len(ordered) >= 2 and top > 0:
        sep = max(0.0, 1 - ordered[1]["score"] / top)
    return int(round(100 * (0.6 * sat + 0.4 * sep)))


def band(conf: int, high: int = 80, low: int = 60) -> str:
    if conf >= high:
        return "自动执行"
    if conf >= low:
        return "告知后执行"
    return "先追问"


def route_map() -> dict:
    """dir → (路由代号, 路由说明)。子技能归属其 parent 的路由代号。"""
    data = load_manifest()
    deps = data.get("dependencies", [])
    by_dir = {d.get("dir"): d for d in deps if d.get("dir")}
    out = {}
    for dep in deps:
        d = dep.get("dir")
        if not d:
            continue
        rid = dep.get("id", "")
        if dep.get("parent") and dep.get("parent") in by_dir:
            rid = by_dir[dep["parent"]].get("id", rid)
        out[d] = (rid, dep.get("route", ""))
    out["library"] = ("R10", "本机资源库")
    return out


LOG_MAX_BYTES = 5 * 1024 * 1024   # 超过就轮转，别让一个文件无限长
LOG_MAX_QUERY = 240              # 单条 query 截断，防止有人粘贴长文把日志撑爆


def log_enabled(args) -> bool:
    """日志默认开：不主动开就永远没有真实数据，路由只能在自己的评测集上自转。

    关掉的办法（按优先级）：--no-log > ZYX_ROUTE_LOG=0/1 > 默认开。
    """
    if getattr(args, "no_log", False):
        return False
    env = (os.environ.get("ZYX_ROUTE_LOG") or "").strip().lower()
    if env in ("0", "false", "no", "off"):
        return False
    if env in ("1", "true", "yes", "on"):
        return True
    return True


def write_log(query, conf, picked, results, top_routes, semantic_top, elapsed_ms, args) -> None:
    """只记路由决策本身：query、候选、置信度、去向。不记上下文、文件、身份。"""
    state = os.path.join(ZYX_DIR, "state")
    path = os.path.join(state, "route-log.jsonl")
    try:
        os.makedirs(state, exist_ok=True)
        if os.path.exists(path) and os.path.getsize(path) > LOG_MAX_BYTES:
            os.replace(path, path + ".1")
        row = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "src": (args.src or os.environ.get("ZYX_ROUTE_SRC") or "cli")[:12],
            "query": (query or "")[:LOG_MAX_QUERY],
            "confidence": conf,
            "picked": [r["doc"]["dir"] for r in picked],
            "top1": results[0]["doc"]["dir"] if results else None,
            "candidates": [r["doc"]["dir"] for r in results[:3]],
            "routes": top_routes,
            "semantic_top": semantic_top or [],
            "ms": elapsed_ms,
            "v": VERSION,
        }
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def main() -> int:
    ap = argparse.ArgumentParser(add_help=True, description="zyx 语义路由打分器")
    ap.add_argument("query", nargs="?", default="", help="用户原话")
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    ap.add_argument("--explain", action="store_true", help="显示每个候选的命中词")
    ap.add_argument("--top", type=int, default=5, help="展示候选数（默认 5）")
    ap.add_argument("--max", type=int, default=3, help="最小集上限（默认 3）")
    ap.add_argument("--min-score", type=float, default=0.8)
    ap.add_argument("--skills-dir", action="append", default=[], help="追加技能根目录")
    ap.add_argument("--include-self", action="store_true", help="把 zyx 自身纳入候选")
    ap.add_argument("--include-missing", action="store_true",
                    help="把清单里声明但本机未安装的外部蒸馏器也纳入候选（评测/规划用）")
    ap.add_argument("--list", action="store_true", help="列出索引到的技能")
    ap.add_argument("--route", metavar="CODE", help="路由代号 → 技能路径（小写，如 douyin）")
    ap.add_argument("--show-config", action="store_true", help="打印当前路由配置")
    ap.add_argument("--semantic", action="store_true",
                    help="低置信时用第二层语义重排复核（实验性，需 ~/.zyx-models 或退回概念层）")
    ap.add_argument("--log", action="store_true",
                    help="写入 state/route-log.jsonl（默认就写；此参数保留兼容）")
    ap.add_argument("--no-log", action="store_true", help="本次不写日志（评测、批量脚本用）")
    ap.add_argument("--src", default="", help="日志来源标记：cli / skill / eval（默认取 ZYX_ROUTE_SRC 或 cli）")
    args = ap.parse_args()

    if args.show_config:
        print(json.dumps(load_config(), ensure_ascii=False, indent=2))
        return 0

    docs = build_index_cached(candidate_roots(args.skills_dir), include_self=args.include_self,
                              include_missing=args.include_missing)
    if not docs:
        print("未索引到任何技能（检查 host_dirs 或 --skills-dir）", file=sys.stderr)
        return 2
    idx = fit(docs)
    rmap = route_map()

    if args.list:
        print(f"索引技能 {len(docs)} 个（zyx 自身{'含' if args.include_self else '不含'}）：")
        for d in sorted(docs, key=lambda x: x["dir"]):
            rid, route = rmap.get(d["dir"], ("-", ""))
            print(f"  {rid:5s} {d['dir']:34s} {route}")
        return 0

    if args.route:
        target = args.route.strip().lower()
        alias = {
            "book": "zhenliu", "persona": "zhenliu", "person": "nuwa-skill",
            "industry": "master-skill", "content": "cangjie-skill", "problem": "dbs",
            "production": "video-studio", "iterate": "f2r-feedback-iteration",
            "wiki": "wiki-vault", "invest": "ashare-four-dim-decision",
            "look": "look-preset-lab", "phone": "pinky", "douyin": "douyin-ops",
        }
        dirname = alias.get(target, target)
        for d in docs:
            if d["dir"] == dirname:
                print(d["path"])
                return 0
        print(f"未找到技能目录: {dirname}", file=sys.stderr)
        return 1

    query = args.query.strip()
    if not query:
        ap.print_help()
        return 2

    t0 = time.time()
    semantic_hint, semantic_top = "", []
    aug, slang = apply_aliases(query)
    if out_of_scope(aug):
        results, fired = [], ["领域外"]
    else:
        results = score_query(aug, docs, idx)
        fired = apply_priors(aug, results)
    cfg = load_config()
    yielded = hub_yield(results, query, float(cfg.get("hub_yield", HUB_YIELD)))
    picked = select_minimal(results, max_skills=args.max,
                            min_score=args.min_score or float(cfg.get("min_score", 0.8)),
                            dropoff=float(cfg.get("dropoff", 0.35)),
                            overlap=float(cfg.get("overlap", 0.60)))
    conf = confidence(results)
    if not picked:
        conf = min(conf, 40)  # 没有可用候选时，不允许给出"可执行"的置信度

    # 第二层：只在"自己没把握"时付这个代价，别让每次请求都多花 1 秒
    if args.semantic and conf < 70:
        try:
            import subprocess as _sp
            p2 = _sp.run([sys.executable, os.path.join(HERE, "route-rerank.py"), "--json",
                          "--force", "--top", "3", query], capture_output=True, text=True, timeout=30)
            reranked = json.loads(p2.stdout) if p2.stdout.strip() else []
            if reranked:
                semantic_top = [x["dir"] for x in reranked[:3]]
                semantic_hint = semantic_top[0]
                if picked and reranked[0]["hybrid"] >= 0.30 \
                        and reranked[0]["dir"] != picked[0]["doc"]["dir"]:
                    conf = max(conf, 65)  # 只是提示换路，不替人做决定
        except Exception:
            semantic_hint, semantic_top = "", []
    elapsed_ms = int((time.time() - t0) * 1000)

    top_routes = []
    for r in results:
        rid, route = rmap.get(r["doc"]["dir"], ("-", ""))
        r["route_id"], r["route"] = rid, route
    for r in picked:
        if r["route_id"] not in top_routes:
            top_routes.append(r["route_id"])

    if log_enabled(args):
        write_log(query, conf, picked, results, top_routes, semantic_top, elapsed_ms, args)

    if args.json:
        print(json.dumps({
            "query": query,
            "confidence": conf,
            "band": band(conf),
            "routes": top_routes,
            "semantic_top": semantic_top,
            "elapsed_ms": elapsed_ms,
            "candidates": [{
                "dir": r["doc"]["dir"],
                "name": r["doc"]["name"],
                "path": r["doc"]["path"],
                "route_id": r["route_id"],
                "route": r["route"],
                "score": round(r["score"], 3),
                "picked": r in picked,
                "matched": r["matched"][:12] if args.explain else None,
            } for r in results[: max(args.top, 1)]],
        }, ensure_ascii=False, indent=2))
        return 0 if picked else 1

    if not results:
        print(f"未命中任何技能（query={query!r}）；按 Step 1 直接问清诉求，不要硬塞分类。")
        return 1

    print(f"查询：{query}")
    if semantic_top:
        print(f"语义层候选：{' > '.join(semantic_top)}（前三条里挑，不自动改判）")
    primary = top_routes[0] if top_routes else "无"
    alt = f"（备选：{'/'.join(top_routes[1:])}）" if len(top_routes) > 1 else ""
    print(f"置信度：{conf}（{band(conf)}）   路由：{primary}{alt}   {elapsed_ms}ms")
    if not picked:
        print("（无候选超过阈值，建议先追问或直接作答，不要强行分流）")
    print()
    for i, r in enumerate(results[: args.top], 1):
        mark = "●" if r in picked else ("○" if r.get("redundant_with") else " ")
        rid, route = rmap.get(r["doc"]["dir"], ("-", ""))
        line = f" {mark} {i}. {r['score']:6.2f}  {rid:5s} {r['doc']['dir']:34s} {route}"
        print(line)
        if args.explain:
            print(f"        命中：{' '.join(r['matched'][:12])}")
    if conf < 60:
        print("\n置信度偏低：先问一句确认属于哪类，不要猜着分流。")
    return 0 if picked else 1


if __name__ == "__main__":
    sys.exit(main())