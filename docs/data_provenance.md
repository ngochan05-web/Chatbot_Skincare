# Nguồn chính thức và đối chiếu workbook

Quyết định đã được ghi ngày 13/11/2026: chủ sở hữu chọn **JSON + DATA_CLEAN.xlsx** làm nguồn chính thức (`reports/review_20261113/source_decision.md`, bản sao nguyên văn trong gói tại `docs/source_decision_20261113.md`). Lượt sửa này giữ quyết định đó; không cần chọn lại, hợp nhất, ghi đè dữ liệu hoặc đổi manifest.

Đối chiếu trực tiếp mới phải giữ ba nhóm: DATA_CLEAN có 660 cặp giống nguyên văn JSON; DATA_Q&A có 328 giống nguyên văn, **109 chỉ khác Unicode/khoảng trắng/xuống dòng**, **223 khác nội dung**. Tổng 332 là không khớp nguyên văn, không phải 332 thay đổi nội dung.

Khóa nối ưu tiên STT duy nhất. Hai STT sai trong workbook được giải bằng câu hỏi chuẩn hóa duy nhất ở cả hai phía và ràng buộc một-một, không nối theo vị trí dòng. CSV giữ sheet, dòng, STT hai phía, ID JSON, nội dung đầy đủ và lý do phân loại. Chuẩn hóa để phân loại khác biệt chỉ là NFC và gộp khoảng trắng, không bỏ dấu câu hoặc đổi kiến thức.

Không có chứng cứ đủ để tái dựng từng thao tác làm sạch lịch sử. Nhật ký provenance còn thiếu người thực hiện, thời gian, phiên bản công cụ, đầu vào/đầu ra từng bước. Tác giả dữ liệu cần bổ sung phần này; không suy ra lịch sử chỉ từ sự khác biệt quan sát được. Quyết định nguồn chính thức không đồng nghĩa nguồn đã được chuyên gia xác nhận nội dung.
