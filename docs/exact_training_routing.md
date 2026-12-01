# Tra cứu câu hỏi trùng kho huấn luyện

`Search` kiểm tra các bản ghi của model đang nạp với manifest trước khi tạo chỉ mục câu hỏi trùng. Chỉ mục exact được tạo trong bộ nhớ từ `model['rows']` (520), không từ tập test, không cần build lại `search.pkl`.

Khóa tại `skincare/exact.py` chỉ chuẩn hóa NFC, chữ hoa/thường, khoảng trắng và dấu `?!` cuối câu. Dấu thập phân, %, phủ định, dấu trong tên sản phẩm và dấu tiếng Việt được giữ. Chuẩn hóa truy hồi TF-IDF cũ không được dùng làm khóa nhận diện exact.

Khi có câu trùng, câu hiện tại cung cấp đối tượng và không bị ngữ cảnh trước thay thế. Nhánh exact ưu tiên bản ghi đó, giữ nguyên các điểm đo được và không áp dụng ngưỡng hay các regex suy đoán ý định để loại nó. Kiểm tra dấu hiệu cấp cứu/yêu cầu chuyên môn vẫn đứng trước câu trả lời dữ liệu. Diễn đạt giữ đủ đoạn nguồn và liên kết offset cho từng ý.

Nếu nhiều bản ghi có cùng câu hỏi, chọn canonical theo ID ổn định và ghi các ID thay thế trong trace. Không ghép các đáp án có thể khác phạm vi. Trong kho hiện tại có hai bản ghi của câu “Xịt khoáng có thay thế toner được không?” (`row_000284`, `row_000456`); vì vậy kiểm tra đủ nội dung so với từng bản ghi vẫn báo một trường hợp đúng một phần. Không sửa dữ liệu để làm đẹp số đo.

Bộ lọc `subject_only_in_product_composition` vẫn ngăn dùng mô tả sản phẩm để định nghĩa một hoạt chất độc lập; khi câu hỏi đang hỏi đúng loại sản phẩm, bằng chứng sản phẩm được xem xét tiếp qua các kiểm tra thành phần, ý định và ngưỡng sẵn có. Nếu nguồn hẹp hơn về loại da, câu trả lời ghi giới hạn nguồn thay vì khẳng định đã giải đáp đầy đủ.

`exact.py` nằm trong `policy_hashes` và revision của engine. Sau cập nhật mã Python cần khởi động lại tiến trình phục vụ để các module trong bộ nhớ đồng bộ. Lượt kiểm thử UI so khớp hash policy lưu trong message với phiên bản dự kiến; nếu khác thì dừng và không công bố số liệu của lượt đó.

Các lệnh kiểm tra kho (hai thư mục mới, không ghi đè lần chạy cũ):

```powershell
.\.venv\Scripts\python.exe scripts/audit_520_pipeline.py --output reports/<ten-lan-chay-moi>
.\.venv\Scripts\python.exe scripts/test_exact_training.py
```

520 là phép kiểm tra tự truy hồi của kho, không phải đánh giá độc lập trên 140. Khi chạy lại 140 cần đóng băng policy trước, giữ `history=[]`/cuộc trò chuyện mới cho mỗi câu và không điều chỉnh thuật toán theo đáp án test.
