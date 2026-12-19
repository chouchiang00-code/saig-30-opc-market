"""街角开张 · #30. Run with Python 3.10+, no package installation needed."""
from __future__ import annotations
import argparse
import hashlib
import hmac
import http.client
import io
import ipaddress
import json
import os
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "vendor"))
import segno
from market import Invalid, validate, answer, parse, PRIVATE, SAFETY, art
from photos import MAX_ENCODED, PHOTO_HASH

SAMPLES = ROOT.parent / "02_数据与素材" / "五家样例店.json"
PUBLIC = ROOT / "public"
ID = r"([a-z0-9-]{2,32})"
TZ = timezone(timedelta(hours=8))
LOCAL = "127.0.0.1"
LOCK = threading.Lock()
CLOUD_LOCK = threading.Lock()


def in_seal_period():
    now=datetime.now(TZ)
    return (datetime(2026,12,18,18,tzinfo=TZ)<=now<datetime(2026,12,19,10,tzinfo=TZ)
            or datetime(2026,12,19,18,tzinfo=TZ)<=now<datetime(2026,12,20,tzinfo=TZ))


def closing_soon(seconds=0):
    now=datetime.now(TZ)
    return in_seal_period() or (now.date().isoformat() in ("2026-12-18","2026-12-19")
           and now.hour<18 and (now+timedelta(seconds=seconds)).hour>=18)


def millis():
    return time.time_ns() // 1_000_000


def timestamp(ms):
    return datetime.fromtimestamp(ms/1000, TZ).isoformat(timespec="milliseconds") if ms else None


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def addresses():
    """Choose only a locally assigned RFC1918 address. Never bind all adapters."""
    allowed = [ipaddress.ip_network(s) for s in ("10.0.0.0/8","192.168.0.0/16","172.16.0.0/12")]
    ips = set()
    try:
        ips.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return sorted((a for a in ips if any(ipaddress.ip_address(a) in net for net in allowed)),
                  key=lambda x: (not x.startswith("192.168."), not x.startswith("10."), x))


def helper_path():
    explicit = os.environ.get("OPC_SAIG_TOOL")
    if explicit:
        p = Path(explicit)
        if p.is_absolute() and p.is_file() and p.name=="saig_tools.py":
            return p
        return None
    return None


def cloud_parse(text, shop, tool):
    """Single opt-in call. Only verbatim names may be suggested; no prices or other facts."""
    if tool is None:
        return "未配置比赛工具，已使用本地规则。"
    if PRIVATE.search(text) or SAFETY.search(text) or re.search("隐私|联系|手机号|微信|邮箱|证件|地址|住址|身份证|[0-9]{6,}|私密|禁止|不外发|不上传|离线|仅本地",text):
        return "资料含疑似敏感或本地限定内容，已仅用本地规则。"
    if not CLOUD_LOCK.acquire(False):
        return "已有请求处理中，本次使用本地规则。"
    try:
        question = ("仅提取这段虚构市集文本里逐字存在的店名和商品名称，不要改写，不要补充。"
                    '只输出 JSON {"name":"原句中的店名","products":["商品1","商品2"]}，缺失留空。\n'
                    + json.dumps(text, ensure_ascii=False))
        payload = dump({"order":30,"allow_cloud":True,"model":"qwen4-max","text":question}).encode()
        proc = subprocess.run([sys.executable,"-I","-B",str(ROOT/"saig_bridge.py"),str(tool)],input=payload,
                              capture_output=True,timeout=12,cwd=tool.parent,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        result = json.loads(proc.stdout.decode("utf-8-sig"))
        if not result.get("ok"):
            code = result.get("code","")
            code = code if isinstance(code,str) and re.fullmatch(r"[A-Z0-9_]{1,25}",code) else "不可用"
            return f"比赛模型{code}，已使用本地规则。"
        response = json.loads(result["text"].strip().removeprefix("```json").removesuffix("```").strip())
        def proven(value):
            return isinstance(value,str) and 1<=len(value)<=32 and value in text and not re.search(r"[，。；！\n<>0-9]",value)
        changed = False
        name = response.get("name")
        if proven(name) and (not shop["name"] or name in shop["name"]):
            shop["name"] = name
            changed = True
        items = response.get("products")
        if isinstance(items,list) and len(items)==len(shop["products"]):
            for row, name in zip(shop["products"],items):
                if proven(name) and (not row["name"] or name in row["name"]):
                    row["name"] = name
                    changed = True
            shop["theme"]=art(shop["products"][0]["name"])
        return "SAIG 辅助提取原文名称，金额与其他资料由本地规则处理。" if changed else "SAIG 未提供可核实的补充，保留本地结果。"
    except subprocess.TimeoutExpired:
        return "比赛模型超时，已使用本地规则。"
    except (OSError, ValueError, AttributeError, KeyError, TypeError, RecursionError):
        return "比赛模型结果未能核实，已使用本地规则。"
    finally:
        CLOUD_LOCK.release()


class Store:
    def __init__(self, folder, lan, port, enable_model=True):
        self.path=folder / "shops.sqlite3"
        folder.mkdir(parents=True,exist_ok=True)
        self.lan=lan
        self.port=port
        self.tool=helper_path() if enable_model else None
        self.secret=secrets.token_bytes(32)
        self.samples=json.loads(SAMPLES.read_text("utf-8-sig"))
        with closing(self.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS shops (
                id TEXT PRIMARY KEY, facts TEXT NOT NULL, demo INTEGER NOT NULL,
                revision INTEGER NOT NULL, started INTEGER, created INTEGER NOT NULL,
                updated INTEGER NOT NULL, verified INTEGER, runid TEXT UNIQUE)""")
            db.execute("""CREATE TABLE IF NOT EXISTS photos (
                shop_id TEXT NOT NULL, digest TEXT NOT NULL, jpeg BLOB NOT NULL,
                PRIMARY KEY(shop_id,digest))""")
            self.seed(db, replace=False)

    def connect(self):
        conn=sqlite3.connect(self.path,timeout=5)
        conn.row_factory=sqlite3.Row
        return conn

    def seed(self, db, replace):
        now=millis()
        for sample in self.samples:
            data=dump(validate(sample))
            code=sample["id"]
            exists=db.execute("SELECT demo FROM shops WHERE id=?",(code,)).fetchone()
            if not exists:
                db.execute("INSERT INTO shops(id,facts,demo,revision,created,updated) VALUES(?,?,1,1,?,?)",(code,data,now,now))
            elif replace and exists["demo"]:
                db.execute("UPDATE shops SET facts=?,revision=revision+1,updated=? WHERE id=? AND demo=1",(data,now,code))
                db.execute("DELETE FROM photos WHERE shop_id=?",(code,))

    def start(self):
        first=str(millis())+"-"+secrets.token_hex(12)
        return {"token":first+"-"+hmac.new(self.secret,first.encode(),hashlib.sha256).hexdigest(),
                "startedAt":timestamp(int(first.split("-")[0]))}

    def verify_start(self, run):
        if isinstance(run,str) and re.fullmatch("[0-9]{13}-[a-f0-9]{24}-[a-f0-9]{64}",run):
            first, signature=run.rsplit("-",1)
            if hmac.compare_digest(signature,hmac.new(self.secret,first.encode(),hashlib.sha256).hexdigest()):
                return int(run.split("-")[0])
        raise Invalid("计时已失效，请重新开始本次开店。")

    def url(self, code):
        return f"http://{self.lan}:{self.port}/s/{code}" if self.lan else ""

    def unpack(self,row,owner=False):
        if row is None:
            raise KeyError()
        obj=json.loads(row["facts"])
        obj.update(id=row["id"],revision=row["revision"],demo=bool(row["demo"]),updatedAt=timestamp(row["updated"]))
        obj["shareUrl"]=self.url(row["id"])
        if owner:
            obj.update(startedAt=timestamp(row["started"]),
                       publishedAt=timestamp(row["created"]), verifiedAt=timestamp(row["verified"]),
                       elapsedMs=row["verified"]-row["started"] if row["started"] and row["verified"] else None)
        return obj

    def get(self,code,owner=False):
        with closing(self.connect()) as db:
            row=db.execute("SELECT * FROM shops WHERE id=?",(code,)).fetchone()
        return self.unpack(row,owner)

    def shops(self):
        with closing(self.connect()) as db:
            return [self.unpack(row,True) for row in db.execute("SELECT * FROM shops ORDER BY demo ASC, CASE WHEN demo=0 THEN -updated ELSE rowid END")]

    def photo(self,code,digest):
        with closing(self.connect()) as db:
            row=db.execute("SELECT jpeg FROM photos WHERE shop_id=? AND digest=?",(code,digest)).fetchone()
            return row["jpeg"] if row else None

    def sync_photos(self,db,code,products,uploads):
        # Rows are the current shop's published images only. Roll back with the facts on error.
        wanted={p["photo"] for p in products if "photo" in p}
        current={r["digest"] for r in db.execute("SELECT digest FROM photos WHERE shop_id=?",(code,))}
        if wanted-current-uploads.keys():
            raise Invalid("商品图片已失效，请重新选择本店图片。")
        db.executemany("INSERT INTO photos(shop_id,digest,jpeg) VALUES(?,?,?)",
                       [(code,key,uploads[key]) for key in wanted-current])
        db.executemany("DELETE FROM photos WHERE shop_id=? AND digest=?",
                       [(code,key) for key in current-wanted])

    def publish(self,data):
        if data.get("confirmed") is not True:
            raise Invalid("请核对店主资料后再发布。")
        uploads={}
        facts=validate(data.get("shop"),uploads=uploads)
        code=data.get("id")
        now=millis()
        with LOCK, closing(self.connect()) as db, db:
            if code is not None:
                if not isinstance(code,str) or not re.fullmatch(ID,code):
                    raise Invalid("店铺编号无效。")
                cur=db.execute("UPDATE shops SET facts=?, revision=revision+1,updated=? WHERE id=? AND revision=?",
                               (dump(facts),now,code,data.get("revision") if type(data.get("revision")) is int else -1))
                if cur.rowcount!=1:
                    raise Invalid("本店已由其他窗口更新，请从店铺簿重新打开再编辑。")
            else:
                run=data.get("token")
                started=self.verify_start(run)
                row=db.execute("SELECT * FROM shops WHERE runid=?",(run,)).fetchone()
                if row:
                    if row["facts"]!=dump(facts):
                        raise Invalid("本次开店已发布，请在店铺簿修改或重新开店。")
                    return self.unpack(row,True)
                code=secrets.token_hex(6)
                db.execute("INSERT INTO shops(id,facts,demo,revision,started,created,updated,runid) VALUES(?,?,0,1,?,?,?,?)",
                           (code,dump(facts),started,now,now,run))
            self.sync_photos(db,code,facts["products"],uploads)
        return self.get(code,True)

    def checked(self,code,revision):
        with LOCK, closing(self.connect()) as db,db:
            db.execute("UPDATE shops SET verified=? WHERE id=? AND revision=? AND started IS NOT NULL AND verified IS NULL",
                       (millis(),code,revision))
        return self.get(code,True)


class Handler(BaseHTTPRequestHandler):
    server_version="Market30/1"
    sys_version=""

    def log_message(self,*args):
        # No question, IP address, or shop data is written to logs.
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def send(self,status,content,kind):
        if isinstance(content,str):
            content=content.encode()
        self.send_response(status)
        self.send_header("Content-Type",kind)
        self.send_header("Cache-Control","no-store, max-age=0")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
        self.send_header("Content-Length",str(len(content)))
        self.end_headers()
        if self.command!="HEAD":
            self.wfile.write(content)

    def json(self,obj,status=200):
        return self.send(status,dump(obj),"application/json; charset=utf-8")

    def error(self,msg,status=400):
        self.json({"error":msg},status)

    def asset(self,filename,kind):
        self.send(200,(PUBLIC/filename).read_bytes(),kind+"; charset=utf-8")

    def dispatch(self,post=False):
        if closing_soon(5):
            return self.error("已进入赛时封存阶段。",503)
        db=self.server.store
        host=self.headers.get("Host","").lower()
        ip=self.server.server_address[0]
        owner=ip==LOCAL and self.client_address[0]==LOCAL
        addresses={f"{ip}:{db.port}"}
        if owner:
            addresses.add(f"localhost:{db.port}")
        if host not in addresses or not owner and ipaddress.ip_address(self.client_address[0]) not in self.server.subnet:
            return self.error("请使用此设备的本地或同网段顾客地址。",403)
        if self.headers.get("Origin") not in (None,"http://"+host) or self.headers.get("Sec-Fetch-Site")=="cross-site" and post:
            return self.error("仅允许同源请求。",403)
        path=urlsplit(self.path).path
        try:
            if not post:
                if path in ("/app.css","/common.js","/guest.js","/logo.svg"):
                    ext=path.rsplit(".",1)[1]
                    return self.asset(path[1:],{"css":"text/css","js":"text/javascript","svg":"image/svg+xml"}[ext])
                if path=="/api/health":
                    return self.json({"service":"market30","ok":True,"owner":owner})
                if match:=re.fullmatch("/s/"+ID+r"/?",path):
                    db.get(match[1])
                    return self.asset("guest.html","text/html")
                if match:=re.fullmatch("/api/shop/"+ID,path):
                    return self.json(db.get(match[1]))
                if match:=re.fullmatch("/api/shop/"+ID+"/photo/("+PHOTO_HASH+r")\.jpg",path):
                    jpeg=db.photo(match[1],match[2])
                    if jpeg is None:
                        return self.error("本店图片不存在或已更换。",404)
                    return self.send(200,jpeg,"image/jpeg")
                if match:=re.fullmatch("/qr/"+ID+r"\.png",path):
                    uri=db.get(match[1])["shareUrl"]
                    if not uri:
                        return self.error("未启用局域网，不生成回环地址二维码。",409)
                    out=io.BytesIO()
                    segno.make_qr(uri,error="m").save(out,kind="png",scale=10,border=4,dark="#16243a",light="white")
                    return self.send(200,out.getvalue(),"image/png")
                if not owner:
                    return self.error("这是顾客访问地址，请扫码打开具体店铺。店主管理仅限本机。",403)
                if path=="/":
                    return self.asset("index.html","text/html")
                if path=="/owner.js":
                    return self.asset("owner.js","text/javascript")
                if path=="/api/shops":
                    return self.json({"shops":db.shops(),"lan":db.lan,"port":db.port,"modelTool":bool(db.tool),"imageSupport":True})
                return self.error("地址不存在。",404)
            ask=re.fullmatch("/api/shop/"+ID+"/ask",path)
            if not ask and not owner:
                return self.error("顾客端只可浏览和咨询。",403)
            if self.headers.get_content_type()!="application/json":
                return self.error("请用 JSON 提交。",415)
            size=self.headers.get("Content-Length","")
            limit=49152+(12*MAX_ENCODED if owner and path=="/api/publish" else 0)
            if not re.fullmatch("[0-9]{1,7}",size) or int(size)>limit:
                return self.error("请求过长。",413)
            data=json.loads(self.rfile.read(int(size)).decode("utf-8"))
            if not isinstance(data,dict):
                raise Invalid("请输入有效的店铺资料。")
            if ask:
                shop=db.get(ask[1])
                reply,refs=answer(shop,data.get("question"))
                return self.json({"answer":reply,"references":refs,"revision":shop["revision"],"shop":shop})
            if path=="/api/start":
                return self.json(db.start())
            if path=="/api/parse":
                text=data.get("text")
                shop,warnings=parse(text)
                mode="本地规则提取"
                if data.get("allowCloud") is True and not closing_soon(40):
                    mode=cloud_parse(text,shop,db.tool)
                return self.json({"shop":shop,"warnings":warnings,"mode":mode})
            if path=="/api/publish":
                return self.json(db.publish(data))
            if path=="/api/checked":
                if not isinstance(data.get("id"),str) or type(data.get("revision"))!=int:
                    raise Invalid("缺少校验版本。")
                return self.json(db.checked(data["id"],data["revision"]))
            if path=="/api/reset":
                if data.get("samplesOnly") is not True:
                    raise Invalid("请确认只恢复五家样例店。")
                with LOCK, closing(db.connect()) as conn,conn:
                    db.seed(conn,True)
                return self.json({"shops":db.shops()})
            return self.error("地址不存在。",404)
        except Invalid as e:
            self.error(str(e))
        except KeyError:
            self.error("没有找到该店铺，请核对分享地址。",404)
        except (ValueError,TypeError,OverflowError,UnicodeError,RecursionError):
            self.error("资料格式有误，请核对后重试。")
        except (TimeoutError,ConnectionError):
            pass
        except sqlite3.Error:
            self.error("本地写入暂时不可用，请检查目录权限或稍后重试。",503)

    def do_GET(self):
        self.dispatch()

    do_HEAD=do_GET

    def do_POST(self):
        self.dispatch(True)


class Server(ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=48
    allow_reuse_address=False


def running_owner(port, budget=1.5):
    """One direct loopback GET. http.client uses neither proxies nor redirects."""
    accepted = threading.Event()
    def probe():
        conn = http.client.HTTPConnection(LOCAL, port, timeout=min(1.0, budget))
        try:
            conn.request("GET", "/api/health", headers={"Connection":"close","Accept":"application/json"})
            with conn.getresponse() as response:
                if response.status != 200:
                    return
                raw = response.read(4097)
                if len(raw) > 4096:
                    return
                payload = json.loads(raw.decode("utf-8"))
                if (isinstance(payload,dict) and payload.get("service")=="market30"
                    and payload.get("ok") is True and payload.get("owner") is True):
                    accepted.set()
        except (OSError, http.client.HTTPException, ValueError, RecursionError):
            pass
        finally:
            conn.close()
    # Socket timeouts alone do not cap slow, fragmented response headers.
    worker = threading.Thread(target=probe, daemon=True)
    worker.start()
    worker.join(timeout=budget)
    return not worker.is_alive() and accepted.is_set()


def open_desktop(base, requested):
    if requested and os.environ.get("OPC_NO_OPEN")!="1":
        try:
            if not webbrowser.open(base):
                print("若浏览器未弹出，请直接访问上方地址。")
        except (OSError, webbrowser.Error):
            print("请手动在浏览器打开上方店主地址。")


def main():
    p=argparse.ArgumentParser(description="街角开张 #30")
    p.add_argument("--port",type=int,default=19030)
    p.add_argument("--data-dir",type=Path,default=ROOT/"runtime")
    p.add_argument("--lan",default="auto",help="本机私网 IPv4 地址，auto 自动选取，off 限本机")
    p.add_argument("--no-model",action="store_true",help="禁用可选比赛模型入口")
    p.add_argument("--open",action="store_true",help="打开本机店主页面")
    cfg=p.parse_args()
    if closing_soon(10):
        print("赛时已结束，作品封存期间不开启演示。")
        return 1
    if not 1024<=cfg.port<=65535:
        p.error("请使用 1024 至 65535 之间的空闲端口。")
    candidates=(19030,19130,19230) if cfg.port==19030 else (cfg.port,)
    for port in candidates:
        base=f"http://{LOCAL}:{port}/"
        try:
            local=Server((LOCAL,port),Handler)
            cfg.port=port
            break
        except OSError:
            if running_owner(port):
                print(f"街角开张 #30 已启动，继续使用现有店主工作台  {base}",flush=True)
                print("沿用已运行实例的店铺数据、网络设置和二维码。",flush=True)
                open_desktop(base,cfg.open)
                return 0
            print(f"端口 {port} 不可用，未确认本题店主服务。保留原进程。")
    else:
        print("请通过 --port 指定本项目的其他空闲端口。")
        return 1
    ips=addresses() if cfg.lan!="off" else []
    if cfg.lan not in ["auto","off",*ips]:
        local.server_close()
        p.error("仅接受本机私网 IP，可选 "+", ".join(ips+["off"]))
    lan=(ips[0] if ips else "") if cfg.lan=="auto" else ("" if cfg.lan=="off" else cfg.lan)
    share=None
    if lan:
        try:
            share=Server((lan,cfg.port),Handler)
            share.subnet=ipaddress.ip_network(lan+"/24",strict=False)
        except OSError:
            lan=""
            print("局域网监听不可用，切换为仅本机。")
    store=Store(cfg.data_dir.resolve(),lan,cfg.port,not cfg.no_model)
    local.store=store
    if share:
        share.store=store
        threading.Thread(target=share.serve_forever,daemon=True).start()
    print(f"街角开张 #30   店主  {base}")
    print(f"限定同网段 {share.subnet} 的只读顾客入口，可在店铺簿获取二维码。" if lan else "仅在本机演示，不会生成回环地址分享码。")
    print("Ctrl+C 停止本次服务。",flush=True)
    open_desktop(base,cfg.open)
    try:
        local.timeout=0.5
        while not closing_soon(5):
            local.handle_request()
    except KeyboardInterrupt:
        pass
    finally:
        local.server_close()
        if share:
            share.shutdown()
            share.server_close()
    return 0


if __name__=="__main__":
    raise SystemExit(main())
