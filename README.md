# Helpdesk Agent (POC) — KhaiTech Store

## Doanh nghiệp hư cấu
**KhaiTech Store** là cửa hàng bán lẻ phụ kiện công nghệ (bàn phím cơ, chuột không dây, tai nghe, cáp sạc, balo laptop).

## 5 loại yêu cầu khách hàng hay gửi
1. **Tra cứu đơn hàng (`check_order`):** Hỏi trạng thái giao hàng, ngày dự kiến nhận theo mã đơn (VD: `KT1001`) hoặc SĐT.
2. **Kiểm tra tồn kho (`check_inventory`):** Hỏi sản phẩm/mẫu mã còn hàng hay hết hàng, giá bán hiện tại.
3. **Đổi trả / hoàn tiền (`refund_return`):** Yêu cầu đổi sản phẩm lỗi hoặc hoàn tiền đơn đã giao.
4. **Tạo phiếu hỗ trợ / khiếu nại (`create_ticket`):** Báo giao thiếu hàng, sai sản phẩm, hỏng hóc cần nhân viên xử lý.
5. **Hỏi thông tin chung (`general_inquiry`):** Hỏi chính sách bảo hành, phí vận chuyển, giờ mở cửa hoặc yêu cầu ngoài phạm vi hỗ trợ tự động.

## Cách chạy
```bash
python schemas.py
python tools.py
python agent.py --test-stop
python agent.py --save runs/buoi1.txt
```
