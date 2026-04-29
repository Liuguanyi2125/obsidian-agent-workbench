#!/usr/bin/env python3
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
DEFAULT_MID = 2422514
_MIXIN_CACHE: Dict[str, Any] = {"key": None, "expires_at": 0.0}


def safe_filename(text: str, max_len: int = 90) -> str:
    text = re.sub(r'[\\/:*?"<>|]+', "_", text)
    text = re.sub(r"\s+", " ", text).strip()
    return (text[:max_len] or "untitled").rstrip(". ")


def get_json(
    url: str,
    referer: str = "https://www.bilibili.com/",
    origin: str = "https://space.bilibili.com",
    timeout: int = 30,
    retries: int = 3,
) -> Dict[str, Any]:
    last_error: Optional[Exception] = None
    for attempt in range(retries):
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": UA,
                "Referer": referer,
                "Origin": origin,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except Exception as exc:  # pragma: no cover - network retry path
            last_error = exc
            if attempt == retries - 1:
                raise
            time.sleep(1.0 + attempt)
    if last_error is not None:
        raise last_error
    raise RuntimeError(f"Failed to fetch JSON from {url}")


def mixin_key() -> str:
    now = time.time()
    if _MIXIN_CACHE["key"] and now < _MIXIN_CACHE["expires_at"]:
        return _MIXIN_CACHE["key"]
    data = get_json("https://api.bilibili.com/x/web-interface/nav")
    wbi_img = data["data"]["wbi_img"]
    raw = (
        wbi_img["img_url"].rsplit("/", 1)[-1].split(".")[0]
        + wbi_img["sub_url"].rsplit("/", 1)[-1].split(".")[0]
    )
    key = "".join(raw[index] for index in TAB)[:32]
    _MIXIN_CACHE["key"] = key
    _MIXIN_CACHE["expires_at"] = now + 600
    return key


def signed_query(params: Dict[str, Any]) -> str:
    filtered = {key: str(value) for key, value in params.items() if value is not None}
    filtered["wts"] = str(int(time.time()))
    filtered = {key: re.sub(r"[!'()*]", "", value) for key, value in filtered.items()}
    query = urllib.parse.urlencode(sorted(filtered.items()))
    filtered["w_rid"] = hashlib.md5((query + mixin_key()).encode()).hexdigest()
    return urllib.parse.urlencode(sorted(filtered.items()))


def wbi_api(
    endpoint: str,
    params: Dict[str, Any],
    *,
    referer: str,
    origin: str = "https://space.bilibili.com",
) -> Dict[str, Any]:
    url = endpoint + "?" + signed_query(params)
    payload = get_json(url, referer=referer, origin=origin)
    if payload.get("code") != 0:
        raise RuntimeError(f"{endpoint} failed: {payload}")
    return payload["data"]


def fetch_all_seasons(mid: int = DEFAULT_MID) -> List[Dict[str, Any]]:
    page = 1
    seasons: List[Dict[str, Any]] = []
    while True:
        data = wbi_api(
            "https://api.bilibili.com/x/polymer/web-space/seasons_series_list",
            {
                "mid": mid,
                "page_num": page,
                "page_size": 20,
                "web_location": "333.999",
            },
            referer=f"https://space.bilibili.com/{mid}/lists",
        )
        batch = ((data.get("items_lists") or {}).get("seasons_list")) or []
        seasons.extend(batch)
        total = (data.get("page") or {}).get("total")
        if total is not None and len(seasons) >= total:
            break
        if not batch:
            break
        page += 1
    return seasons


def find_season_meta(mid: int, season_id: int) -> Dict[str, Any]:
    for season in fetch_all_seasons(mid):
        meta = season["meta"]
        if int(meta["season_id"]) == int(season_id):
            return meta
    raise KeyError(f"Season {season_id} not found for mid {mid}")


def fetch_season_archives(mid: int, season_id: int) -> List[Dict[str, Any]]:
    page = 1
    archives: List[Dict[str, Any]] = []
    while True:
        data = wbi_api(
            "https://api.bilibili.com/x/polymer/web-space/seasons_archives_list",
            {
                "mid": mid,
                "season_id": season_id,
                "sort_reverse": "false",
                "page_num": page,
                "page_size": 30,
                "web_location": "333.999",
            },
            referer=f"https://space.bilibili.com/{mid}/lists/{season_id}",
        )
        batch = data.get("archives") or data.get("items") or []
        archives.extend(batch)
        total = (data.get("page") or {}).get("total")
        if total is not None and len(archives) >= total:
            break
        if not batch:
            break
        page += 1
    return archives


def build_collection_payload(mid: int, season_meta: Dict[str, Any]) -> Dict[str, Any]:
    season_id = int(season_meta["season_id"])
    archives = fetch_season_archives(mid, season_id)
    videos = []
    for index, archive in enumerate(archives, start=1):
        bvid = archive.get("bvid")
        videos.append(
            {
                "index": index,
                "aid": archive.get("aid"),
                "bvid": bvid,
                "title": archive.get("title"),
                "duration": archive.get("duration"),
                "url": f"https://www.bilibili.com/video/{bvid}/" if bvid else None,
            }
        )
    return {
        "mid": mid,
        "season_id": season_id,
        "collection": season_meta,
        "videos": videos,
    }


def collection_dir_name(season_meta: Dict[str, Any]) -> str:
    title = season_meta.get("title") or season_meta.get("name") or f"season-{season_meta['season_id']}"
    return f"{season_meta['season_id']}-{safe_filename(title, max_len=80)}"


def video_basename(index: int, bvid: str, title: str) -> str:
    return f"{index:02d}-{bvid}-{safe_filename(title)}"


def fetch_view(bvid: str) -> Dict[str, Any]:
    data = get_json(
        "https://api.bilibili.com/x/web-interface/view?bvid=" + urllib.parse.quote(bvid),
        referer=f"https://www.bilibili.com/video/{bvid}/",
        origin="https://www.bilibili.com",
    )
    if data.get("code") != 0:
        raise RuntimeError(f"view failed for {bvid}: {data}")
    return data["data"]


def fetch_anon_playurl(bvid: str, cid: int) -> Dict[str, Any]:
    query = signed_query(
        {
            "bvid": bvid,
            "cid": cid,
            "qn": 80,
            "fnval": 4048,
            "fnver": 0,
            "fourk": 1,
        }
    )
    data = get_json(
        "https://api.bilibili.com/x/player/wbi/playurl?" + query,
        referer=f"https://www.bilibili.com/video/{bvid}/",
        origin="https://www.bilibili.com",
    )
    if data.get("code") != 0:
        raise RuntimeError(f"playurl failed for {bvid}: {data}")
    return data["data"]


def best_video_stream(videos: List[Dict[str, Any]]) -> Dict[str, Any]:
    return max(
        videos,
        key=lambda item: (
            item.get("height") or 0,
            item.get("width") or 0,
            item.get("bandwidth") or 0,
        ),
    )


def best_audio_stream(audios: List[Dict[str, Any]]) -> Dict[str, Any]:
    return max(
        audios,
        key=lambda item: (
            item.get("bandwidth") or 0,
            item.get("id") or 0,
        ),
    )
