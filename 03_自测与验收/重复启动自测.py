"""Windows-only repeat-launch and occupied-port checks. Isolated loopback sockets, no browser pop-up."""
from __future__ import annotations
import http.client
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

SRC=Path(__file__).resolve().parents[1]/"01_项目源码"
sys.path.insert(0,str(SRC))
import server


def launch(port,data_dir,limit=5,normal=True):
    env=dict(os.environ, PYTHONUTF8="1", OPC_PYTHON=sys.executable, OPC_NO_OPEN="1",
             HTTP_PROXY="http://127.0.0.1:1", HTTPS_PROXY="http://127.0.0.1:1", NO_PROXY="")
    # Keep stdin open on success so that an accidental PAUSE actually blocks the test.
    args=[os.environ["COMSPEC"],"/D","/C","启动店铺.cmd","--port",str(port),
          "--no-model","--lan","off","--data-dir",str(data_dir)]
    start=time.monotonic()
    p=subprocess.Popen(args,cwd=SRC,env=env,stdin=subprocess.PIPE if normal else subprocess.DEVNULL,
                       stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        p.wait(timeout=limit)
        output=p.stdout.read().decode("utf-8",errors="replace")
        return p.returncode,output,time.monotonic()-start
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=3)
        if p.stdin:p.stdin.close()
        p.stdout.close()


@contextmanager
def occupied(kind):
    requests=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            requests.append(self.path)
            if kind=="timeout":
                time.sleep(2.5)
                return
            self.send_response(302 if kind=="redirect" and self.path=="/api/health" else 200)
            if kind=="redirect":
                self.send_header("Location",f"http://127.0.0.1:{self.server.server_port}/destination")
            values={"service":"market30","owner":True,"ok":True}
            if kind=="foreign":values["service"]="other_app"
            if kind=="guest":values["owner"]=False
            if kind=="wrong_type":values["owner"]=1
            if kind=="failed":values["ok"]=False
            body=json.dumps(values).encode()
            if kind=="oversized":body=body+b" "*5000
            if kind=="html":body=b"<html>wrong service</html>"
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    fake=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    worker=threading.Thread(target=fake.serve_forever,kwargs={'poll_interval':.05},daemon=True)
    worker.start()
    try:
        yield fake.server_port,requests,worker
    finally:
        fake.shutdown()
        fake.server_close()


@unittest.skipUnless(os.name=="nt","Windows launcher only")
class Relaunch(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix="重开 独立 ")
        self.addCleanup(temp.cleanup)
        self.dir=Path(temp.name)

    def test_fresh_service_and_second_cmd(self):
        first=server.Server(("127.0.0.1",0),server.Handler)
        first.store=server.Store(self.dir/"原始店铺", "",first.server_port,False)
        thread=threading.Thread(target=first.serve_forever,kwargs={"poll_interval":.05},daemon=True)
        thread.start()
        self.addCleanup(first.server_close)
        self.addCleanup(first.shutdown)
        port=first.server_port
        previous=first.store.shops()
        alternate=self.dir/"第二次 的数据"
        code,msg,elapsed=launch(port,alternate)
        self.assertEqual(code,0,msg)
        self.assertIn("已启动",msg)
        self.assertIn("http://127.0.0.1:"+str(port)+"/",msg)
        self.assertTrue(thread.is_alive())
        self.assertFalse(alternate.exists())
        self.assertEqual(previous,first.store.shops())
        c=http.client.HTTPConnection("127.0.0.1",port,timeout=2)
        try:
            c.request("GET","/api/health")
            self.assertEqual(json.loads(c.getresponse().read()),dict(service="market30",ok=True,owner=True))
        finally:
            c.close()
        print(f"真实 Windows CMD 复启，退出 0，无暂停，原数据不变，另一个数据目录未创建，用时 {elapsed:.3f} 秒。",flush=True)

    def test_open_option_and_no_open_gate(self):
        with occupied("owner") as (port,seen,worker):
            url=f"http://127.0.0.1:{port}/"
            for requested,disabled,count in [(True,"0",1),(True,"1",0),(False,"0",0)]:
                args=["server.py","--port",str(port)]+(["--open"] if requested else [])
                with patch.object(sys,"argv",args),patch.dict(os.environ,{"OPC_NO_OPEN":disabled}),\
                     patch.object(server.webbrowser,"open",return_value=True) as opener,redirect_stdout(io.StringIO()):
                    self.assertEqual(server.main(),0)
                    self.assertEqual(opener.call_count,count)
                    if count:opener.assert_called_once_with(url)
            self.assertEqual(seen,["/api/health"]*3)
        print("浏览器打开函数替身核对通过，--open 触发一次，禁弹窗或无 --open 为零次。",flush=True)

    def test_foreign_program_and_timeout(self):
        scratch=self.dir/"不应创建"
        for kind in ("foreign","guest","wrong_type","failed","redirect","html","oversized","timeout"):
            with self.subTest(kind=kind),occupied(kind) as (port,seen,worker):
                code,msg,elapsed=launch(port,scratch,normal=False)
                self.assertEqual(code,1,msg)
                self.assertIn("未确认本题店主服务",msg)
                self.assertNotIn("http://127.0.0.1",msg)
                self.assertFalse(scratch.exists())
                self.assertTrue(worker.is_alive())
                self.assertEqual(seen,["/api/health"])
                args=["server.py","--port",str(port),"--open","--data-dir",str(scratch)]
                with patch.object(sys,"argv",args),patch.dict(os.environ,{"OPC_NO_OPEN":"0"}),\
                     patch.object(server.webbrowser,"open") as opener,redirect_stdout(io.StringIO()):
                    self.assertEqual(server.main(),1)
                    opener.assert_not_called()
                self.assertEqual(seen,["/api/health"]*2)
                print(f"{kind}：真实 CMD 退出 1，用时 {elapsed:.3f} 秒。原监听仍存活，未打开网页、未建库、未跳转。",flush=True)


if __name__=="__main__":
    unittest.main(verbosity=2)

