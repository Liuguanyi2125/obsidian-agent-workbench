#!/usr/bin/env python3
"""Read-only Baidu Netdisk MCP server."""

from __future__ import annotations

import json
import os
import posixpath
import re
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import requests
from mcp.server.fastmcp import FastMCP

SDK_ROOT = os.environ.get("BAIDU_NETDISK_SDK_ROOT")
if SDK_ROOT:
    sys.path.insert(0, SDK_ROOT)

import openapi_client  # noqa: E402
from openapi_client.api import fileinfo_api, multimediafile_api, userinfo_api  # noqa: E402


ACCESS_TOKEN = os.environ.get("BAIDU_NETDISK_ACCESS_TOKEN", "")
WORKSPACE_ROOT = Path(
    os.environ.get(
        "BAIDU_NETDISK_WORKSPACE_ROOT",
        str(Path(__file__).resolve().parents[2]),
    )
)
DEFAULT_CACHE_DIR = WORKSPACE_ROOT / "outputs" / "baidu-netdisk-cache"
CACHE_DIR = Path(os.environ.get("BAIDU_NETDISK_CACHE_DIR", str(DEFAULT_CACHE_DIR)))
ALLOWED_PREFIX = os.environ.get("BAIDU_NETDISK_ALLOWED_PREFIX", "/")
MAX_DOWNLOAD_BYTES = int(os.environ.get("BAIDU_NETDISK_MAX_DOWNLOAD_BYTES", str(100 * 1024 * 1024)))
DEFAULT_TEXT_BYTES = int(os.environ.get("BAIDU_NETDISK_TEXT_PREVIEW_BYTES", str(512 * 1024)))

mcp = FastMCP("Baidu Netdisk Read Only")


def sanitize_error(value: Any) -> str:
    text = str(value)
    if ACCESS_TOKEN:
        text = text.replace(ACCESS_TOKEN, "***")
    return re.sub(r"(access_token=)[^&\s]+", r"\1***", text)


def to_plain(value: Any) -> Any:
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, dict):
        return {key: to_plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [to_plain(item) for item in value]
    return value


def ok(**kwargs: Any) -> dict[str, Any]:
    return {"status": "success", **kwargs}


def fail(message: Any, **kwargs: Any) -> dict[str, Any]:
    return {"status": "error", "message": sanitize_error(message), **kwargs}


def normalize_remote_path(remote_path: str | None, default: str = "/") -> str:
    path = unquote(str(remote_path or default).strip()) or default
    path = path.replace("\\", "/")
    if not path.startswith("/"):
        path = "/" + path
    normalized = posixpath.normpath(path)
    return "/" if normalized in (".", "//") else normalized


def allowed_prefix() -> str:
    return normalize_remote_path(ALLOWED_PREFIX)


def ensure_allowed(remote_path: str | None) -> str:
    path = normalize_remote_path(remote_path)
    prefix = allowed_prefix()
    if prefix == "/":
        return path
    if path == prefix or path.startswith(prefix.rstrip("/") + "/"):
        return path
    raise ValueError(f"Path is outside BAIDU_NETDISK_ALLOWED_PREFIX: {path}")


def clamp_page(page: int) -> int:
    return max(1, int(page or 1))


def clamp_num(num: int, default: int = 50, maximum: int = 100) -> int:
    value = int(num or default)
    return min(max(value, 1), maximum)


def client() -> openapi_client.ApiClient:
    configuration = openapi_client.Configuration()
    configuration.connection_pool_maxsize = 10
    return openapi_client.ApiClient(configuration)


def check_api_payload(payload: Any) -> dict[str, Any]:
    plain = to_plain(payload)
    if not isinstance(plain, dict):
        return {"value": plain}

    errno = plain.get("errno", plain.get("error_code"))
    if errno not in (None, 0, "0"):
        message = plain.get("errmsg") or plain.get("error_msg") or plain.get("request_id") or errno
        raise RuntimeError(f"Baidu Netdisk API error {errno}: {message}")
    return plain


def normalize_entry(entry: dict[str, Any], include_raw: bool = False) -> dict[str, Any]:
    path = entry.get("path") or entry.get("server_path") or ""
    filename = (
        entry.get("filename")
        or entry.get("server_filename")
        or entry.get("name")
        or (posixpath.basename(path) if path else "")
    )
    fsid = entry.get("fsid", entry.get("fs_id"))
    normalized = {
        "fsid": str(fsid) if fsid is not None else None,
        "path": path,
        "filename": filename,
        "size": entry.get("size"),
        "isdir": entry.get("isdir"),
        "category": entry.get("category"),
        "md5": entry.get("md5"),
        "ctime": entry.get("ctime", entry.get("local_ctime")),
        "mtime": entry.get("mtime", entry.get("local_mtime")),
        "abstract": entry.get("abstract"),
        "content": entry.get("content"),
        "thumbnail": entry.get("thumbnail"),
    }
    if "dlink" in entry:
        normalized["dlink"] = entry["dlink"]
    if include_raw:
        normalized["raw"] = entry
    return {key: value for key, value in normalized.items() if value not in (None, "")}


def normalize_list_payload(payload: dict[str, Any], include_raw: bool = False) -> list[dict[str, Any]]:
    items = payload.get("list", payload.get("info", []))
    if not isinstance(items, list):
        return []
    return [normalize_entry(item, include_raw=include_raw) for item in items if isinstance(item, dict)]


def direct_file_method(method: str, params: dict[str, Any]) -> dict[str, Any]:
    response = requests.get(
        "https://pan.baidu.com/rest/2.0/xpan/file",
        params={
            "method": method,
            "openapi": "xpansdk",
            "access_token": ACCESS_TOKEN,
            **params,
        },
        headers={"Accept": "application/json"},
        timeout=(10, 30),
    )
    if response.status_code >= 400:
        raise RuntimeError(f"Baidu Netdisk API HTTP {response.status_code}: {response.text[:500]}")
    return check_api_payload(response.json())


def parse_fsids(fsids: Any) -> list[str]:
    if isinstance(fsids, str):
        text = fsids.strip()
        if text.startswith("["):
            parsed = json.loads(text)
        else:
            parsed = [item.strip() for item in text.split(",") if item.strip()]
    elif isinstance(fsids, list):
        parsed = fsids
    else:
        parsed = [fsids]

    values = [str(item) for item in parsed if str(item).strip()]
    if not values:
        raise ValueError("fsids cannot be empty")
    if len(values) > 10:
        raise ValueError("Baidu file meta supports at most 10 fsids per call")
    return values


def fileinfo_client(api_client: openapi_client.ApiClient) -> fileinfo_api.FileinfoApi:
    return fileinfo_api.FileinfoApi(api_client)


def multimedia_client(api_client: openapi_client.ApiClient) -> multimediafile_api.MultimediafileApi:
    return multimediafile_api.MultimediafileApi(api_client)


def user_client(api_client: openapi_client.ApiClient) -> userinfo_api.UserinfoApi:
    return userinfo_api.UserinfoApi(api_client)


def get_meta_entries(fsids: Any, include_download_link: bool = False) -> list[dict[str, Any]]:
    values = parse_fsids(fsids)
    with client() as api_client:
        payload = check_api_payload(
            multimedia_client(api_client).xpanmultimediafilemetas(
                access_token=ACCESS_TOKEN,
                fsids=json.dumps(values),
                thumb="1",
                extra="1",
                dlink="1" if include_download_link else "0",
            )
        )
    entries = normalize_list_payload(payload)
    prefix = allowed_prefix()
    if prefix != "/":
        for entry in entries:
            if not entry.get("path"):
                raise ValueError("Cannot enforce BAIDU_NETDISK_ALLOWED_PREFIX because metadata has no path")
            ensure_allowed(entry["path"])
    if not include_download_link:
        for entry in entries:
            entry.pop("dlink", None)
    return entries


def resolve_remote_path(remote_path: str) -> dict[str, Any]:
    path = ensure_allowed(remote_path)
    parent = posixpath.dirname(path) or "/"
    filename = posixpath.basename(path)
    start = 0
    page_size = 100
    while True:
        with client() as api_client:
            payload = check_api_payload(
                fileinfo_client(api_client).xpanfilelist(
                    access_token=ACCESS_TOKEN,
                    dir=parent,
                    start=str(start),
                    limit=page_size,
                    order="name",
                    desc=0,
                    web="1",
                    showempty=0,
                )
            )
        entries = normalize_list_payload(payload)
        for entry in entries:
            if entry.get("path") == path or entry.get("filename") == filename:
                return entry
        if len(entries) < page_size:
            break
        start += page_size
    raise FileNotFoundError(f"Remote path not found: {path}")


def safe_cache_name(fsid: str, filename: str, output_name: str | None = None) -> str:
    base = output_name.strip() if output_name else filename
    base = posixpath.basename(base.replace("\\", "/")) or f"{fsid}.bin"
    base = re.sub(r"[\x00-\x1f/]+", "_", base).strip(". ")
    return f"{fsid}_{base or 'download.bin'}"


def download_internal(
    fsid: str | None = None,
    remote_path: str | None = None,
    output_name: str | None = None,
    max_bytes: int | None = None,
) -> dict[str, Any]:
    if remote_path:
        entry = resolve_remote_path(remote_path)
        fsid = entry.get("fsid")
    if not fsid:
        raise ValueError("Provide fsid or remote_path")

    meta_entries = get_meta_entries([fsid], include_download_link=True)
    if not meta_entries:
        raise FileNotFoundError(f"File metadata not found for fsid: {fsid}")

    meta = meta_entries[0]
    ensure_allowed(meta.get("path", "/"))
    if int(meta.get("isdir", 0) or 0) == 1:
        raise ValueError("Cannot download a directory")

    limit = int(max_bytes or MAX_DOWNLOAD_BYTES)
    size = int(meta.get("size", 0) or 0)
    if size and size > limit:
        raise ValueError(f"File size {size} exceeds max_bytes {limit}")

    dlink = meta.get("dlink")
    if not dlink:
        raise RuntimeError("Baidu Netdisk did not return a download link for this file")

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    local_path = CACHE_DIR / safe_cache_name(str(fsid), meta.get("filename", ""), output_name)
    fd, temp_name = tempfile.mkstemp(prefix=".download-", dir=str(CACHE_DIR))
    os.close(fd)

    downloaded = 0
    try:
        with requests.get(
            dlink,
            params={} if "access_token=" in dlink else {"access_token": ACCESS_TOKEN},
            headers={"User-Agent": "pan.baidu.com", "Accept": "*/*"},
            stream=True,
            timeout=(10, 60),
        ) as response:
            if response.status_code >= 400:
                body = response.text[:500]
                raise RuntimeError(f"Download failed with HTTP {response.status_code}: {body}")
            with open(temp_name, "wb") as file:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if not chunk:
                        continue
                    downloaded += len(chunk)
                    if downloaded > limit:
                        raise ValueError(f"Downloaded bytes exceed max_bytes {limit}")
                    file.write(chunk)
        os.replace(temp_name, local_path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

    return {
        "local_path": str(local_path),
        "bytes": downloaded,
        "remote_path": meta.get("path"),
        "filename": meta.get("filename"),
        "fsid": str(fsid),
    }


def decode_text(data: bytes) -> tuple[str, str]:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), "utf-8-replace"


@mcp.tool()
def list_files(dir: str = "/", page: int = 1, num: int = 50) -> dict[str, Any]:
    """List files in a Baidu Netdisk directory. Read-only."""
    try:
        remote_dir = ensure_allowed(dir)
        page = clamp_page(page)
        num = clamp_num(num)
        start = str((page - 1) * num)
        with client() as api_client:
            payload = check_api_payload(
                fileinfo_client(api_client).xpanfilelist(
                    access_token=ACCESS_TOKEN,
                    dir=remote_dir,
                    start=start,
                    limit=num,
                    order="time",
                    desc=1,
                    web="1",
                    showempty=0,
                )
            )
        return ok(dir=remote_dir, page=page, num=num, list=normalize_list_payload(payload))
    except Exception as exc:
        return fail(exc)


@mcp.tool()
def list_documents(dir: str = "/", page: int = 1, num: int = 50, recursion: bool = False) -> dict[str, Any]:
    """List document files under a Baidu Netdisk directory. Read-only."""
    return _typed_list("doc", dir, page, num, recursion)


@mcp.tool()
def list_images(dir: str = "/", page: int = 1, num: int = 50, recursion: bool = False) -> dict[str, Any]:
    """List image files under a Baidu Netdisk directory. Read-only."""
    return _typed_list("image", dir, page, num, recursion)


@mcp.tool()
def list_videos(dir: str = "/", page: int = 1, num: int = 50, recursion: bool = False) -> dict[str, Any]:
    """List video files under a Baidu Netdisk directory. Read-only."""
    return _typed_list("video", dir, page, num, recursion)


def _typed_list(kind: str, dir: str, page: int, num: int, recursion: bool) -> dict[str, Any]:
    try:
        remote_dir = ensure_allowed(dir)
        page = clamp_page(page)
        num = clamp_num(num)
        if kind == "video":
            payload = direct_file_method(
                "videolist",
                {
                    "parent_path": remote_dir,
                    "recursion": "1" if recursion else "0",
                    "page": page,
                    "num": num,
                    "order": "time",
                    "desc": "1",
                    "web": "1",
                },
            )
            return ok(dir=remote_dir, page=page, num=num, recursion=recursion, list=normalize_list_payload(payload))

        method_name = {
            "doc": "xpanfiledoclist",
            "image": "xpanfileimagelist",
        }[kind]
        with client() as api_client:
            api = fileinfo_client(api_client)
            method = getattr(api, method_name)
            payload = check_api_payload(
                method(
                    access_token=ACCESS_TOKEN,
                    parent_path=remote_dir,
                    recursion="1" if recursion else "0",
                    page=page,
                    num=num,
                    order="time",
                    desc="1",
                    web="1",
                )
            )
        return ok(dir=remote_dir, page=page, num=num, recursion=recursion, list=normalize_list_payload(payload))
    except Exception as exc:
        return fail(exc)


@mcp.tool()
def search_files(key: str, dir: str = "/", page: int = 1, num: int = 50, recursion: bool = True) -> dict[str, Any]:
    """Search Baidu Netdisk files by filename keyword. Read-only."""
    try:
        remote_dir = ensure_allowed(dir)
        if not key.strip():
            raise ValueError("key cannot be empty")
        page = clamp_page(page)
        num = clamp_num(num)
        with client() as api_client:
            payload = check_api_payload(
                fileinfo_client(api_client).xpanfilesearch(
                    access_token=ACCESS_TOKEN,
                    key=key,
                    dir=remote_dir,
                    page=str(page),
                    num=str(num),
                    recursion="1" if recursion else "0",
                    web="1",
                )
            )
        return ok(key=key, dir=remote_dir, page=page, num=num, list=normalize_list_payload(payload))
    except Exception as exc:
        return fail(exc)


@mcp.tool()
def find_file_by_path(remote_path: str) -> dict[str, Any]:
    """Find one Baidu Netdisk file by its absolute path. Read-only."""
    try:
        return ok(file=resolve_remote_path(remote_path))
    except Exception as exc:
        return fail(exc)


@mcp.tool()
def get_file_meta(fsids: str, include_download_link: bool = False) -> dict[str, Any]:
    """Get metadata for up to 10 Baidu Netdisk fsids. Pass comma-separated ids or a JSON array string. Read-only."""
    try:
        return ok(list=get_meta_entries(fsids, include_download_link=include_download_link))
    except Exception as exc:
        return fail(exc)


@mcp.tool()
def download_file_to_cache(
    fsid: str = "",
    remote_path: str = "",
    output_name: str = "",
    max_bytes: int = 0,
) -> dict[str, Any]:
    """Download one Baidu Netdisk file into the local cache directory. Read-only."""
    try:
        result = download_internal(
            fsid=fsid or None,
            remote_path=remote_path or None,
            output_name=output_name or None,
            max_bytes=max_bytes or None,
        )
        return ok(**result)
    except Exception as exc:
        return fail(exc)


@mcp.tool()
def read_text_file(
    fsid: str = "",
    remote_path: str = "",
    max_bytes: int = DEFAULT_TEXT_BYTES,
    max_chars: int = 20000,
) -> dict[str, Any]:
    """Download and return text content from a small text-like Baidu Netdisk file. Read-only."""
    try:
        result = download_internal(
            fsid=fsid or None,
            remote_path=remote_path or None,
            max_bytes=max_bytes,
        )
        data = Path(result["local_path"]).read_bytes()
        text, encoding = decode_text(data)
        truncated = len(text) > max_chars
        return ok(
            **result,
            encoding=encoding,
            truncated=truncated,
            content=text[:max_chars],
        )
    except Exception as exc:
        return fail(exc)


@mcp.tool()
def user_info() -> dict[str, Any]:
    """Get authorized Baidu Netdisk user info. Read-only."""
    try:
        with client() as api_client:
            payload = check_api_payload(user_client(api_client).xpannasuinfo(access_token=ACCESS_TOKEN))
        return ok(user=payload)
    except Exception as exc:
        return fail(exc)


@mcp.tool()
def get_quota() -> dict[str, Any]:
    """Get Baidu Netdisk quota info. Read-only."""
    try:
        with client() as api_client:
            payload = check_api_payload(
                user_client(api_client).apiquota(
                    access_token=ACCESS_TOKEN,
                    checkexpire=1,
                    checkfree=1,
                )
            )
        return ok(quota=payload)
    except Exception as exc:
        return fail(exc)


@mcp.resource("baidu-netdisk-readonly://help")
def help_text() -> str:
    """Return help for the read-only Baidu Netdisk MCP server."""
    return (
        "Read-only Baidu Netdisk tools: list_files, list_documents, list_images, "
        "list_videos, search_files, find_file_by_path, get_file_meta, "
        "download_file_to_cache, read_text_file, user_info, get_quota. "
        "No delete, move, rename, share, upload, or overwrite tools are exposed."
    )


def main() -> None:
    if not ACCESS_TOKEN:
        raise RuntimeError("BAIDU_NETDISK_ACCESS_TOKEN is required")
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
