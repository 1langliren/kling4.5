#!/usr/bin/env python3
"""跨平台素材采集可达性探测（合规版）

只做匿名 GET/HEAD，不做签名伪造、不绕登录/验证码/风控。
内建限速（同主机最小间隔 1.5s）、有限重试、失败分类、JSON+控制台双输出。

用法:
    python3 probe_platforms.py                 # 全量探测
    python3 probe_platforms.py --only bilibili # 只测某平台
    python3 probe_platforms.py --json out.json # 落盘结果
环境:
    出网依赖 HTTP(S)_PROXY（本环境为 127.0.0.1:18080），不设 --noproxy。
"""

import argparse
import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# 同一主机两次请求的最小间隔（秒），控制频率，避免触发风控
MIN_INTERVAL = 1.5
_last_hit = {}


def _throttle(host):
    now = time.time()
    wait = MIN_INTERVAL - (now - _last_hit.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    _last_hit[host] = time.time()


def dns_probe(host, timeout=5):
    """返回解析结果与耗时；失败也返回结构化信息。"""
    t0 = time.time()
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
        ips = sorted({i[4][0] for i in infos})
        return {"ok": True, "ms": round((time.time() - t0) * 1000, 1), "ips": ips[:8]}
    except Exception as e:
        return {"ok": False, "ms": round((time.time() - t0) * 1000, 1),
                "error": f"{type(e).__name__}: {e}"}


def tls_probe(host, port=443, timeout=8):
    """直连 TLS 握手（不经代理），用于判断本机直连能力。"""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    t0 = time.time()
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.settimeout(timeout)
            with ctx.wrap_socket(s, server_hostname=host) as ss:
                cert = ss.getpeercert() or {}
                subj = dict(x[0] for x in cert.get("subject", ()))
                iss = dict(x[0] for x in cert.get("issuer", ()))
                return {"ok": True, "ms": round((time.time() - t0) * 1000, 1),
                        "tls": ss.version(), "subject": subj.get("commonName"),
                        "issuer": iss.get("organizationName") or iss.get("commonName")}
    except Exception as e:
        return {"ok": False, "ms": round((time.time() - t0) * 1000, 1),
                "error": f"{type(e).__name__}: {e}"}


KEY_HEADERS = ("server", "content-type", "content-length", "location",
               "x-sec-request-id", "x-bili-metadata-ip-region",
               "cf-ray", "retry-after", "www-authenticate")


def http_probe(url, headers=None, timeout=20, retries=1):
    """匿名 GET，返回状态码、关键响应头、耗时与响应体摘要。"""
    host = urllib.parse.urlsplit(url).hostname
    _throttle(host)
    h = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"}
    h.update(headers or {})
    last = None
    for attempt in range(retries + 1):
        t0 = time.time()
        try:
            req = urllib.request.Request(url, headers=h, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read(1024)
                return {
                    "ok": True, "status": r.status,
                    "ms": round((time.time() - t0) * 1000, 1),
                    "headers": {k: v for k, v in r.headers.items()
                                if k.lower() in KEY_HEADERS},
                    "body_head": body.decode("utf-8", "replace")[:300],
                }
        except urllib.error.HTTPError as e:  # 有响应但状态码非 2xx，属有效证据
            body = b""
            try:
                body = e.read(1024)
            except Exception:
                pass
            return {
                "ok": True, "status": e.code,
                "ms": round((time.time() - t0) * 1000, 1),
                "headers": {k: v for k, v in (e.headers or {}).items()
                            if k.lower() in KEY_HEADERS},
                "body_head": body.decode("utf-8", "replace")[:300],
            }
        except Exception as e:
            last = {"ok": False, "ms": round((time.time() - t0) * 1000, 1),
                    "error": f"{type(e).__name__}: {e}"}
            if attempt < retries:
                time.sleep(1.0 * (attempt + 1))
    return last


# ---------------------------------------------------------------- 失败归因
def classify(res):
    """把探测结果归到：凭据缺失 / 网络不可达 / 平台策略限制 / 正常"""
    if res.get("ok") and res.get("status"):
        s = res["status"]
        if s in (401, 403):
            body = (res.get("body_head") or "").lower()
            if "argus" in body or "blocked by" in body:
                return "平台策略限制(风控)"
            if "api key" in body or res.get("headers", {}).get("www-authenticate"):
                return "凭据缺失"
            return "平台策略限制(HTTP %d)" % s
        if s == 400 and "api key" in (res.get("body_head") or "").lower():
            return "凭据缺失"
        if s == 412:
            return "平台策略限制(412)"
        if s == 429:
            return "平台策略限制(限流)"
        if 200 <= s < 400:
            return "正常"
        return "待核实(HTTP %d)" % s
    err = (res.get("error") or "")
    low = err.lower()
    if ("unexpected eof" in low or "eof occurred" in low
            or "connection reset" in low or "tls" in low):
        return "网络不可达(TLS/SNI 阻断)"
    if "connection refused" in low:
        return "服务未启动"
    if "timed out" in err or "timeout" in err.lower():
        return "网络不可达(超时)"
    if "unreachable" in err or "refused" in err:
        return "网络不可达(链路)"
    return "待核实"


# ---------------------------------------------------------------- 目标清单
def build_targets():
    return [
        # --- B 站 ---
        ("bilibili", "B站 匿名设备指纹", "https://api.bilibili.com/x/frontend/finger/spi", {}),
        ("bilibili", "B站 导航(未登录)", "https://api.bilibili.com/x/web-interface/nav", {}),
        ("bilibili", "B站 热门列表", "https://api.bilibili.com/x/web-interface/popular?ps=1&pn=1", {}),
        ("bilibili", "B站 稿件详情", "https://api.bilibili.com/x/web-interface/view?bvid=BV1GJ411x7h7",
         {"Referer": "https://www.bilibili.com/"}),
        ("bilibili", "B站 视频页(HTML)", "https://www.bilibili.com/video/BV1GJ411x7h7/",
         {"Referer": "https://www.bilibili.com/"}),

        # --- YouTube ---
        ("youtube", "YouTube 首页", "https://www.youtube.com/", {}),
        ("youtube", "YouTube 数据 API 域", "https://www.googleapis.com/discovery/v1/apis", {}),
        ("youtube", "gstatic 对照", "https://www.gstatic.com/generate_204", {}),

        # --- Internet Archive ---
        ("archive", "IA 检索", "https://archive.org/advancedsearch.php?q=collection%3Aopensource_movies&fl%5B%5D=identifier&rows=1&output=json", {}),
        ("archive", "IA 元数据", "https://archive.org/metadata/nasa", {}),

        # --- Wikimedia ---
        ("wikimedia", "Commons API", "https://commons.wikimedia.org/w/api.php?action=query&meta=siteinfo&format=json", {}),
        ("wikimedia", "api.wikimedia.org", "https://api.wikimedia.org/core/v1/commons/search/page?q=cat&limit=1", {}),

        # --- LibTV ---
        ("libtv", "LibTV robots", "https://www.libtv.com/robots.txt", {}),
        ("libtv", "LibTV api 根", "https://api.liblib.tv/", {}),

        # --- Pexels / Pixabay ---
        ("pexels", "Pexels API 无 key", "https://api.pexels.com/v1/search?query=cat&per_page=1", {}),
        ("pexels", "Pexels 图片 CDN", "https://images.pexels.com/photos/45201/kitty-cat-kitten-pet-45201.jpeg?auto=compress&w=200", {}),
        ("pixabay", "Pixabay API 无 key", "https://pixabay.com/api/?q=cat&image_type=photo&per_page=3", {}),
        ("pixabay", "Pixabay 图片 CDN", "https://cdn.pixabay.com/photo/", {}),

        # --- 抖音 ---
        ("douyin", "抖音 首页", "https://www.douyin.com/", {}),
        ("douyin", "抖音 详情接口(未签名)", "https://www.douyin.com/aweme/v1/web/aweme/detail/?aweme_id=7000000000000000000",
         {"Referer": "https://www.douyin.com/"}),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="只测指定平台，逗号分隔")
    ap.add_argument("--json", help="结果写入 JSON 文件")
    ap.add_argument("--no-tls", action="store_true", help="跳过直连 TLS 探测(慢)")
    args = ap.parse_args()

    only = set(args.only.split(",")) if args.only else None
    targets = [t for t in build_targets() if not only or t[0] in only]

    ts = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S%z")
    print(f"# 探测时间 {ts}")
    print(f"# 代理 {os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy') or '(直连)'}")
    print(f"# 限速 同主机 {MIN_INTERVAL}s/次\n")

    rows, hosts_seen = [], {}
    # B 站：先取匿名设备指纹(buvid3/buvid4)，后续 API 请求带上，用于区分
    # 「缺匿名指纹导致的 412」与「IP 信誉导致的 412」。不涉及任何签名伪造。
    bili_cookie = None
    if not only or "bilibili" in only:
        r = http_probe("https://api.bilibili.com/x/frontend/finger/spi")
        try:
            d = json.loads(r.get("body_head") or "{}")["data"]
            bili_cookie = f"buvid3={d['b_3']}; buvid4={d['b_4']}"
            print(f"[BILI] 匿名 buvid 获取成功 (buvid3={d['b_3'][:18]}...)")
        except Exception:
            print("[BILI] 匿名 buvid 获取失败，相关 API 可能返回 412")

    for platform, label, url, hdr in targets:
        host = urllib.parse.urlsplit(url).hostname
        if host not in hosts_seen:
            hosts_seen[host] = dns_probe(host)
            d = hosts_seen[host]
            print(f"[DNS] {host:33s} {'OK ' if d['ok'] else 'FAIL'} {d['ms']:>7.1f}ms "
                  f"{d.get('ips') or d.get('error')}")
            if not args.no_tls:
                t = tls_probe(host)
                print(f"[TLS] {host:33s} {'OK ' if t['ok'] else 'FAIL'} {t['ms']:>7.1f}ms "
                      f"{t.get('error') or (t.get('issuer'), t.get('tls'))}")
        hdr = dict(hdr)
        if bili_cookie and host == "api.bilibili.com" and "finger/spi" not in url:
            hdr.setdefault("Cookie", bili_cookie)
            hdr.setdefault("Referer", "https://www.bilibili.com/")
        r = http_probe(url, hdr)
        cause = classify(r)
        rows.append({"platform": platform, "label": label, "url": url,
                     "status": r.get("status"), "ms": r.get("ms"),
                     "cause": cause, "headers": r.get("headers"),
                     "body_head": r.get("body_head"), "error": r.get("error")})
        st = r.get("status") or "---"
        print(f"[HTTP] {label:28s} {str(st):>4s} {r.get('ms', 0):>7.1f}ms -> {cause}")

    print("\n## 汇总")
    for c in sorted({r["cause"] for r in rows}):
        print(f"  {c}: {[r['label'] for r in rows if r['cause'] == c]}")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"probed_at": ts, "proxy": os.environ.get("HTTPS_PROXY"),
                       "dns": hosts_seen, "results": rows},
                      f, ensure_ascii=False, indent=2)
        print(f"\n已写入 {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
