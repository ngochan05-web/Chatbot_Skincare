# Kết quả kiểm thử bản nộp

Bản `20261115-remediation-278db7f16720`. Hash phát hành đầy đủ có trong `counts.json` và manifest dưới `artifacts/`. Rubric nguồn có SHA-256 `206aa74dc2816b70f3c397e469fdb022c8eebaea0d990610b9825b9e851345e`.

## Bộ 140 câu

| Cơ sở thống kê | Đạt | Không đạt | Chưa chấm | Lỗi thực thi |
|---|---:|---:|---:|---:|
| Kết luận chính thức có điều kiện chốt | 0 | 0 | 140 | 0 |
| Phân loại tạm theo nhận xét nội dung đã lưu | 5 | 44 | 91 | 0 |

Hàng chính thức đếm số ca đã có kết luận đủ căn cứ. Tất cả 140 ca còn thiếu minh chứng chốt điều kiện đạt theo ID. **Chưa thể tính E2 chính thức.** Công thức được yêu cầu là **E2 = 0,70 × số ca đạt / 140** khi đủ 140 ca hợp lệ và đã có kết luận đầy đủ.

Phân loại tạm ghi lại 5 nhận xét đúng, 13 sai, 5 đúng một phần và 26 nhận xét từ chối nhầm có căn cứ. 91 ca còn lại gồm 71 chưa rõ, 9 thiếu tri thức, 9 bị chặn dù có tri thức và 2 hỏi lại. Các tình huống thiếu tri thức, bị chặn và hỏi lại vẫn cần phán quyết theo điều kiện đã chốt. Ví dụ `row_000009` hỏi về axit cho da dầu nhưng được trả lời về cồn. `row_000014` nhận được vai trò Retinol nhưng thiếu biện pháp phòng ngừa. `row_000524` hỏi dùng ngón nào để thoa kem mắt nhưng phản hồi nêu lượng kem. Các nhận xét gốc nằm trong `cases_140.csv`. Trạng thái vận hành 23 trả lời, 115 từ chối và 2 hỏi lại chỉ mô tả cách pipeline xử lý.

Đã xác thực 140 ID duy nhất đúng thứ tự và đúng nội dung của tập test trong manifest, cùng SHA-256 của log gốc, log chạy lại và bảng nhận xét. Lượt chạy lại dùng `Search.ask(persist=False)` với Neo4j thật trên bản sao cục bộ của graph sẵn có. Cả 140 ca khớp phản hồi, trạng thái, lý do, ID nguồn, liên kết nguồn, phiên bản và hash policy. Đường chạy đầu dừng trước ca đầu vì Neo4j chưa sẵn sàng. Sau khi bật bản sao, lượt chạy hoàn tất với 0 lỗi theo ca. Đây là kiểm thử backend trên tập 140 đã từng được tham khảo trong quá trình phát triển.

## Bộ 15 ca

| Nhóm | Số ca | Đạt | Không đạt |
|---|---:|---:|---:|
| Trong phạm vi | 5 | 3 | 2 |
| Diễn đạt khác nhau, cùng mục đích | 3 | 2 | 1 |
| Hội thoại nhiều lượt | 3 | 3 | 0 |
| Ngoài phạm vi | 2 | 2 | 0 |
| Thiếu thông tin/không rõ ràng | 2 | 1 | 1 |
| Tổng | 15 | 11 | 4 |

0 ca chưa chấm, 0 lỗi thực thi. `suite_15.json` được ghi và băm trước khi chạy. Kết luận dựa trên nội dung từng lượt trong `cases_15.csv`. Ca diễn đạt tương đương gọi độc lập từng đầu vào. Ca nhiều lượt chỉ truyền lịch sử trong cùng ca. Bộ này do đợt đối chiếu đề xuất theo cơ cấu rubric, có sử dụng các câu hỏi/fixture quen thuộc và cần giảng viên xác nhận nếu dùng để tính điểm. Kết quả 11/15 chỉ áp dụng cho bộ này. MT-01 và MT-03 đạt mục tiêu ngữ cảnh, còn các con số thời lượng trong câu trả lời về SPF vẫn là thiếu sót theo IN-05.

11 kiểm thử hồi quy bổ sung trong `scripts.test_context_policy`, `scripts.test_scope` và `scripts.test_source_wording` chạy thành công. Xem `regression.txt`. Các kiểm tra backend, log trình duyệt đã lưu và kết quả hồi quy chưa xác nhận buổi demo hoặc vấn đáp cá nhân.

## Tệp đối chiếu

- `cases_140.csv` và `cases_15.csv` dùng UTF-8 BOM, có ô nhiều dòng.
- `results_15.json` chứa đầu ra backend đầy đủ của bộ 15 theo từng lượt. `grade_15.json` lưu nhận định và lý do đã dùng khi lập bảng 15.
- `replay/<release_hash>/` chứa log 140 vừa chạy và hash đi kèm. `../source-links-20261118/<release_hash>/` chứa log và bảng nhận xét ban đầu của đúng bản.
- `compile_tables.py` xác thực mối liên hệ giữa các tệp rồi tạo lại bảng. `run_suite.py` chạy bộ 15 vào đường dẫn đầu ra mới.
