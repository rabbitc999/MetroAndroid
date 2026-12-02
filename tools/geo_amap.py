# -*- coding: utf-8 -*-
"""高德地理编码批量查询（带本地缓存）。

用法（作为模块导入）:
    from geo_amap import geocode
    lon, lat = geocode("北京", "香山")   # 返回 (lon, lat) 或 None

缓存写入 tools/out/geo_cache.json，key 为 f"{city}|{keyword}"。
未命中缓存时依次尝试:
  1. types=150500（地铁站）
  2. 无类型过滤
  3. keyword + "站"
"""
import json
import os
import time
import urllib.parse
import urllib.request

KEY = "e9116d60f87787a53d66b9a79afecf4a"

_HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_PATH = os.path.join(_HERE, "out", "geo_cache.json")
_CACHE = None
_LAST_REQ = 0.0


def _cache():
    global _CACHE
    if _CACHE is None:
        if os.path.exists(CACHE_PATH):
            with open(CACHE_PATH, encoding="utf-8") as f:
                _CACHE = json.load(f)
        else:
            _CACHE = {}
    return _CACHE


def _save():
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(_CACHE, f, ensure_ascii=False, indent=1)


def _request(params):
    global _LAST_REQ
    # 免费个人 key QPS 限制，简单限流
    wait = 0.35 - (time.time() - _LAST_REQ)
    if wait > 0:
        time.sleep(wait)
    _LAST_REQ = time.time()
    url = "https://restapi.amap.com/v3/place/text?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "MetroAndroid-data/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _pick(pois):
    if not pois:
        return None
    p = pois[0]
    loc = p.get("location", "")
    if "," not in loc:
        return None
    lon_s, lat_s = loc.split(",")
    return (float(lon_s), float(lat_s), p.get("name", ""), p.get("address", ""))


def _pick_tram(pois):
    """从候选中挑出名称带「有轨电车站」的 POI（有轨电车站点专属）。"""
    for p in pois:
        if "有轨电车站" in p.get("name", ""):
            return _pick([p])
    return None


def _query(city, keyword, types=None, offset=5, tram=False):
    params = {
        "key": KEY,
        "keywords": keyword,
        "city": city,
        "citylimit": "true",
        "offset": offset,
        "page": 1,
    }
    if types:
        params["types"] = types
    data = _request(params)
    if data.get("status") != "1":
        raise RuntimeError(f"amap error: {data.get('info')} ({keyword})")
    pois = data.get("pois") or []
    if tram:
        return _pick_tram(pois)
    return _pick(pois)


def geocode(city, keyword, use_cache=True):
    """返回 (lon, lat, poi_name, address) 或 None。"""
    ck = f"{city}|{keyword}"
    cache = _cache()
    if use_cache and ck in cache:
        v = cache[ck]
        return tuple(v) if v is not None else None

    result = None
    # 顺序：有轨电车站 POI 优先（部分道路 POI 被高德误归类为地铁站类型，
    # 必须先试电车 POI，否则会命中同名道路/商圈）。
    for attempt in ("tram_exact", "tram", "metro", "any", "suffixed"):
        try:
            if attempt == "tram_exact":
                result = _query(city, keyword + "(有轨电车站)")
            elif attempt == "tram":
                result = _query(city, keyword, offset=25, tram=True)
            elif attempt == "metro":
                result = _query(city, keyword, types="150500")
            elif attempt == "any":
                result = _query(city, keyword)
            else:
                result = _query(city, keyword + "站", types="150500")
        except RuntimeError as e:
            print(f"  [warn] {ck}: {e}")
            result = None
        if result:
            break
    cache[ck] = list(result) if result else None
    if use_cache:
        _save()
    if not result:
        print(f"  [miss] {ck}")
    return result


def geocode_all(city, keywords):
    """批量查询，返回 {keyword: (lon, lat) | None}。"""
    out = {}
    for kw in keywords:
        r = geocode(city, kw)
        out[kw] = (r[0], r[1]) if r else None
    return out


if __name__ == "__main__":
    import sys

    city = sys.argv[1]
    for kw in sys.argv[2:]:
        r = geocode(city, kw)
        print(kw, "->", r)
