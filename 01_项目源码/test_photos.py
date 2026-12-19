"""Run with python -B -m unittest -v test_photos. Uses a temporary DB and loopback port."""
import base64
import hashlib
import json
import tempfile
import threading
import unittest
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path

import server
from market import Invalid
from photos import PREFIX, MAX_ENCODED


# One grey pixel, baseline JPEG. No imaging library needed for tests.
TABLE = b"\x01" + bytes(16)
JPEG = (b"\xff\xd8\xff\xdb\x00\x43\x00" + b"\x01"*64
        + b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00"
        + b"\xff\xc4\x00\x26\x00" + TABLE + b"\x10" + TABLE
        + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x3f\xff\xd9")


def uri(jpeg):
    return PREFIX + base64.b64encode(jpeg).decode()


class PhotoTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        self.db = server.Store(self.folder, "", 0, False)
        self.shop = self.db.get("paper")
        self.product = self.shop["products"][0]
        self.product["photo"] = uri(JPEG)
        self.shop["products"][1]["illustration"] = "tea"
        self.edit = dict(id="paper", revision=1, confirmed=True, shop=self.shop)
        self.digest = hashlib.sha256(JPEG).hexdigest()

    def test_publish_replace_and_revert(self):
        first = self.db.publish(self.edit)
        self.assertEqual(first["products"][0]["photo"], self.digest)
        self.assertEqual(first["products"][1]["illustration"], "tea")
        self.assertNotIn(PREFIX, json.dumps(self.db.shops()))
        reopened = server.Store(self.folder, "", 0, False)
        self.assertEqual(reopened.photo("paper", self.digest), JPEG)
        first["products"][0]["price"] = "11"
        self.db.publish(dict(self.edit, revision=2, shop=first))
        self.assertEqual(self.db.photo("paper", self.digest), JPEG)
        replacement = JPEG.replace(b"\x01"*64, b"\x02"*64)
        self.product["photo"] = uri(replacement)
        self.assertRaises(Invalid, self.db.publish, self.edit)  # stale revision
        self.assertEqual(self.db.photo("paper", self.digest), JPEG)
        updated = self.db.publish(dict(self.edit, revision=3))
        new_id = updated["products"][0]["photo"]
        self.assertIsNone(self.db.photo("paper", self.digest))
        self.assertEqual(self.db.photo("paper", new_id), replacement)
        self.product["photo"] = ""
        reverted = self.db.publish(dict(self.edit, revision=4))
        self.assertNotIn("photo", reverted["products"][0])
        self.assertIsNone(self.db.photo("paper", new_id))

    def test_shop_isolation_retry_and_reset(self):
        self.db.publish(self.edit)
        other = self.db.get("leaf")
        self.assertIsNone(self.db.photo("leaf", self.digest))
        other["products"][0]["photo"] = self.digest
        self.assertRaises(Invalid, self.db.publish, dict(self.edit, id="leaf", shop=other))
        self.assertEqual(self.db.get("leaf")["revision"], 1)
        new = dict(token=self.db.start()["token"], confirmed=True, shop=self.shop)
        first = self.db.publish(new)
        self.assertEqual(self.db.publish(new), first)
        with closing(self.db.connect()) as db, db:
            self.db.seed(db, True)
        self.assertIsNone(self.db.photo("paper", self.digest))
        self.assertEqual(self.db.photo(first["id"], self.digest), JPEG)

    def test_invalid_images_do_not_replace_published_data(self):
        self.db.publish(self.edit)
        self.edit["revision"] = 2
        wide = JPEG.replace(b"\x08\x00\x01\x00\x01", b"\x08\x00\x01\x05\x01")
        for photo in [None, [], "file:///photo.jpg", "data:image/svg+xml,abc", PREFIX+"!",
                      uri(b"\xff\xd8\xff\xd9"), uri(JPEG[:-3]), uri(wide),
                      PREFIX+"A"*(MAX_ENCODED+4), "a"*64]:
            self.product["photo"] = photo
            self.assertRaises(Invalid, self.db.publish, self.edit)
        self.product.update(photo="", illustration="unknown")
        self.assertRaises(Invalid, self.db.publish, self.edit)
        self.assertEqual(self.db.get("paper")["revision"], 2)
        self.assertEqual(self.db.photo("paper", self.digest), JPEG)

    def test_http_images_and_request_limits(self):
        http = server.Server((server.LOCAL, 0), server.Handler)
        self.db.port = http.server_port
        http.store = self.db
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)

        def request(url, body=None, status=200):
            with closing(HTTPConnection(server.LOCAL, http.server_port, timeout=5)) as conn:
                conn.request("POST" if body else "GET", url, body, {"Content-Type":"application/json"})
                response = conn.getresponse()
                raw = response.read()
                self.assertEqual(response.status, status, raw[:200])
                if response.headers.get_content_type() == "image/jpeg":
                    return raw
                return json.loads(raw)

        self.assertTrue(request("/api/shops")["imageSupport"])
        request("/api/shop/paper/ask", b"x"*50000, 413)
        # Exercise a seven-digit publish request using padded JPEG application segments.
        jpeg = JPEG[:2] + (b"\xff\xe2\xfe\x02"+bytes(65024))*6 + JPEG[2:]
        self.shop["products"] = [dict(self.product, name=f"商品{i}", photo=uri(jpeg)) for i in range(12)]
        body = json.dumps(self.edit).encode()
        self.assertGreater(len(body), 6000000)
        result = request("/api/publish", body)
        digest = result["products"][0]["photo"]
        self.assertEqual(request(f"/api/shop/paper/photo/{digest}.jpg"), jpeg)
        request(f"/api/shop/leaf/photo/{digest}.jpg", status=404)
        reply = request("/api/shop/paper/ask", b'{"question":"?"}')
        self.assertNotIn(PREFIX, json.dumps(reply))


if __name__ == "__main__":
    unittest.main()
