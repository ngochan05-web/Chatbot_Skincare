# Đối chiếu rubric với bản 18ba61deb226

| Mã | Yêu cầu | Vị trí | Bằng chứng | Cần bổ sung | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| A1 | Mục tiêu và đối tượng sử dụng rõ ràng | 1.1–1.4 | Vai trò khách, tài khoản và quản trị trong ui.py | Chưa có khảo sát người dùng | Có căn cứ |
| A2 | Phạm vi và chức năng phù hợp | 1.3–1.5, 3.2 | Tra cứu, hỏi rõ và lịch sử | Giữ phạm vi chăm sóc phổ thông | Có căn cứ |
| B1 | Sơ đồ kiến trúc phản ánh đúng hệ thống | 2.6, 4.1 | Search.pipeline và luồng bản nộp | Hình cũ giữ vai trò lịch sử | Có căn cứ |
| B2 | Kịch bản và luồng hội thoại hợp lý | 3.5–3.7 | context.py và log Chrome | Chưa bao phủ mọi tình huống | Có căn cứ theo mẫu |
| B3 | Giải thích vai trò các thành phần | 2.3–2.8, 4.1 | search.py, graph_store.py, local_ollama.py, db.py | Giải thích phần do Python và mô hình đảm nhiệm | Có căn cứ |
| C1 | Tích hợp LangChain hoặc Rasa có ý nghĩa trong xử lý chatbot | 2.6, 4.7 | RunnableLambda và prompt lựa chọn | Trình bày bằng mã khi bảo vệ | Có căn cứ |
| C2 | Các chức năng nghiệp vụ chính hoạt động đúng yêu cầu | 3.5, 4.8–4.11, 5.5 | Mã và log hỏi đáp, xác thực, lịch sử | SMTP và môi trường công khai chưa kiểm | Có căn cứ theo mẫu |
| C3 | Hội thoại nhiều lượt và quản lý ngữ cảnh/trạng thái cơ bản | 4.5, 5.5, Phụ lục D | Log nhiều lượt, Chrome F5 và lịch sử | Chưa đo mọi cách đổi chủ đề | Có căn cứ theo mẫu |
| C4 | Xử lý câu hỏi ngoài phạm vi, đầu vào không rõ và lỗi | 4.5–4.7, Phụ lục D | scope.py, ca hỏi rõ, ngoài phạm vi và kiểm mô hình | Kiểm thêm lỗi dịch vụ ở môi trường nộp | Có căn cứ theo mẫu |
| C5 | Giao diện sử dụng đơn giản, phù hợp | 3.11, 4.8–4.11, 5.5 | Chrome bản giải nén trên hai vai trò | Chưa khảo sát khả dụng | Có căn cứ kỹ thuật |
| D1 | Dữ liệu phù hợp đề tài | 1.5, 4.3 | JSON hỏi đáp mỹ phẩm và manifest | Xác nhận quyền chia sẻ | Có căn cứ |
| D2 | Tổ chức, xử lý, tích hợp dữ liệu vào chatbot | 2.3–2.4, 4.3–4.6 | Chỉ mục, split.json, Neo4j và tài nguyên hiệu chỉnh | Thẩm định nguồn | Có căn cứ |
| D3 | Nguồn và cấu trúc dữ liệu được mô tả rõ | 4.3, 5.3, Phụ lục A–B | Workbook, JSON, URL và data_provenance.md | Bổ sung nhật ký làm sạch | Một phần |
| E1 | Bộ kiểm thử có đầu vào và kết quả mong đợi | 5.2, Phụ lục D | Bộ 15 ca khóa và log từng lượt | Có thể có ca ẩn | Có căn cứ |
| E2 | Tỷ lệ ca kiểm thử đạt trên bộ kiểm thử được xác nhận | 5.1, Phụ lục D | CSV 15/15 theo khóa trên bản nộp | Giảng viên chốt bộ, điều kiện và điểm | Tính minh họa |
| E3 | Phân tích lỗi, hạn chế và cải tiến | 5.7–5.8, 6.3 | Diff 000088 và hồ sơ 22 ca | Bổ sung nguồn hoặc dữ kiện | Có căn cứ |
| F1 | Báo cáo đầy đủ và thống nhất với sản phẩm | Chương 1–6, Phụ lục A–E | Báo cáo gắn snapshot và manifest | Nhóm xác nhận trước nộp | Có bản đối chiếu |
| F2 | Mã nguồn có cấu trúc, dễ đọc | 3.10, Phụ lục B | Các module UI, Search, nguồn, lưu trữ | Giảng viên đánh giá chất lượng mã | Có căn cứ |
| F3 | Hướng dẫn cài đặt và chạy tái lập được | 4.2, Phụ lục C | README, runtime lock, .env.example, smoke ZIP | Kiểm môi trường lúc bảo vệ | Có căn cứ trên môi trường thử |
| G1 | Trình bày của từng sinh viên rõ ràng | 6.3, Phụ lục C | Chưa có kết quả trình bày cá nhân | Mỗi thành viên chuẩn bị phần phụ trách | Chờ bảo vệ |
| G2 | Demo trực tiếp chatbot | 5.5, Phụ lục C | Có log kỹ thuật của bản giải nén | Chuẩn bị demo, chưa có kết quả tại lớp | Chờ demo |
| G3 | Vấn đáp cá nhân: giải thích code, xử lý và đóng góp | 6.3, Phụ lục C | Chưa có biên bản vấn đáp | Xác nhận đóng góp và phần mã phụ trách | Chờ vấn đáp |

E2 = 0,70 × (số ca đạt / tổng số ca hợp lệ). Phép tính 0,70 × 15/15 dùng bộ 15 mã theo khóa cũ để minh họa. Chờ giảng viên xác nhận.
