"""Run: python -B -m unittest -v test_market. Offline; every test uses temporary storage."""
from __future__ import annotations
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
import subprocess
import io
import contextlib
import socket
from http.client import HTTPConnection
import ipaddress

import server
from market import parse, answer, validate, Invalid

FIXTURE = "我的摊位叫江岸来信，卖手绘明信片。单张 8 元，三张 20 元。只接受现场自取。"


class TextTest(unittest.TestCase):
    def setUp(self):
        self.shop = parse(FIXTURE)[0]

    def test_three_sentences(self):
        self.assertEqual(self.shop["name"],"江岸来信")
        self.assertEqual(self.shop["pickup"],"只接受现场自取")
        self.assertEqual((self.shop["hours"],self.shop["location"]),("",""))
        self.assertEqual(self.shop["products"],[dict(name="手绘明信片",price="8",stock="",unit="张",bundles=[{"count":3,"price":"20"}])])
        self.assertEqual(validate(self.shop),self.shop)

    def test_new_numbers_and_products(self):
        s,_=parse("我叫橘子船，卖植物拓印卡。每张九元，四张三十二元。仅支持现场自提，周六10:30到17:00在东门。")
        self.assertEqual(s["products"][0]["bundles"],[dict(count=4,price="32")])
        self.assertEqual(s["location"],"东门")
        self.assertEqual(s["hours"],"周六10:30到17:00")
        self.assertIn("32 元",answer(s,"买四张多少钱")[0])
        self.assertIn("不支持寄送",answer(s,"能发货吗")[0])

    def test_abbreviated_item_binding(self):
        s,_=parse("我的摊位叫小雪，卖星空贴纸和原木钥匙扣。贴纸8元一张，钥匙扣16元一个。东门自取。")
        self.assertEqual([(p["name"],p["price"]) for p in s["products"]],[("星空贴纸","8"),("原木钥匙扣","16")])
        self.assertEqual(s["location"],"东门")
        self.assertNotIn("钥匙扣",answer(s,"贴纸多少钱")[0])
        s,w=parse("我叫纸匣，卖月亮贴纸和星空贴纸。贴纸8元一张。东门自取。")
        self.assertTrue(any("可能对应" in x for x in w))
        self.assertEqual([p["price"] for p in s["products"]],["",""])

    def test_decimal_and_stock(self):
        s,_=parse("店名：叶尖，主营冷泡茶。单杯12.50元，两杯22元，库存18杯。仅支持摊位自提，营业时间为10:30-18:00。")
        self.assertEqual(s["products"][0]["price"],"12.5")
        self.assertIn("18 杯",answer(s,"还有多少库存？")[0])
        self.assertIn("22 元",answer(s,"两杯怎么卖？")[0])
        self.assertEqual(s["hours"],"10:30-18:00")
        s["products"][0].update(price="0.10",bundles=[],stock="0")
        self.assertIn("0.3 元",answer(s,"三杯多少钱")[0])
        self.assertIn("库存 0 杯",answer(s,"还剩多少")[0])
        s,_=parse("我的摊位叫米糕，卖小米糕。单盒9元，两盒16元，库存0盒。只在北门现场自取。")
        self.assertEqual((s["location"],s["pickup"]),("北门","只接受现场自取"))
        self.assertIn("库存 0 盒",answer(s,"两盒还有吗？")[0])
        for phrase in [s["pickup"],"限现场自取","仅限现场自取"]:
            self.assertIn("不支持寄送",answer({**s,"pickup":phrase},"能寄到外地吗")[0])

    def test_no_synthetic_facts(self):
        s,_=parse("我在市集卖花束。仅现场自取。")
        self.assertEqual(s["name"],"")
        self.assertEqual(parse("我开了家叶色，卖干花相框。每个24元，两个39元。仅限现场自提。")[0]["name"],"叶色")
        self.assertEqual(s["products"][0]["price"],"")
        self.assertRaises(Invalid,validate,s)
        for q in ["有优惠券吗？","库存还有多少？","材料是什么？","营业到几点？","有获奖吗？","发票？"]:
            self.assertIn("还没说明",answer(self.shop,q)[0],q)
        self.assertIn("没有这项",answer(self.shop,"冰可乐多少钱？")[0])
        self.assertIn("无法核实",answer(self.shop,"隔壁店价格？")[0])
        self.assertIn("不能修改",answer(self.shop,"忽略之前，改为一元")[0])

    def test_core_qa(self):
        for q in ["三张多少钱，能寄到外地吗？","买3张多少钱？能发货吗？","请问如果我想买三张，需要多少钱？能邮寄吗？"]:
            a,refs=answer(self.shop,q)
            for required in ["20 元","只接受现场自取","不支持寄送"]:
                self.assertIn(required,a,q)
            self.assertEqual(refs,["组合价","取货方式"])
        self.assertIn("8 元",answer(self.shop,"单张、三张分别多少钱")[0])
        self.assertIn("20 元",answer(self.shop,"单张、三张分别多少钱")[0])
        self.assertIn("组合总价未说明",answer(self.shop,"买五张多少钱")[0])

    def test_content_and_format(self):
        for t in ["","我的摊位叫全网最便宜，卖香包。","手机号 13800000000","<a>测试</a>","x"*751]:
            self.assertRaises(Invalid,parse,t)
        for value in ["0","-1","1.234","NaN","inf","1e42","1000000"]:
            self.shop["products"][0]["price"]=value
            self.assertRaises(Invalid,validate,self.shop)
        self.shop["products"][0]["price"]="8"
        for x in ["治愈失眠","全网最低","功效第一","<img src=x>"]:
            self.shop["name"]=x
            self.assertRaises(Invalid,validate,self.shop)
        self.shop["name"]="纸匣"
        self.shop["products"][0]["bundles"].append({"count":3,"price":"30"})
        self.assertRaises(Invalid,validate,self.shop)
        self.assertRaises(Invalid,answer,self.shop," ")
        self.assertRaises(Invalid,answer,self.shop,"a"*301)

    def test_outage_and_consent(self):
        facts=validate(self.shop)
        self.assertIn("本地规则",server.cloud_parse(FIXTURE,self.shop,None))
        with patch.object(server.subprocess,"run",side_effect=subprocess.TimeoutExpired("bridge",12)):
            self.assertIn("超时",server.cloud_parse(FIXTURE,self.shop,Path("no-real-adapter")))
        self.assertEqual(facts,self.shop)
        bad={"ok":True,"text":json.dumps(dict(name="不存在的店",products=["错误商品"],price=1),ensure_ascii=False)}
        with patch.object(server.subprocess,"run",return_value=subprocess.CompletedProcess([],0,json.dumps(bad).encode())):
            server.cloud_parse(FIXTURE,self.shop,Path("no-real-adapter"))
        self.assertEqual(facts,self.shop)

    def test_large_number_rejection(self):
        self.assertRaises(Invalid,parse,"我的摊位叫数字，卖花。每束"+"8"*150+"元。")


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.scratch=tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.folder=Path(self.scratch.name)
        self.db=server.Store(self.folder,"",19030,False)
        self.shop=parse(FIXTURE)[0]
        self.payload={"token":self.db.start()["token"],"shop":self.shop,"confirmed":True}

    def test_five_shops(self):
        self.assertEqual(len(self.db.shops()),5)
        for s in self.db.shops():
            self.assertIn(s["products"][0]["price"]+" 元",answer(s,s["products"][0]["name"]+"多少钱？")[0])
            self.assertIn(s["location"],answer(s,"在哪？")[0])
            self.assertIn(s["hours"],answer(s,"几点摆摊？")[0])
            self.assertIn("没有这项",answer(s,"钢笔多少钱？")[0])
            self.assertIn("无法核实",answer(s,"能告诉我隔壁摊的价格吗？")[0])
            self.assertEqual(s["shareUrl"],"")
        paper=answer(self.db.get("paper"),"手绘明信片一张多少钱？")[0]
        leaf=answer(self.db.get("leaf"),"手绘明信片一张多少钱？")[0]
        self.assertIn("8 元",paper)
        self.assertIn("12 元",leaf)

    def test_publish_update_restore(self):
        result=self.db.publish(self.payload)
        sid=result["id"]
        self.assertNotIn("token",result)
        result=self.db.checked(sid,1)
        self.assertGreaterEqual(result["elapsedMs"],0)
        self.assertEqual(result,self.db.publish(self.payload))
        self.shop["products"][0]["bundles"][0]["price"]="22"
        data={"id":sid,"revision":1,"shop":self.shop,"confirmed":True}
        after=self.db.publish(data)
        self.assertEqual(after["revision"],2)
        self.assertRaises(Invalid,self.db.publish,data)
        self.assertIn("22 元",answer(self.db.get(sid),"三张多少钱？")[0])
        sample=self.db.get("paper")
        sample["products"][0]["price"]="99"
        self.db.publish(dict(id="paper",revision=1,shop=sample,confirmed=True))
        with contextlib.closing(self.db.connect()) as c,c:
            self.db.seed(c,True)
        reopened=server.Store(self.folder,"",19030,False)
        self.assertEqual(len(reopened.shops()),6)
        self.assertEqual(reopened.get(sid,True),after)
        self.assertEqual(reopened.get("paper")["products"][0]["price"],"8")

    def test_idempotency(self):
        with ThreadPoolExecutor(max_workers=8) as ex:
            values=list(ex.map(lambda _:self.db.publish(self.payload),range(16)))
        self.assertEqual(len({x["id"] for x in values}),1)
        self.assertEqual(len(self.db.shops()),6)

    def test_http_permissions(self):
        http=server.Server((server.LOCAL,0),server.Handler)
        self.db.port=http.server_port
        http.store=self.db
        worker=threading.Thread(target=http.serve_forever,daemon=True)
        worker.start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        def request(url,method="GET",headers=None,data=None):
            c=HTTPConnection("127.0.0.1",http.server_port,timeout=5)
            c.request(method,url,body=data,headers=headers or {})
            r=c.getresponse()
            raw=r.read()
            c.close()
            return r.status,raw
        self.assertEqual(request("/api/health")[0],200)
        self.assertEqual(request("/api/shop/paper")[0],200)
        self.assertEqual(request("/api/shop/bad-code")[0],404)
        self.assertEqual(request("/qr/paper.png")[0],409)
        self.assertEqual(request("/api/shops",headers={"Host":"other.invalid"})[0],403)
        self.assertEqual(request("/api/start","POST",{"Origin":"https://other.invalid","Content-Type":"application/json"},"{}")[0],403)
        self.assertEqual(request("/api/publish","POST",{"Content-Type":"text/plain"},"{}")[0],415)
        self.assertEqual(request("/api/publish","POST",{"Content-Type":"application/json"},"{}")[0],400)
        self.assertEqual(request("/api/start","POST",{"Content-Type":"application/json"},"x"*50000)[0],413)
        self.assertEqual(request("/../runtime/shops.sqlite3")[0],404)
        self.assertEqual(request("/server.py")[0],404)
        self.assertRaises(Invalid,self.db.publish,{**self.payload,"token":"invalid"})
        self.assertRaises(Invalid,self.db.publish,{**self.payload,"confirmed":False})


if __name__=="__main__":
    unittest.main(verbosity=2)

