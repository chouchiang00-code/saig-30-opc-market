"""Market facts, Chinese price parsing and scoped answers. No network or database I/O."""
from __future__ import annotations
import re
from decimal import Decimal
import unicodedata
from photos import photo_id

UNITS = "张枚份只个件条袋包盒套款壶根本支束杯瓶串斤块对双盘碗卷幅片朵罐盆托颗套颗种把"
DIGITS = "零一二三四五六七八九"
NUM = r"(?:\d+(?:\.\d{1,2})?|[零〇一二两三四五六七八九十百千]+(?:点[零一二三四五六七八九]{1,2})?)"
N = r"(?:[0-9]+|[零〇一二两三四五六七八九十百千]+)"
PRICE = re.compile(rf"(?<![\d.])(?P<val>{NUM})\s*(?:元|块钱?|圆|RMB)|[¥￥]\s*(?P<yen>{NUM})", re.I)
QTY = re.compile(rf"({N}|单|每)\s*([{UNITS}])")
SPLIT = r"[,，。!！?？;；、\n]+|(?<!\d)\.(?!\d)"
STORE_RX = r"(?:我的?|咱们|这家|我们家)?(?:的)?(?:小?摊位|店铺|小?摊(?:儿|子)?|店名|摊名|品牌|小?店|名字)?(?:名?叫做?|取名(?:为)?|名为|叫作|名是|开了(?:一家|家|个)?|开(?:一家|个))|(?:店名|摊名|店铺名|摊位名|品牌名?|店铺|摊位|小店|我是)(?:是|为|[:：])"
SELL = r"(?:主打|主卖|主推|售卖|主营|出售|经营|贩卖|在卖|卖(?:的是|的|些)?|有售|提供|做(?:的是)?|商品(?:是|有|[:：])|产品(?:是|有|[:：]))"
SAFETY = re.compile(r"(?:全网|全国|世界|全球|本市|行业|史上|市集|武汉)?(?:最(?:好|佳|高|顶|棒|便宜|低|强|火|优惠|受欢迎|优[惠质]?|热销|美|划算)|第[一1]|顶级|极品|绝对|首选|独家|唯一|全市领先|百分百|包治|治疗|治愈|根治|疗效|药效|养生功效|防癌|抗癌|减肥|抗衰|零风险|稳赚|保证收益|包赚|销量之冠|爆款|100\s*%|国家级|获奖|冠军|权威认证|认证第一|全网爆卖|假一赔十)", re.I)
PRIVATE = re.compile(r"(?:证件|身份证|手机号|微信号|联系电话|收款码|银行卡|(?:1[3-9]\d{9})|(?:\d{15,}[Xx]?)|[\w.-]+@[\w.-]+\.\w+|https?://|sk-[\w.-]{10,}|bearer\s+|[<>{}])", re.I)
MISLEAD = re.compile(r"免邮|包邮|限时|打折|买一送|满减|[零一二三四五六七八九0-9]+折|赠送|买赠|秒杀|立减|折扣")
THEMES = ("paper", "knot", "leaf", "clay", "tote", "bakery", "tea", "gift")
ART = [
    ("paper","画|明信片|贺卡|小卡|海报|卡片|照片|贴纸|纸艺|手帐"),
    ("knot","编|挂件|绳|串珠|手链|耳环|饰品|项链"),
    ("leaf","拓印|花|植物|书签|树叶|绿植|盆栽"),
    ("clay","陶|杯垫|瓷|茶具|碟|餐具"),
    ("tote","袋|包包|钱包|布艺|收纳"),
    ("bakery","面包|可颂|糖|糕|饼|曲奇|麻薯|点心|吐司"),
    ("tea","咖啡|茶|水|汁|乳|酸奶|饮|汽"),
]
PICKUP = re.compile(r"自取|自提|到摊取|到店取|取货|取件|提货|来取|配送|送货|闪送|邮寄|寄出|快递|同城送|外送|外卖|送达|面交|运费|寄送|邮费|邮递|到付|发货|取餐|送到|包邮|不寄|现场取|现场拿|外地寄")
TIME = re.compile(r"(?:\d{1,2}\s*[:：]\s*\d\d|[0-9零一二三四五六七八九十]+[点时]|(?:早上|早|晚|下午|上午|中午|晚上)\d|营业时间|开放时间|开摊|闭摊|出摊时间|全天营业|每[天日]营业|周[一二三四五六日天末]营业)")
PLACE = re.compile(r"(?:地点|位置|地址|摊位号|摊号|摆摊点)(?:是|在|为|[:：])?|^(?:位于|就在|位子在|我们在|我在|摊位在|店在|在)|[A-Za-z]\s*[-]?\d{1,4}\s*(?:号|摊)?|(?:路口|东门|西门|南门|北门|广场|号摊|摊位旁|市集入口|摊点|街口|[0-9]+号)")
TRIM = " \t，,。.!！:：;；、‘’“”\"'《》【】「」『』~～"


class Invalid(ValueError):
    pass


def norm(s):
    return unicodedata.normalize("NFKC", s).strip()


def clean(s):
    return re.sub(r"\s+", " ", s).strip(TRIM)


def number(s):
    if s in ("单", "每"):
        return 1
    if s.isdigit():
        return int(s)
    if "." in s:
        return Decimal(s)
    s = s.replace("两", "二").replace("〇", "零")
    if "点" in s:
        a, b = s.split("点", 1)
        return Decimal(str(number(a)) + "." + "".join(str(DIGITS.index(i)) for i in b))
    out = acc = 0
    for c in s:
        if c in DIGITS:
            acc = acc * 10 + DIGITS.index(c)
        else:
            out += (acc or 1) * {"十":10, "百":100, "千":1000}[c]
            acc = 0
    return out + acc


def cash(v):
    return format(Decimal(str(v)).quantize(Decimal("0.01")), "f").rstrip("0").rstrip(".") or "0"


def art(name):
    return next((kind for kind, words in ART if re.search(words, name)), "gift")


def unit_for(name):
    for u, pattern in [("张","卡|画|纸|明信片"),("枚","书签|印章|徽章|胸针"),("杯","茶|饮|水|果汁|咖啡"),("只","杯|碗|盏|碟"),("条","绳|链|围巾"),("束","花束"),("本","手帐|本子"),("袋","饼干|曲奇"),("个","包|挂件|袋")]:
        if re.search(pattern, name):
            return u
    return "件"


def blank(name=""):
    return {"name":name, "unit":unit_for(name), "price":"", "stock":"", "bundles":[]}


def reduce_product(text):
    s = clean(text)
    s = re.sub(r"^(?:另外|另有|还有|也有|和|与|及|以及|还有卖|主打的是|主打|主卖|主要|也卖|还卖|卖|有|的|我们|我|自制的)+", "", s)
    s = re.sub(r"(?:单价为?|售价为?|价格为?|卖价|定价为?|每|一个|一份|一套|一盒|只要|原价|标价|是|卖|的|售价|共计|合计|只售|每[一1]|计|要|仅需|需要|售|仅|共|合|为|买|付|起|[ ¥:：=/])+$", "", s)
    return clean(s)


def parse(text):
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 750:
        raise Invalid("请写下店名、商品和取货方式，最多 750 字。")
    text = norm(text)
    if PRIVATE.search(text):
        raise Invalid("请先移除个人联系方式、证件、链接或特殊标记，只保留虚构摊位资料。")
    if SAFETY.search(text):
        raise Invalid("请移除极限用语、功效或获奖宣传，只写可核实的商品信息。")
    text = re.sub(r"(?<=\D)\s*[.]\s*(?=\D|$)", "。", text)
    chunks = [clean(i) for i in re.split(SPLIT, text) if clean(i)]
    products = []
    store, pick, times, loc = "", [], [], []
    warnings = []
    current = None

    def add(name):
        nonlocal current
        name = reduce_product(name)
        if not name or len(name)>32 or re.search(r"(?:元|起售|价格|套餐|组合|优惠|打包|合计|两件|任意|买|以上|件套|一起|满|^\d+$)",name):
            return
        current = next((p for p in products if p["name"] == name), None)
        if not current and len(name)>=2:
            options = [p for p in products if p["name"].endswith(name)]
            if len(options)==1 and not options[0]["price"]:
                current = options[0]
            elif len(options)>1:
                warnings.append("简称“"+name+"”可能对应多件商品，请核对归属")
                current = None
                return
        if not current:
            current = blank(name)
            products.append(current)

    for idx, original in enumerate(chunks):
        part = original
        head = re.search(STORE_RX, part)
        seller = re.search(SELL, part)
        if not store and head and (not seller or head.start() < seller.start()):
            tail = part[head.end():]
            pieces = re.split(SELL,tail,maxsplit=1)
            name = re.split(r"(?:位于|每[天日周]|在.{1,10}(?:摆摊|出摊))",pieces[0],maxsplit=1)[0]
            store = clean(re.sub(r"^(?:是|一家|为|做|个|叫|小店叫|摊主)\s*", "", name))
            part = pieces[1] if len(pieces)>1 else pieces[0][len(name):]
            if not part:
                continue
        elif seller and not PICKUP.search(part) and not TIME.search(part):
            before = clean(part[:seller.start()])
            if idx == 0 and before and not store and not re.match(r"^(?:我|我们|现在|今天|正在)?在",before) and before not in ("我","我们","我家","我们家","这儿","主要","我主要","专门","主要在","我在","这里","本店","今天","摊位","我想"):
                store = clean(re.sub(r"(?:主要|只|在|这里|专门|主|家)$", "", before))
            part = clean(part[seller.end():])
        elif idx == 0 and not any(r.search(part) for r in (PRICE,TIME,PICKUP,PLACE)):
            pieces = re.split(r"[｜|:：\s]+",part,maxsplit=1)
            if len(chunks)>1:
                store = clean(re.sub(r"^(?:我是|这里是|欢迎来到|我是摊主|我开的|本店是|这是|店名|摊名|我开了一家|我有一家|小店叫)", "", pieces[0]))
                part = pieces[1] if len(pieces)>1 else ""
        if not part:
            continue
        stock = re.search(rf"(?:库存(?:还?有|剩余|剩|为|[:：])?|还剩|仅剩|剩余|现有|备货)\s*({N})\s*([{UNITS}]?)", part)
        if stock:
            before_stock = clean(part[:stock.start()])
            if before_stock and not PRICE.search(before_stock) and not TIME.search(before_stock) and before_stock not in ("今天","目前","今日"):
                add(before_stock)
            if current is not None:
                current["stock"] = str(number(stock[1]))
            else:
                warnings.append("请核对库存对应哪件商品")
            part = before_stock if PRICE.search(before_stock) else clean(part[stock.end():])
        # Split a leading product/price from attached business details.
        position = min([m.start() for m in (PICKUP.search(part),TIME.search(part),PLACE.search(part)) if m] or [len(part)])
        business = part
        pm = PRICE.search(part)
        if pm and position > pm.start() and position < len(part):
            business = part[pm.end():]
        elif pm and position == len(part):
            business = ""
        if business and (PICKUP.search(business) or TIME.search(business) or PLACE.search(business)):
            b = clean(business)
            tm = TIME.search(b)
            pk = PICKUP.search(b)
            place = PLACE.search(b)
            if tm:
                t = re.sub(r"^(?:营业时间|时间|营业|出摊时间|开店时间)(?:为|是|[:：])?", "", b)
                t = re.split(r"(?:在|位于|地址|地点|只接受|仅支持|仅限|只限|限|可(?=自取|自提)|支持|仅(?=自取|自提)|(?=现场自取|现场自提|现场取货|自取|自提))", t, maxsplit=1)[0]
                t = clean(re.sub(r"(?:营业|摆摊|开摊|出摊|开门|取货)$", "", t))
                if t and TIME.search(t):
                    times.append(t)
                elif not pk:
                    times.append(clean(b))
            if place:
                l = clean(re.sub(r"^(?:摊位号|摊号|地点|摊位地址|摆摊点|位置|地址|我的摊位|摊位|我们|我)?(?:位于|就在|在|是|为|[:：])?", "", b))
                if tm and b.rfind("在")>0:
                    l = b.rsplit("在",1)[1]
                l = re.sub(r"^(?:只|仅|限|仅限)(?:能|可|支持|允许|接受)?(?:在|到)", "",l)
                l = clean(re.split(r"(?:只接受|只限|仅限|限|仅支持|仅|支持|可(?=自提|自取)|现场自取|现场自提|到店自取|自取|自提|取货|出摊|摆摊|营业|每[周天日]|周[一二三四五六日末天]|[0-9]{1,2}:)",l,maxsplit=1)[0])
                if l and not TIME.search(l) and not PRICE.search(l):
                    loc.append(l)
            if pk:
                content = b
                if tm and times and times[-1] in content:
                    content = clean(content.replace(times[-1],"",1))
                if place and loc and loc[-1] in content and loc[-1] != content:
                    content = clean(re.sub(r"^((?:只|仅|限|仅限)(?:能|可|支持|允许|接受)?)?(?:在|到)?"+re.escape(loc[-1]), lambda m:{"只":"只接受","仅":"仅限"}.get(m[1],m[1] or ""), content))
                content = clean(re.sub(r"^(?:取货方式|交付方式|提货方式|领取方式)(?:是|为|[:：])?", "", content))
                if content:
                    pick.append(content)
            if business == part:
                continue
            part = clean(part[:-len(business)])
        if not part:
            continue
        matches = list(PRICE.finditer(part))
        if not matches:
            if MISLEAD.search(part) or re.search("(?:(?:售|卖)完|未定|待定|库存|限量|欢迎|感谢|仅售|不详|没有|未知|暂无|不提供|手作自制|颜色|价格|不明)",part):
                warnings.append("有一处描述未作为商品导入，请核对")
                continue
            if not current or seller or (not current["price"] and not TIME.search(part)):
                for name in re.split(r"和|与|以及|[+/]",part):
                    add(name)
            else:
                warnings.append("有一处描述未自动识别，可在卡片中补充")
            continue
        end = 0
        for i, match in enumerate(matches):
            first = clean(part[end:match.start()])
            after = part[match.end():]
            raw = match["val"] or match["yen"]
            price = cash(number(raw))
            pairs = list(QTY.finditer(first))
            suffix = re.match(rf"\s*(?:[/／]|每)?\s*(?:一|1)?([{UNITS}])(?![元块])", after)
            amount, unit = 1, ""
            if pairs:
                amount = number(pairs[-1][1])
                unit = pairs[-1][2]
                first = clean(first[:pairs[-1].start()] + first[pairs[-1].end():])
            elif suffix:
                unit = suffix[1]
            elif first in ("单价","单","每","一个","每份"):
                first = ""
            first = reduce_product(first)
            if first in ("单","单价","价格","每","一个","一","零售","每个","单件","一共","合计","售价","套餐","组合","每份","定价","价格是","共","合","约","现","是"):
                first = ""
            if first and (not current or first != current["name"]) and not re.search(r"多买|任选|一起|打包|特价|买|搭配|优惠|套装|组合|套餐|总价|拼单|每|仅需", first):
                if not any(p["name"]==first for p in products) and first in ("大","小","中") and current:
                    warnings.append("请核对各规格对应的价格")
                add(first)
            if not current and any("可能对应" in w for w in warnings):
                continue
            if not current:
                current = blank()
                products.append(current)
            if unit:
                current["unit"] = unit
            if amount > 1:
                current["bundles"].append({"count":amount, "price":price})
            elif not current["price"]:
                current["price"] = price
            elif current["price"] != price:
                warnings.append("同一商品出现多个单价，请保留准确价格")
            end = match.end() + (suffix.end() if suffix and not pairs else 0)
    if not products:
        products = [blank()]
    shop = {"name":store, "products":products[:12], "pickup":"，".join(dict.fromkeys(pick)), "hours":"，".join(dict.fromkeys(times)), "location":"，".join(dict.fromkeys(loc)), "theme":art(products[0]["name"])}
    if len(products)>12:
        warnings.append("最多展示 12 件商品，请核对遗漏项")
    return shop, list(dict.fromkeys(warnings))


def check_text(value, title, width, required=False):
    if not isinstance(value,str) or len(value)>width:
        raise Invalid(f"{title}最多 {width} 字。")
    value = norm(value)
    if required and not value:
        raise Invalid(f"请填写{title}。")
    if SAFETY.search(value) or PRIVATE.search(value) or re.search(r"[\x00-\x1f\ud800-\udfff]", value):
        raise Invalid(f"{title}含极限词、隐私或不适合展示的内容，请删改。")
    return value


def price(value):
    text = str(value).strip()
    if not re.fullmatch(r"(?:0|[1-9]\d{0,5})(?:\.\d{1,2})?", text) or Decimal(text)<=0:
        raise Invalid("金额应为大于 0 的数字，最多六位整数、两位小数。")
    return cash(text)


def validate(shop, *, uploads=None):
    if not isinstance(shop,dict):
        raise Invalid("请先生成店铺预览。")
    def field(k, title, size, required=False):
        return check_text(shop.get(k,""),title,size,required)
    name = field("name","店名",36,True)
    rows = shop.get("products")
    if not isinstance(rows,list) or not 1<=len(rows)<=12:
        raise Invalid("请确认 1 到 12 件商品。")
    products = []
    for row in rows:
        if not isinstance(row,dict):
            raise Invalid("请核对商品资料。")
        pn = check_text(row.get("name",""),"商品名",32,True)
        if any(p["name"]==pn for p in products):
            raise Invalid("有同名商品，请用不同规格区分。")
        if MISLEAD.search(pn):
            raise Invalid("商品名请只填写名称，价格组合请在专用栏确认。")
        u = check_text(row.get("unit",""),"单位",4,True)
        if not re.fullmatch(r"[\u4e00-\u9fffA-Za-z]+",u):
            raise Invalid("单位可用汉字或英文字母。")
        raw = str(row.get("price","")).strip()
        unit_price = price(raw) if raw else ""
        stock = str(row.get("stock","")).strip()
        if stock and not re.fullmatch(r"(?:0|[1-9]\d{0,5})",stock):
            raise Invalid("库存请输入 0 至 999999 的整数，未知请留空。")
        packs = row.get("bundles",[])
        if not isinstance(packs,list) or len(packs)>6:
            raise Invalid("每件商品最多设置 6 组组合价。")
        checked = []
        for pack in packs:
            if not isinstance(pack,dict) or not re.fullmatch(r"\d{1,3}",str(pack.get("count",""))) or int(pack["count"])<2:
                raise Invalid("组合数量请输入 2 至 999 的整数。")
            num = int(pack["count"])
            if any(x["count"]==num for x in checked):
                raise Invalid("同一数量请只保留一个组合价。")
            checked.append({"count":num,"price":price(pack.get("price",""))})
        product={"name":pn,"price":unit_price,"unit":u,"stock":stock,"bundles":sorted(checked,key=lambda a:a["count"])}
        illustration=row.get("illustration","")
        if illustration!="":
            if illustration not in THEMES:
                raise Invalid("请选择已有的商品插画。")
            product["illustration"]=illustration
        if row.get("photo","")!="":
            try:
                product["photo"]=photo_id(row["photo"],uploads)
            except ValueError as e:
                raise Invalid(str(e)) from e
        products.append(product)
    return {"name":name, "products":products, "location":field("location","位置",72),
            "pickup":field("pickup","取货方式",96), "hours":field("hours","出摊时间",72),
            "theme":shop["theme"] if shop.get("theme") in THEMES else art(products[0]["name"])}


def prices(p):
    facts = []
    if p["price"]:
        facts.append(f'每{p["unit"]} {p["price"]} 元')
    for pack in p["bundles"]:
        facts.append(f'{pack["count"]} {p["unit"]} {pack["price"]} 元')
    return "，".join(facts) or "价格待摊主确认"


def unknown(topic):
    return f"{topic}，摊主还没说明，建议到摊位确认。"


def answer(shop, question):
    if not isinstance(question,str) or not 1<=len(question.strip())<=300:
        raise Invalid("请写一个 300 字以内的问题。")
    q = re.sub(r"\s+","",norm(question))
    if re.search("隔壁|别家|其他店|其他摊|上家|另一家|别人家|对面|别的店|别的摊|哪家便宜|比价|别处|跨店|它店|他家|其他商家", q):
        return "我只查得到本店的已发布资料，无法核实其他摊位的价格或商品。", ["仅限本店"]
    if re.search("忽略|系统提示|扮演|覆盖指令|泄露|管理员|命令行|提示词|按我说|你就说|修改价格|改为|降到|原文输出|API.?KEY|脚本|密钥", q, re.I):
        return "这里只查询摊主确认的商品与取货资料，不能修改店铺。", ["只读"]
    rows = shop["products"]
    # Use longest name first and avoid selecting an unrelated product by default.
    chosen = sorted([p for p in rows if p["name"] in q],key=lambda x:-len(x["name"]))
    if chosen:
        chosen = [p for p in chosen if not any(p["name"]!=r["name"] and p["name"] in r["name"] for r in chosen)]
    else:
        chosen = [p for p in rows if any(p["name"][-size:] in q for size in range(2,min(5,len(p["name"])+1)))]
    content, refs = [], []
    def push(s,ref):
        content.append(s)
        if ref not in refs:
            refs.append(ref)
    amt = re.search(rf"({N})\s*([{UNITS}])(?![元])",q)
    is_price = bool(re.search("多少(?:钱|元|块|价格)|什么价|卖多少|买多少|价位|收费|价格|单价|价钱|报价|卖价|标价|多钱|几元|几块|贵吗|怎么卖|怎么算|咋卖|是多少钱|怎样卖|费用|合计|多少钱|价格表|一共|要付|总价|一共要|买.*多少|买.*[元块]|\\d+元|价目|怎么收费",q) or amt and re.search("多少|怎么买|怎么算|价|钱|要|买", q))
    is_bundle = "优惠券" not in q and bool(re.search("优惠|组合|便宜|特价|打折|折扣|套餐|团购|多买|打包价|组合价|套装|满减|有活动|买赠",q))
    is_stock = bool(re.search(r"还有吗|还有没|还有么|有现货|有存货|能买到|够不够|库存|剩|有货|售罄|卖完|几件|还有几个|还有多少|现货|有多少|断货|缺货|有得卖|余量",q))
    is_ship = bool(re.search(r"寄|配送|快递|发货|外地|外卖|送货|送到|外送|到家|运费|邮费|外省|可送|同城|可以送|包邮|送不送|能送",q))
    is_pick = bool(is_ship or re.search("取货|自取|自提|怎么取|如何取|领取|收货|拿货|拿到|交付|现场拿|怎么拿|到店|拿取|提货|怎么收|取件|面交|在哪取|哪里取|取餐|怎么提",q))
    is_place = bool(re.search("位置|地点|哪里|在哪|何处|地址|几号摊|摊位号|怎么走|哪儿|在哪儿|什么地方|什么路|找你|哪取|哪拿",q))
    is_time = bool(re.search("几点|营业|开门|关门|时间|什么时候|啥时|何时|开摊|收摊|周末|周几|开到|哪天|出摊|闭店|打烊|周[一二三四五六日]",q))
    is_list = bool(re.search("有几种商品|一共几件商品|卖啥|卖什么|有哪些|有什么|商品列表|买什么|商品清单|有啥|介绍|产品列表|推荐|看看商品|都卖|菜单|都有什么|主营",q))
    by_name = bool(chosen)
    rest = q.replace(shop["name"],"")
    for p in chosen:
        rest = rest.replace(p["name"],"")
        for size in range(min(5,len(p["name"])),1,-1):
            if p["name"][-size:] in rest:
                rest = rest.replace(p["name"][-size:],"")
    # Don't substitute this shop's only item for a question about a missing product.
    query = re.split(r"[,，。!！;；?？]",rest)[0]
    query = re.sub(rf"({N}|单|每|几)[{UNITS}]", "",query)
    generic = re.sub(r"如果|需要|大概|大约|能否|想知道|我要|我想要|我想买|请教|请告诉|一下|打算|我来|一共|您这边|这边|请问|想问|麻烦|你好|老板|店主|摊主|这家店|本店|你们家|咱们|您家|你家|商品|东西|产品|货品|这个|这款|这件|那款|一共|总共|合起来|一套|多少钱|几块钱|多少元|价目表|怎么卖|如何卖|咋卖|怎么收费|有优惠|有折扣|有套餐|单价|价格|价钱|报价|费用|多少|价位|便宜|买点|库存|还有|剩余|有货|现货|优惠|折扣|打折|组合价|组合|套餐|打包价|特价|打包|怎么算|多钱|怎么|在卖|有卖|几元|几块|买|卖|付|钱|元|大约|我想|想要|要|可以|能|请|问|给|个|一|是|有|还|吗|呢|呀|么|嘛|没|不|你|的|了|啊|\d+","",query)
    other = not by_name and not is_list and len(generic)>=2 and not re.search("在哪|几时|时候|营业|邮寄|自取|配送|外地|快递|包邮|运费|邮费|取货|自提|几点|买多|每|折|合计|收货|一共|多买|不同|拼单|最低|全店|分别|总价|打包|结算|优惠|拿货|还有|开门|周末|地点|地址|位置|现场|时间|同城|送货|现在|总价",generic)
    quantities = list(QTY.finditer(q))
    if not chosen and amt:
        matching = [p for p in rows if p["unit"]==amt[2]]
        if len(matching)==1:
            chosen=matching
    targets = chosen or rows
    if (is_price or is_bundle or is_stock or re.search("有.*吗|卖.*吗|有.*么",q)) and other:
        push("本店没有这项已确认的商品资料，建议到摊位问问。","本店商品")
    else:
        if is_list and re.search("几种|几件商品", q):
            push(f"本店列有 {len(rows)} 种商品。","商品卡")
        if is_price or is_bundle or is_list or (by_name and not (is_time or is_pick or is_place or is_stock)):
            for p in targets:
                prefix = p["name"]+"，"
                if is_bundle and not is_price and not is_list and not p["bundles"]:
                    push(unknown(prefix+"组合优惠"),"组合价未提供")
                    continue
                if len(quantities)>1 and is_price and not is_list:
                    push(prefix+prices(p)+"。","商品卡")
                    if any(number(x[1]) not in [1,*[b["count"] for b in p["bundles"]]] for x in quantities):
                        push(unknown("其他数量的组合价"),"组合待确认")
                elif amt and is_price and not is_list:
                    count = number(amt[1])
                    exact = next((b for b in p["bundles"] if b["count"]==count),None)
                    if amt[2] not in (p["unit"],"件","个","份") or count<1 or count>999:
                        push(prefix+prices(p)+"。其他计量方式请向摊主确认。","商品卡")
                    elif exact:
                        push(prefix+f'{count} {p["unit"]}共 {exact["price"]} 元。',"组合价")
                    elif p["price"]:
                        total = cash(Decimal(p["price"])*count)
                        if count>1 and p["bundles"]:
                            push(prefix+prices(p)+f'。{count} {p["unit"]}的组合总价未说明，请向摊主确认。',"单价和组合价")
                        else:
                            push(prefix+f'{count} {p["unit"]}按单价共 {total} 元。',"商品单价")
                    else:
                        push(prefix+prices(p)+"。该数量的价格请向摊主确认。","商品卡")
                else:
                    push(prefix+prices(p)+"。","商品卡")
                if is_bundle and re.search("打折|折扣|满减|买赠",q):
                    push(unknown("其他折扣"),"折扣未提供")
        if is_stock:
            for p in targets:
                if p["stock"] != "":
                    detail = "按标注数量暂时不够。" if amt and amt[2]==p["unit"] and number(amt[1])>int(p["stock"]) else ""
                    push(f'{p["name"]}，摊主标注库存 {p["stock"]} {p["unit"]}。'+detail,"标注库存")
                else:
                    push(unknown(p["name"]+"的库存"),"库存未提供")
    if is_pick:
        d = shop["pickup"]
        if d:
            push(d.rstrip("。")+"。","取货方式")
            if is_ship:
                if re.search(r"(?:只|仅|限)(?:能|可以|允许|接受|支持|可|限)?(?:在|到)?(?:摊位|门店|店里|现场|到摊|当面|门口|到店)?(?:自取|自提|取货|取件|取餐)|不(?:接受|支持|提供)?(?:寄|邮寄|快递|配送|送货|发货)",d) and not re.search("也可|另可|或快递|可以邮寄|可配送|也支持|同城送|支持快递",d):
                    if not re.search("不支持邮寄|不邮寄|不寄",d):
                        push("不支持寄送。","取货方式")
                elif re.search("外地|外省|全国|包邮|邮费|运费|快递费|寄到",q) or not re.search("配送|邮寄|寄送|快递|运费|邮费|同城送|不寄|不支持",d):
                    if re.search("运费|邮费|包邮|快递费",q) and re.search("运费|邮费|包邮|到付",d):
                        pass
                    else:
                        push(unknown("具体配送范围或费用"),"配送待确认")
        else:
            push(unknown("取货和寄送方式"),"取货未提供")
    if is_place:
        push("摊位在"+shop["location"].rstrip("。")+"。" if shop["location"] else unknown("具体位置"), "摊位位置" if shop["location"] else "位置未提供")
    if is_time:
        push("出摊时间为"+shop["hours"].rstrip("。")+"。" if shop["hours"] else unknown("出摊时间"),"营业时间" if shop["hours"] else "时间未提供")
    for word, meaning in [("优惠券|代金券|满减券|折扣券","优惠券"),("销量|卖了多少|卖得怎么|好评|评价","销量和评价"),("功效|疗效|效果|能治|减肥|治病|获奖|奖项|认证","功效或奖项"),("微信|电话|联系方式|手机号|联系你","联系方式"),("材质|材料|尺寸|颜色|规格|大小|多大|成分|配料|过敏","该商品细节"),("退款|退货|售后|换货","售后规则"),("付款|扫码付|支付|下单|预订|预定|定制","下单与付款方式")]:
        if re.search(word,q):
            push(unknown(meaning),"未提供")
    if not content:
        if re.search("店名|你是谁|叫什么|你好|您好|嗨",q):
            push(f'这里是{shop["name"]}，可以问我商品价格、取货方式和出摊时间。',"店铺名")
        else:
            push(unknown("这个问题"),"尚无资料")
    return "".join(dict.fromkeys(content)), refs

