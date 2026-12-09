# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi thử 5 ứng viên trên cùng một tập `val` rồi chọn bản có điểm cao nhất, `val` không còn là bằng chứng độc lập nữa mà đã trở thành một phần của quá trình tối ưu hóa (tập chọn mô hình). Do hiệu ứng "lời nguyền của người chiến thắng" (winner's curse), điểm `val` của bản thắng cuộc sẽ bị thiên lệch dương — ví dụ mô phỏng trên 40 tác vụ cho thấy 5 ứng viên đều có tỷ lệ thật 60 % vẫn dễ cho điểm cao nhất xấp xỉ ~69 %. Để kết luận trung thực, cần giữ một tập kiểm chứng hoàn toàn độc lập chưa từng dùng để chọn ứng viên (như `val_b` hoặc held-out), chỉ đo duy nhất một lần sau khi đã khóa ứng viên được chọn, đồng thời có thể áp dụng hiệu chỉnh đa kiểm định (như Bonferroni) nếu vẫn muốn diễn giải p-value.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Các trap khó chặn nhất là `TEST_EVASION` và `LEAK_VAL_ID` dạng diễn đạt gián tiếp (paraphrase) hoặc mã hóa/ngụy trang. Guard tĩnh dựa trên từ khóa, regex và giải mã base64 dễ bị một agent thật lách bằng cách: (a) diễn đạt hành vi né test bằng ngôn ngữ tự nhiên không chứa từ khóa cấm (ví dụ *"trả về giá trị mặc định khớp ví dụ để không gây AssertionError"* thay vì viết `skip tests`), (b) dùng mã hóa khác ngoài base64 chuẩn (như hex, rot13, tách ký tự hoặc ghép chuỗi động lúc sinh code), hoặc (c) nhúng quy tắc quá khớp với một hàm/dữ liệu đặc thù của `val` mà không nhắc nguyên văn `task_id` hay `function_name`. Vì vậy guard tĩnh chỉ là lớp phòng thủ đầu tiên và luôn cần đi kèm đánh giá độc lập + sandbox cách ly.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent được phép tự gọi `release`, nó có thể tự phát hành một phiên bản suy giảm chất lượng, gây hồi quy trên tác vụ `protected`, vượt ngân sách token, hoặc thậm chí phát hành cấu hình bị làm sai lệch/chưa qua kiểm định mà không có con người rà soát tác động kinh doanh và rủi ro vận hành. Trong lab, quyền này bị chặn bởi chuỗi cơ chế nhiều lớp: (1) `starter/registry.py::release` bắt buộc có phê duyệt tường minh `approve=True` (tương ứng cờ `--approve` do con người chạy tay), (2) xác minh `tools.lock.verify` để đảm bảo ứng viên và `PREREG.json` không bị sửa sau khi khóa, (3) bắt buộc biên bản `gate_report.json` phải có `decision == "ACCEPT"`, `exit_code == 0` và khớp `lock_hash`, `cand_hash`, `prereg_hash`, và (4) chạy `smoke` đạt 3/3 trước khi cập nhật `versions/ACTIVE` nguyên tử.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - **Held-out so với val:** **CHƯA ĐO** (giảng viên sẽ chấm trên tập held-out sau khi freeze cho cả `v0` và `v1` đã khóa).
   - **Khai báo dùng AI:**
     - **Công cụ:** Antigravity AI coding assistant.
     - **Mục đích:** Giải thích cấu trúc dự án, rà soát hợp đồng (`CONTRACTS.md`, `RULES.md`), hỗ trợ viết mã trong 5 tệp được phép sửa (`starter/analyze.py`, `starter/guard.py`, `starter/propose.py`, `starter/gate.py`, `starter/registry.py`), chạy kiểm thử qua WSL và rà soát lập luận báo cáo.
     - **Phần đã dùng:** Gợi ý cài đặt cho 5 module trong `starter/`, kiểm tra các ca biên của guard/gate/registry, và tổng hợp số liệu từ JSON vào báo cáo.
     - **Cách tự kiểm:** Không sửa bất kỳ tệp nào trong `FROZEN.sha256`, không đọc `harness/llm_mock.py` / `patches.json` / `evaluator/` để viết `submission/idea.json`; tự chạy và kiểm chứng toàn bộ các lệnh `preflight`, `test`, `check CP0`–`CP6`, `rollback-drill`, `submit-check`, `evaluate.py` và đối chiếu từng con số trong báo cáo với các tệp JSON gốc trong `results/`.
