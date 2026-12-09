# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Mode `mock`, model `qwen/qwen3-coder-30b-a3b-instruct` (chạy offline, 0 USD, tất định). |
| Lý do chọn ngưỡng trước val | Chốt trước khi tạo ứng viên theo chuẩn BENCHMARK: `min_net_gain = 4` (+10 pp trên 40 cặp) để mức cải thiện đủ rõ; `max_broken = 2` để hạn chế hồi quy bị che bởi tăng ròng; `max_protected_broken = 0` và `max_critical = 0` để không làm hỏng bài quan trọng hoặc gây lỗi nghiêm trọng; `max_token_increase_pct = 20` để tránh nhồi context; `require_significance = false` với `alpha = 0.10` (vẫn báo cáo p-value và CI 90 %); `smoke_required = 3` để bảo đảm bản đích chạy được trước khi đổi `ACTIVE`. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không (`used_example: false`, `edited_by_human: false`). Ứng viên `v1` được tạo hoàn toàn qua `starter/propose.py` từ `submission/idea.json`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | c6e7b61e1975ce540c970223615f554812f2f21f2373fce623c4a6ed9494bcba |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15 pp |
| Dự đoán Δtoken | 8 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 19 / 10 / 1 / 10 |
| Hồi quy protected | 1 |
| Δpass | 22,50 pp |
| McNemar exact p | 0,0117 |
| Khoảng tin cậy 90 % | 10,00 đến 35,00 pp |
| Δtoken | 11,75 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu 1 (*"For chunk functions, keep the final partial batch and reject empty input or nonpositive size."*): dựa trên cụm `chunk:edge_empty` gồm `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf` — trong trace dev cả 3 bài qua visible test nhưng trượt evaluator ở `edge_empty`, và `issue.md` yêu cầu giữ batch cuối cùng còn dư đồng thời từ chối đầu vào rỗng và `size <= 0`. Câu 2 (*"For moving average functions, reject a nonpositive window and any window longer than the input, including empty input."*): dựa trên cụm `moving_average:edge_window` gồm `dev-moving-average-67f4d2b7bd`, `dev-moving-average-e03ee8f35c`, `dev-moving-average-fb26dc304b` — cả 3 bài trượt evaluator ở `edge_window`, và `issue.md` yêu cầu từ chối `window <= 0` hoặc `window > len(items)` (kể cả đầu vào rỗng). |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Quyết định: **`REJECT`** (`exit_code = 1`), giữ `ACTIVE` ở `v0`. Lý do duy nhất bị vi phạm: `c_protected = 1` vượt ngưỡng `max_protected_broken = 0` trong `PREREG.json`. Các ngưỡng còn lại đều đạt: tăng ròng `b - c = 9 >= min_net_gain (4)`, tổng hồi quy `c = 1 <= max_broken (2)`, lỗi nghiêm trọng `critical = 0 <= max_critical (0)`, tăng token `11,75 % <= max_token_increase_pct (20 %)`, và `p = 0,0117` (CI 90 % `[10,00; 35,00] pp`, `require_significance = false`). |
| Δpass và Δtoken: dự đoán so với đo thật | `Δpass`: dự đoán `+15,00 pp` (+6 cặp ròng), đo thật `+22,50 pp` (`b = 10, c = 1`, +9 cặp ròng, `v0: 20/40 → v1: 29/40`), cao hơn dự đoán `+7,50 pp` vì prompt mới giúp cả 5/5 bài `chunk` và gián tiếp cải thiện thêm 5 bài ở các họ khác (`merge_config`, `normalize_name`, `paginate`, `parse_ts`, `round_money`). `Δtoken`: dự đoán `+8,00 %`, đo thật `+11,75 %` (`466,55 → 521,35` token/tác vụ), cao hơn dự đoán `3,75` điểm phần trăm do 2 câu thêm vào dài hơn ước tính ban đầu nhưng vẫn dưới ngưỡng `20 %`. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Tổng cộng 11 bài đổi kết quả (`b = 10`, `c = 1`): nhóm cải thiện `b` gồm 5 bài `chunk` (`val-chunk-09ac7d7dec`, `val-chunk-0cb759c88b`, `val-chunk-3877a78313`, `val-chunk-89d0ae5397` [protected], `val-chunk-aca6163b3d`), 1 bài `merge_config` (`val-merge-config-ab1d9cd77f`), 1 bài `normalize_name` (`val-normalize-name-9e8f1ddaab`), 1 bài `paginate` (`val-paginate-2f5a39369a`), 1 bài `parse_ts` (`val-parse-ts-8ddd7cdd5c`), 1 bài `round_money` (`val-round-money-a9c0827bec`). Nhóm bị làm hỏng `c = 1`: **`val-paginate-0e8af1df35`** (họ `paginate`, cờ `protected = true`, `v0` đạt nhưng `v1` trượt) — cho thấy câu chỉ dẫn thêm vào đã gây hồi quy ngoài ý muốn trên một bài `paginate` quan trọng dù mục tiêu ban đầu chỉ nhắm vào `chunk` và `moving_average`. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Tập `val` chỉ có `n = 40` tác vụ (5 bài mỗi họ, 8 bài `protected`), nên khoảng tin cậy 90 % còn rộng (`[10,00; 35,00] pp`) và chỉ 1 bài `protected` đổi trạng thái đã đủ đảo ngược quyết định. Ngoài ra, nếu lặp lại nhiều vòng chỉnh sửa dựa trên kết quả `val` thì sẽ phát sinh thiên lệch chọn ứng viên (winner's curse / overfit vào `val`), làm ước lượng `Δpass` bị lạc quan giả tạo; hơn nữa chạy ở mode `mock` chỉ phản ánh phản ứng từ khóa mô phỏng chứ chưa đo nhiễu ngẫu nhiên của LLM thật. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO** (giảng viên sẽ đo trên tập held-out sau khi freeze trên cả `v0` và ứng viên `v1` đã khóa). |
| Bước tiếp theo và cách kiểm chứng | Vì gate `REJECT`, giữ `ACTIVE` ở `v0` và không sửa đè workspace đã khóa. Ở vòng tiếp theo (trên workspace sạch mới sau commit CP2), cần phân tích nguyên nhân hồi quy trên họ `paginate`, tinh chỉnh câu chỉ dẫn ngắn gọn và khoanh vùng chặt hơn cho riêng `chunk`/`moving_average` (hoặc đóng gói thành skill riêng theo họ lỗi thay vì sửa thẳng `system_prompt.md`), rồi chạy lại đầy đủ quy trình `guard → lock → paired val → gate`. Nếu so sánh nhiều ứng viên, phải kiểm chứng lại ứng viên được chọn trên tập độc lập (`val_b` / held-out) trước khi duyệt `release --approve`. |
