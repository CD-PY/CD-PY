# Live Chat công khai

## ODOO-31 · Số chỗ chung và hạn mức từng hạng vé

- Tái hiện bằng sự kiện 50 chỗ, đã đăng ký 3, trong đó 2 vé Tiêu chuẩn. Hạng Tiêu chuẩn có hạn mức 50 và VIP có hạn mức 10. Hỏi số chỗ rồi hỏi mua 50 vé.
- Dữ liệu ORM trả 47 chỗ cho sự kiện và 48 theo hạn mức riêng của hạng Tiêu chuẩn. Dùng giới hạn thấp nhất còn áp dụng cho từng hạng đang mở bán. Hạng không giới hạn riêng vẫn chịu sức chứa sự kiện. Không cộng số chỗ giữa các hạng.
- Kỳ vọng tối đa 47 vé tổng cộng, tối đa 10 VIP. Khi không có giới hạn ở cả hai cấp, dùng null trong ngữ cảnh và hiển thị “Không giới hạn”. Hết chỗ và ngừng mở bán là hai trạng thái khác nhau.
- Kiểm tra bằng TestTicketCapacity và luồng hỏi đáp công khai. Số liệu là ảnh chụp tại thời điểm tra cứu, không giữ chỗ hay xác nhận giao dịch.
