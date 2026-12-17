"""
AMap (Gaode) Web Service client — private module (leading `_` = not a route).

Compliance notes
----------------
* Only compliant domestic map providers may be used. This module talks to
  AMap (Gaode) Web Service API exclusively — no overseas tiles, no map
  rendering, POI text/coordinate data only.
* NO usable key is embedded, preset or shipped in this file. The key is read
  from the ``AMAP_API_KEY`` environment variable at call time. When missing,
  an explicit "apply for your own key" hint is returned instead of a credential.
* Every request is made server-side from the Python Agent, so the key never
  reaches the browser / front-end bundle.

Official docs
-------------
* Geocoding:      https://lbs.amap.com/api/webservice/guide/api/georegeo
* POI search:     https://lbs.amap.com/api/webservice/guide/api/search
* POI typecodes:  https://lbs.amap.com/api/webservice/download
  ``060100`` = 购物服务;商场;商场 (includes 060101 购物中心, 060102 普通商场)
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any

# ── Constants ────────────────────────────────────────────────────────────
AMAP_BASE = "https://restapi.amap.com"
MALL_TYPECODE = "060100"          # 商场（含购物中心/普通商场）
SHOP_SEARCH_RADIUS = 300          # metres around each mall for shop matching
MAX_CANDIDATES = 8                 # cap malls inspected, protects API quota
MAX_SHOPS = 4                      # cap required shop keywords
MIN_REQUEST_INTERVAL = 0.22        # ~4.5 QPS global throttle

KEY_APPLY_HINT = (
    "Please apply for your own key at the AMap Open Platform "
    "(https://console.amap.com/dev/key/app) and replace this placeholder. "
    "请到高德开放平台控制台申请「Web 服务」类型的 Key，并配置 AMAP_API_KEY 环境变量。"
)

_ERROR_HINTS = {
    "INVALID_USER_KEY": "Key 无效，请确认复制的是 Web 服务类型 Key 且未过期。",
    "USERKEY_PLAT_NOMATCH": "Key 与服务平台不匹配，必须选「Web 服务」而不是「Web端(JS API)」。",
    "DAILY_QUERY_OVER_LIMIT": "当日调用量已超限，请到高德控制台查看配额或明日再试。",
    "USER_VISIT_LIMIT": "触发 QPS 限流，请稍后重试或降低并发。",
    "USERKEY_NOT_AUTH": "该 Key 未开通搜索/地理编码权限，请到控制台检查。",
    "INVALID_USER_SIGNATURE": "数字签名校验失败；若启用了 sig，请检查签名配置。",
}

_request_lock = threading.Lock()
_last_request_at = 0.0


class AMapError(Exception):
    """User-readable failure from the AMap Web Service layer."""


def _redact(text: str, key: str) -> str:
    """Never let a key value leak through an exception message."""
    if not key:
        return text
    return text.replace(key, "***").replace(urllib.parse.quote(key), "***")


def _api_key() -> str:
    key = (os.getenv("AMAP_API_KEY") or "").strip()
    # Placeholders written as <...> or the apply-for-your-own-key hint are not keys.
    if not key or key.startswith("<") or "apply for" in key.lower() or "请" in key:
        raise AMapError("AMAP_API_KEY 未配置。" + KEY_APPLY_HINT)
    return key


def _get(path: str, **params: Any) -> dict:
    """GET one AMap Web Service endpoint, return decoded JSON dict."""
    global _last_request_at

    key = _api_key()
    query = {"key": key, "output": "JSON"}
    query.update({k: v for k, v in params.items() if v is not None})

    # Global throttle shared by worker threads — stays under typical personal QPS.
    with _request_lock:
        wait = MIN_REQUEST_INTERVAL - (time.monotonic() - _last_request_at)
        if wait > 0:
            time.sleep(wait)
        _last_request_at = time.monotonic()

    url = f"{AMAP_BASE}{path}?{urllib.parse.urlencode(query)}"
    req = urllib.request.Request(url, headers={"User-Agent": "travel-decision-agent/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise AMapError(f"高德接口返回非 JSON 内容：{_redact(str(exc), key)}") from None
    except Exception as exc:
        raise AMapError(
            f"高德接口请求失败 ({type(exc).__name__})：{_redact(str(exc), key)}"
        ) from None

    if str(data.get("status")) != "1":
        info = str(data.get("info") or "UNKNOWN")
        hint = _ERROR_HINTS.get(info, "请到高德开放平台控制台检查 Key 类型与配额。")
        raise AMapError(f"高德接口返回错误 [{info}]：{hint}")
    return data


def _as_list(value: Any) -> list:
    """AMap returns [] for empty fields instead of null — normalise it."""
    return value if isinstance(value, list) else []


def _safe_distance(value: Any) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


# ── Step 1: resolve the user's free-text location ───────────────────────
def resolve_location(place: str) -> dict:
    """Resolve "红莲南路地铁站" style text into a GCJ-02 ``lng,lat`` point.

    Tries POI keyword search first (metro stations / landmarks are POIs,
    not structured addresses), then falls back to geocoding.
    """
    text = (place or "").strip()
    if not text:
        raise AMapError("位置不能为空，请告诉我你在哪里（例如：红莲南路地铁站附近）。")

    data = _get("/v3/place/text", keywords=text, offset=5, page=1, extensions="base")
    for poi in _as_list(data.get("pois")):
        loc = poi.get("location")
        if isinstance(loc, str) and "," in loc:
            return {
                "name": str(poi.get("name") or text),
                "location": loc,
                "address": str(poi.get("address") or ""),
                "source": "POI 关键词搜索",
            }

    geo = _get("/v3/geocode/geo", address=text)
    for item in _as_list(geo.get("geocodes")):
        loc = item.get("location")
        if isinstance(loc, str) and "," in loc:
            province = item.get("province")
            city = item.get("city")
            district = item.get("district")
            parts = [p for p in (province, city, district) if isinstance(p, str) and p]
            return {
                "name": text,
                "location": loc,
                "address": "".join(parts) + str(item.get("street") or ""),
                "source": "地理编码",
            }

    raise AMapError(f"没能定位「{text}」。请换用更完整的地址或知名地标（例如：红莲南路地铁站）。")


# ── Step 2: nearby malls ────────────────────────────────────────────────
def nearby_malls(location: str, radius: int = 5000, limit: int = MAX_CANDIDATES) -> list[dict]:
    """``/v3/place/around`` with typecode 060100; returns distance-sorted malls."""
    radius = max(100, min(int(radius), 50000))
    data = _get(
        "/v3/place/around",
        location=location,
        types=MALL_TYPECODE,
        radius=radius,
        sortrule="distance",
        offset=25,          # docs strongly recommend <= 25 per page
        page=1,
        extensions="base",
    )
    malls: list[dict] = []
    for poi in _as_list(data.get("pois")):
        loc = poi.get("location")
        if not isinstance(loc, str) or "," not in loc:
            continue
        malls.append({
            "name": str(poi.get("name") or "未知商场"),
            "address": str(poi.get("address") or ""),
            "location": loc,
            "distance_m": _safe_distance(poi.get("distance")),
            "type": str(poi.get("type") or ""),
            "id": str(poi.get("id") or ""),
        })
    malls.sort(key=lambda m: m["distance_m"] if m["distance_m"] is not None else 10**9)
    return malls[:max(1, min(int(limit), MAX_CANDIDATES))]


# ── Step 3: does this mall contain a given shop? ─────────────────────────
def _find_shop(mall: dict, keyword: str) -> dict | None:
    """Search a small radius around one mall for one shop keyword."""
    try:
        data = _get(
            "/v3/place/around",
            location=mall["location"],
            keywords=keyword,
            radius=SHOP_SEARCH_RADIUS,
            sortrule="distance",
            offset=10,
            page=1,
            extensions="all",
        )
    except AMapError:
        return None

    needle = keyword.lower()
    for poi in _as_list(data.get("pois")):
        name = str(poi.get("name") or "")
        # AMap keyword matching is fuzzy — require the brand in the POI name.
        if needle not in name.lower():
            continue
        floor = poi.get("truefloor") or poi.get("floor")
        return {
            "shop": keyword,
            "poi_name": name,
            "address": str(poi.get("address") or ""),
            "floor": str(floor) if isinstance(floor, str) and floor else "",
            "distance_from_mall_m": _safe_distance(poi.get("distance")),
        }
    return None


def match_shops(malls: list[dict], keywords: list[str]) -> list[dict]:
    """Attach ``matched_shops`` / ``missing_shops`` to every mall, concurrently."""
    jobs = [(mall, kw) for mall in malls for kw in keywords]
    if not jobs:
        return malls

    results: dict[tuple[str, str], dict | None] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            (mall["location"], kw): pool.submit(_find_shop, mall, kw)
            for mall, kw in jobs
        }
        for index, future in futures.items():
            try:
                results[index] = future.result()
            except Exception:
                results[index] = None

    for mall in malls:
        matched, missing = [], []
        for kw in keywords:
            hit = results.get((mall["location"], kw))
            if hit:
                matched.append(hit)
            else:
                missing.append(kw)
        mall["matched_shops"] = matched
        mall["missing_shops"] = missing
        mall["match_count"] = len(matched)
    return malls


# ── Step 4: orchestrate + rank ──────────────────────────────────────────
def recommend(location_text: str, required_shops: list[str], radius: int = 5000) -> dict:
    """Full pipeline: resolve → malls → shop matching → ranked recommendation."""
    keywords = [k.strip() for k in required_shops if k and k.strip()][:MAX_SHOPS]
    origin = resolve_location(location_text)
    malls = nearby_malls(origin["location"], radius=radius)
    if not malls:
        return {
            "origin": origin,
            "search_radius_m": radius,
            "required_shops": keywords,
            "candidate_count": 0,
            "full_matches": [],
            "partial_matches": [],
            "note": "该半径内没有检索到商场 POI，可尝试增大 radius。",
        }

    match_shops(malls, keywords)
    full = [m for m in malls if keywords and not m["missing_shops"]]
    partial = [m for m in malls if m not in full]
    key = lambda m: (m["match_count"] * -1, m["distance_m"] if m["distance_m"] is not None else 10**9)
    full.sort(key=lambda m: m["distance_m"] if m["distance_m"] is not None else 10**9)
    partial.sort(key=key)

    return {
        "origin": origin,
        "search_radius_m": radius,
        "required_shops": keywords,
        "candidate_count": len(malls),
        "full_matches": full,
        "partial_matches": partial,
        "note": (
            "距离为高德 POI 直线距离（米），非步行/驾车路线距离；"
            "店铺命中基于商场中心点 300 米内的 POI 关键词检索，存在漏检可能，请到店前二次确认。"
        ),
        "data_source": "高德地图 Web 服务 API（POI 搜索 / 地理编码）",
    }
