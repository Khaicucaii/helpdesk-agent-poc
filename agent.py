"""Helpdesk Agent Loop: kết hợp phân loại Pydantic, ngân sách bước (s1_03) và bộ phát hiện lặp (s1_04)."""

import argparse
import json
import time
from pathlib import Path

from schemas import MODEL, classify_intent, get_client
from tools import TOOL_MAP, TOOL_SCHEMAS

SYSTEM_PROMPT = (
    "Bạn là trợ lý CSKH của cửa hàng phụ kiện công nghệ KhaiTech Store. "
    "Trả lời bằng tiếng Việt ngắn gọn, lịch sự.\n"
    "Quy tắc bắt buộc:\n"
    "- Chỉ trả lời dữ liệu đơn hàng/tồn kho dựa trên kết quả từ Tool, tuyệt đối không tự bịa.\n"
    "- Khi đã có đủ thông tin từ Tool, hãy trả lời khách ngay và dừng lại.\n"
    "- Nếu yêu cầu nằm ngoài khả năng các Tool hiện có (VD: hoàn tiền, hủy đơn, đổi địa chỉ, tạo ticket), "
    "hãy nói rõ hiện chưa hỗ trợ tự động và hướng dẫn khách liên hệ nhân viên, rồi dừng lại."
)

SAMPLE_QUERIES = [
    "Kiểm tra giúp mình đơn hàng KT1001, sđt 0901234567 đang tới đâu rồi?",
    "Shop ơi tai nghe Sony WH-1000XM5 còn hàng không, giá bao nhiêu?",
    "Mình muốn hủy đơn KT1001 và yêu cầu hoàn tiền ngay lập tức.",
]


def _chat_with_retry(client, messages, tools, retries: int = 2):
    """Gọi LLM API có thử lại ngắn khi server trường quá tải (502/503/504)."""
    for attempt in range(retries + 1):
        try:
            return client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=tools,
            )
        except Exception as exc:
            if attempt == retries:
                raise
            time.sleep(2 * (attempt + 1))


def run_agent(
    goal: str,
    budget: int = 6,
    max_repeats: int = 2,
    fake_model=None,
) -> dict:
    """Vòng lặp Agent theo s1_03 (ngân sách bước) + s1_04 (bộ phát hiện lặp)."""
    client = None if fake_model else get_client()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": goal},
    ]
    seen: dict[str, int] = {}
    logs: list[str] = []

    for step in range(1, budget + 1):  # Stop condition #2: ngân sách bước (s1_03)
        if fake_model:
            reply = fake_model(messages, TOOL_SCHEMAS)
            content = reply["content"]
            tool_calls = reply["tool_calls"]
        else:
            msg = _chat_with_retry(client, messages, TOOL_SCHEMAS).choices[0].message
            content = msg.content or ""
            tool_calls = [
                {
                    "id": tc.id,
                    "name": tc.function.name,
                    "args": json.loads(tc.function.arguments or "{}"),
                }
                for tc in (msg.tool_calls or [])
            ]

        # Stop condition #1: model không gọi tool nữa -> trả lời cuối (s1_03)
        if not tool_calls:
            logs.append(f"  [step {step}] DONE -> trả câu trả lời cuối.")
            return {"status": "DONE", "steps": step, "answer": content, "logs": logs}

        messages.append({
            "role": "assistant",
            "content": content,
            "tool_calls": [
                {
                    "id": c["id"],
                    "type": "function",
                    "function": {
                        "name": c["name"],
                        "arguments": json.dumps(c["args"], ensure_ascii=False),
                    },
                }
                for c in tool_calls
            ],
        })

        for call in tool_calls:
            name, args = call["name"], call["args"]
            # Stop condition #3: bộ phát hiện lặp (s1_04)
            key = name + json.dumps(args, sort_keys=True, ensure_ascii=False)
            seen[key] = seen.get(key, 0) + 1
            if max_repeats and seen[key] > max_repeats:
                logs.append(f"  [step {step}] LOOP DETECTED: {name}({args}) gọi lặp x{seen[key]} -> dừng sớm.")
                return {
                    "status": "LOOP_DETECTED",
                    "steps": step,
                    "answer": f"Phát hiện vòng lặp ({name} lặp {seen[key]} lần). Đã dừng và chuyển nhân viên hỗ trợ.",
                    "logs": logs,
                }

            fn = TOOL_MAP.get(name)
            try:
                result = fn(**args) if fn else {"ok": False, "error": f"Unknown tool: {name}"}
            except Exception as exc:
                result = {"ok": False, "error": f"Tool error: {exc}"}

            logs.append(f"  [step {step}] Tool {name}({args}) -> {json.dumps(result, ensure_ascii=False)}")
            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "content": json.dumps(result, ensure_ascii=False),
            })

    logs.append(f"  [STOP] Hết ngân sách {budget} bước, chưa có câu trả lời cuối.")
    return {
        "status": "BUDGET_EXHAUSTED",
        "steps": budget,
        "answer": f"Đã dùng hết ngân sách {budget} bước xử lý. Vui lòng chuyển nhân viên hỗ trợ.",
        "logs": logs,
    }


def _demo_loop_detector() -> None:
    """Test offline chứng minh bộ phát hiện lặp (s1_04) và ngân sách bước (s1_03) hoạt động."""
    def stuck_model(messages, tools):
        return {
            "content": "",
            "tool_calls": [{"id": f"c{len(messages)}", "name": "check_order", "args": {"order_id": "KT9999"}}],
        }

    r1 = run_agent("Đơn KT9999 ở đâu?", budget=5, max_repeats=0, fake_model=stuck_model)
    r2 = run_agent("Đơn KT9999 ở đâu?", budget=5, max_repeats=2, fake_model=stuck_model)
    print("Offline test - Chỉ có budget (max_repeats=0):", r1["status"], f"({r1['steps']} steps)")
    print("Offline test - Có loop detector (max_repeats=2):", r2["status"], f"({r2['steps']} steps)")


def run_samples(budget: int, max_repeats: int, save_path: str | None) -> None:
    sections: list[str] = []
    for idx, q in enumerate(SAMPLE_QUERIES, 1):
        lines = [f"==================== CÂU HỎI {idx} ====================", f"User: {q}"]
        try:
            intent_res = classify_intent(q)
            lines.append("1) Phân loại ý định (Pydantic JSON):")
            lines.append(intent_res.model_dump_json(indent=2))
        except Exception as exc:
            lines.append(f"1) Phân loại ý định lỗi: {exc}")

        agent_res = run_agent(q, budget=budget, max_repeats=max_repeats)
        lines.append(f"2) Agent Loop (budget={budget}, max_repeats={max_repeats}):")
        lines.extend(agent_res["logs"])
        lines.append(f"Trạng thái: {agent_res['status']} (sau {agent_res['steps']} bước)")
        lines.append(f"Agent trả lời: {agent_res['answer']}\n")

        block = "\n".join(lines)
        print(block)
        sections.append(block)

    if save_path:
        out = Path(save_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(sections), encoding="utf-8")
        print(f"Đã lưu kết quả UTF-8 vào {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=6)
    ap.add_argument("--max-repeats", type=int, default=2)
    ap.add_argument("--test-stop", action="store_true", help="Chạy test offline ngân sách bước & bộ phát hiện lặp")
    ap.add_argument("--save", type=str, default=None, help="Lưu output 3 câu mẫu ra file (VD: runs/buoi1.txt)")
    args = ap.parse_args()

    if args.test_stop:
        _demo_loop_detector()
    else:
        run_samples(args.budget, args.max_repeats, args.save)