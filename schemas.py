"""Tính năng 1: Định nghĩa schema Pydantic và phân loại ý định khách hàng."""

import json
import os
from typing import Literal
from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError

BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api-fit.hcmus.edu.vn/v1")
MODEL = os.getenv("MODEL_NAME", "Qwen-27B")


class IntentResult(BaseModel):
    intent: Literal[
        "check_order",
        "check_inventory",
        "refund_return",
        "create_ticket",
        "general_inquiry",
    ] = Field(description="Loại yêu cầu chính của khách hàng")
    order_id: str | None = Field(
        default=None,
        description="Mã đơn hàng nếu khách có nhắc tới (VD: KT1001), thiếu thì để null",
    )
    phone: str | None = Field(
        default=None,
        description="Số điện thoại khách hàng nếu có, thiếu thì để null",
    )


def get_client() -> OpenAI:
    api_key = os.getenv("FITAI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Thiếu biến môi trường FITAI_API_KEY hoặc OPENAI_API_KEY.")
    return OpenAI(base_url=BASE_URL, api_key=api_key)


def _validate_raw(raw: str) -> tuple[IntentResult | None, str | None]:
    try:
        start, end = raw.find("{"), raw.rfind("}")
        if start == -1 or end == -1:
            return None, "Không tìm thấy đối tượng JSON trong phản hồi"
        parsed = IntentResult.model_validate(json.loads(raw[start : end + 1]))
        return parsed, None
    except (ValidationError, ValueError) as exc:
        return None, str(exc)


def classify_intent(user_text: str) -> IntentResult:
    """Phân loại ý định và trích xuất order_id, phone đúng schema (có retry nếu lỗi)."""
    client = get_client()
    messages = [
        {
            "role": "system",
            "content": (
                "Phân loại ý định khách hàng và trích xuất mã đơn hàng (order_id), "
                "số điện thoại (phone). Chỉ trả về JSON hợp lệ theo đúng schema, "
                "không tự bịa thông tin nếu khách không cung cấp."
            ),
        },
        {"role": "user", "content": user_text},
    ]
    schema = IntentResult.model_json_schema()

    for _ in range(2):
        res = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=0,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "intent_result", "schema": schema},
            },
        )
        raw = res.choices[0].message.content or ""
        parsed, err = _validate_raw(raw)
        if parsed is not None:
            return parsed
        messages += [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": f"Validation error: {err}. Chỉ trả về JSON hợp lệ."},
        ]

    raise ValueError("Model không trả về JSON hợp lệ sau 2 lần thử.")


if __name__ == "__main__":
    sample = "Kiểm tra giúp mình đơn KT1001, sđt 0901234567"
    result = classify_intent(sample)
    print(result.model_dump_json(indent=2))