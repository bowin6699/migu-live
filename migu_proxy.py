#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
咪咕直播中转（单文件版，只用 Python 标准库，不需要 Docker / pip 安装任何东西）

原理：
  原始 m3u 里的地址 gslbserv.itv.cmvideo.cn 会 302 跳到 heidong.cdn.cmvideo.cn，
  但 heidong 这个域名已经被咪咕下线（全网解析到 1.1.1.2 黑洞）。
  本脚本每次播放时现场请求一次 302，把跳转目标里的域名换成还能用的
  cache.ott.fifalive.itv.cmvideo.cn，路径和 AuthInfo 参数原样保留。

用法：
  python3 migu_proxy.py            # 默认 8899 端口
  python3 migu_proxy.py 9000       # 指定端口
  PORT=9000 python3 migu_proxy.py  # 也可以用环境变量

播放器里填：http://这台机器的IP:端口/migu.m3u
"""

import http.client
import os
import re
import sys
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs

# ============ 可改的配置 ============
PORT = int(os.environ.get("PORT") or (sys.argv[1] if len(sys.argv) > 1 else 8899))
SRC_HOST = "gslbserv.itv.cmvideo.cn"          # 出 302 的源站
CDN_HOST = "cache.ott.fifalive.itv.cmvideo.cn"  # 真正能出流的 CDN
STB_ID = "YanG-1989"                          # stbId 参数，一般不用改
TIMEOUT = 12                                  # 上游超时（秒）
# ===================================

BASE = os.path.dirname(os.path.abspath(__file__))


def load_channels():
    """从 Migu-orig.m3u 解析出 [(频道名, 分组, Contentid), ...]"""
    path = os.path.join(BASE, "Migu-orig.m3u")
    if not os.path.exists(path):
        sys.exit("找不到 Migu-orig.m3u，请把它和脚本放在同一个目录")
    out, name, group = [], None, None
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if line.startswith("#EXTINF"):
                name = line.split(",")[-1].strip()
                m = re.search(r'group-title="([^"]*)"', line)
                group = m.group(1) if m else "咪咕"
            elif line.startswith("http") and "Contentid=" in line:
                cid = parse_qs(urlsplit(line).query).get("Contentid", [""])[0]
                if cid:
                    out.append((name or cid, group or "咪咕", cid))
                name, group = None, None
    return out


CHANNELS = load_channels()


def build_playlist(host):
    """host 取自请求头，保证换机器/换 IP 不用改代码"""
    lines = ["#EXTM3U"]
    for name, group, cid in CHANNELS:
        lines.append('#EXTINF:-1 group-title="%s",%s' % (group, name))
        lines.append("http://%s/play/%s.m3u8" % (host, cid))
    return "\n".join(lines) + "\n"


def upstream(path, host, raw_query=""):
    conn = http.client.HTTPConnection(host, 80, timeout=TIMEOUT)
    url = path + (("?" + raw_query) if raw_query else "")
    conn.request("GET", url, headers={"User-Agent": "okhttp/3.12.0", "Host": host})
    return conn, conn.getresponse()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass  # 想排查问题就把这行删掉

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parts = urlsplit(self.path)
        path, q = parts.path, parts.query
        host = self.headers.get("Host") or ("127.0.0.1:%d" % PORT)
        try:
            if path in ("/", "/migu.m3u"):
                return self._send(200, build_playlist(host).encode(),
                                  "application/vnd.apple.mpegurl")

            if not path.startswith("/play/"):
                return self._send(404, b"not found")

            tail = path[len("/play/"):]

            # ---- 播放列表 ----
            if tail.endswith(".m3u8"):
                cid = tail[:-5]
                conn, r = upstream(
                    "/index.m3u8?channel-id=FifastbLive&Contentid=%s&livemode=1&stbId=%s"
                    % (cid, STB_ID), SRC_HOST)
                loc = r.getheader("Location") or ""
                conn.close()
                if not loc:
                    return self._send(502, b"no redirect from source")
                p = urlsplit(loc)
                conn2, r2 = upstream(p.path, CDN_HOST, p.query)
                data = r2.read()
                code = r2.status
                conn2.close()
                return self._send(code, data, "application/vnd.apple.mpegurl")

            # ---- 分片 ----
            cid = tail.split("_")[0]
            conn3, r3 = upstream("/000000001000/%s/%s" % (cid, tail), CDN_HOST, q)
            code = r3.status
            if code != 200:
                data = r3.read()
                conn3.close()
                return self._send(code, data)
            self.send_response(200)
            self.send_header("Content-Type", "video/mp2t")
            self.send_header("Access-Control-Allow-Origin", "*")
            cl = r3.getheader("Content-Length")
            if cl:
                self.send_header("Content-Length", cl)
            else:
                self.send_header("Connection", "close")
            self.end_headers()
            while True:
                chunk = r3.read(256 * 1024)
                if not chunk:
                    break
                self.wfile.write(chunk)
            conn3.close()
        except Exception as e:
            try:
                self._send(500, str(e).encode())
            except Exception:
                pass


if __name__ == "__main__":
    print("%d channels loaded, listening on 0.0.0.0:%d" % (len(CHANNELS), PORT), flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
