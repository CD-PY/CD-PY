---
name: Tính năng
about: Giao một chức năng theo BRD / SRS
title: "[module] "
labels: enhancement
---

## Việc cần làm
<1–2 câu mô tả>

## Mã yêu cầu (BRD / SRS)
Ví dụ: BR-01, Ca 1, Cổng G1–G5

## Nhánh chính: `feature/ai-livechat`
## Thẻ Jira: `ODOO-`
## Người nhận: @ten

## Checklist
- [ ] Tạo file kế hoạch tại `docs/KeHoach/Sprint_<x>/ODOO-xx_<mô-tả>.md`
- [ ] Kế thừa model/view Odoo (`_inherit` / QWeb), không sửa core
- [ ] Phân quyền (`ir.model.access.csv` / record rule)
- [ ] Xử lý Fallback khi AI API lỗi (nếu có gọi AI)

## Xong khi
- [ ] Cài đặt / nâng cấp module trên Odoo 18 không lỗi
- [ ] Đạt tiêu chí nghiệm thu liên quan trong BRD

## Phụ thuộc (nếu có)
Phụ thuộc: #

