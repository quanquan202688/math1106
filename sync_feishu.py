import os
import json
import time
import requests

APP_ID = os.environ["FEISHU_APP_ID"]
APP_SECRET = os.environ["FEISHU_APP_SECRET"]
APP_TOKEN = os.environ["FEISHU_APP_TOKEN"]
BLOGGER_TABLE = os.environ["FEISHU_BLOGGER_TABLE_ID"]
WORK_TABLE = os.environ["FEISHU_WORK_TABLE_ID"]
SHOT_TABLE = os.environ["FEISHU_SHOT_TABLE_ID"]

BASE = "https://open.feishu.cn/open-apis"


def get_tenant_token():
    url = f"{BASE}/auth/v3/tenant_access_token/internal"
    resp = requests.post(
        url,
        json={"app_id": APP_ID, "app_secret": APP_SECRET},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 0:
        raise RuntimeError(f"获取 tenant_access_token 失败: {data}")
    return data["tenant_access_token"]


def fetch_all_records(token, table_id):
    records = []
    page_token = None

    while True:
        url = f"{BASE}/bitable/v1/apps/{APP_TOKEN}/tables/{table_id}/records"
        params = {"page_size": 100}
        if page_token:
            params["page_token"] = page_token

        resp = requests.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            timeout=30,
        )
        resp.raise_for_status()
        result = resp.json()

        if result.get("code") != 0:
            raise RuntimeError(
                f"读取多维表格失败 {table_id}: {result}"
            )

        data = result.get("data", {})
        for item in data.get("items", []):
            fields = item.get("fields", {})
            fields["id"] = item.get("record_id", "")
            records.append(fields)

        if not data.get("has_more"):
            break
        page_token = data.get("page_token")
        time.sleep(0.3)

    return records


def normalize_link(value):
    if isinstance(value, dict):
        return value.get("link", "") or value.get("url", "")
    if isinstance(value, list) and value:
        first = value[0]
        if isinstance(first, dict):
            return first.get("link", "") or first.get("url", "")
    return value or ""


def normalize_text(value):
    if isinstance(value, list):
        parts = []
        for item in value:
            if isinstance(item, dict):
                parts.append(
                    item.get("text", "")
                    or item.get("name", "")
                    or ""
                )
            else:
                parts.append(str(item))
        return "".join(parts)
    if isinstance(value, dict):
        return value.get("text", "") or value.get("name", "") or ""
    return value if value is not None else ""


def main():
    token = get_tenant_token()

    bloggers = fetch_all_records(token, BLOGGER_TABLE)
    works = fetch_all_records(token, WORK_TABLE)
    shots = fetch_all_records(token, SHOT_TABLE)

    for item in bloggers:
        item["主页链接"] = normalize_link(item.get("主页链接"))
        item["博主昵称"] = normalize_text(item.get("博主昵称"))
        item["内容方向"] = normalize_text(item.get("内容方向"))
        item["标签"] = normalize_text(item.get("标签"))

    for item in works:
        item["原文链接"] = normalize_link(item.get("原文链接"))
        item["作品标题"] = normalize_text(item.get("作品标题"))
        item["所属博主"] = normalize_text(item.get("所属博主"))
        item["内容主题"] = normalize_text(item.get("内容主题"))
        item["标签"] = normalize_text(item.get("标签"))

    for item in shots:
        item["说明"] = normalize_text(item.get("说明"))
        item["截图"] = item.get("截图", [])

    output = {
        "bloggers": bloggers,
        "works": works,
        "shots": shots,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(
        f"同步完成：博主 {len(bloggers)}，"
        f"作品 {len(works)}，截图 {len(shots)}"
    )


if __name__ == "__main__":
    main()

