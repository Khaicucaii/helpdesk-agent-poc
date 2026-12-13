"""Tính năng 2: Hai Tool đọc dữ liệu giả JSON (tra đơn hàng & tra tồn kho)."""

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"


def _load_json(filename: str) -> list[dict]:
    return json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))


def check_order(order_id: str = "", phone: str = "") -> dict:
    """Tra cứu đơn hàng theo mã đơn (order_id) hoặc số điện thoại (phone)."""
    orders = _load_json("orders.json")
    oid = order_id.strip().upper()
    ph = phone.strip()

    if not oid and not ph:
        return {
            "ok": False,
            "error": "Thiếu cả order_id và phone.",
            "hint": "Cần ít nhất mã đơn hàng (VD: KT1001) hoặc số điện thoại khách hàng.",
        }

    matches = [
        o for o in orders
        if (oid and o["order_id"].upper() == oid) or (ph and o["phone"] == ph)
    ]
    if not matches:
        return {
            "ok": False,
            "error": f"Không tìm thấy đơn hàng khớp order_id='{order_id}', phone='{phone}'.",
            "hint": "Kiểm tra lại mã đơn (dạng KT1001) hoặc số điện thoại đặt hàng.",
        }
    return {"ok": True, "orders": matches}


def check_inventory(query: str = "") -> dict:
    """Tra cứu tồn kho và giá bán theo tên sản phẩm hoặc mã SKU."""
    items = _load_json("inventory.json")
    q = query.strip().lower()
    if not q:
        return {"ok": True, "items": items}

    matches = [
        item for item in items
        if q in item["name"].lower() or q in item["sku"].lower()
    ]
    if not matches:
        return {
            "ok": False,
            "error": f"Không tìm thấy sản phẩm khớp '{query}'.",
            "hint": "Các sản phẩm hiện có: " + ", ".join(i["name"] for i in items),
        }
    return {"ok": True, "items": matches}


TOOL_MAP = {
    "check_order": check_order,
    "check_inventory": check_inventory,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "check_order",
            "description": "Tra cứu thông tin và trạng thái đơn hàng từ data/orders.json theo mã đơn (VD: KT1001) hoặc số điện thoại.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Mã đơn hàng, ví dụ KT1001"},
                    "phone": {"type": "string", "description": "Số điện thoại đặt hàng"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_inventory",
            "description": "Kiểm tra số lượng tồn kho và giá bán của sản phẩm trong data/inventory.json theo tên hoặc mã SKU.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Tên sản phẩm hoặc mã SKU, ví dụ 'Sony' hoặc 'Keychron'"},
                },
                "required": ["query"],
            },
        },
    },
]


if __name__ == "__main__":
    print("Test check_order:", check_order(order_id="KT1001"))
    print("Test check_inventory:", check_inventory(query="Sony"))