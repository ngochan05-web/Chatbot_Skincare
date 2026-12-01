# CHATBOT SKINCARE AI

**Đề tài:** Xây dựng chatbot hỗ trợ tra cứu thành phần mỹ phẩm và hướng dẫn chăm sóc da.

Nhóm thực hiện xây dựng chatbot tiếng Việt để người dùng tìm hiểu thành phần mỹ phẩm, cách sử dụng sản phẩm và kiến thức chăm sóc da thông thường. Chatbot tra cứu kho hỏi đáp của đề tài, hiển thị nguồn khi có và hỏi lại khi cần làm rõ. Phiên bản ứng dụng được mô tả trong tài liệu này là `main-2a360a4bd653`.


## Giới thiệu đề tài

Thông tin về mỹ phẩm và chăm sóc da thường nằm rải rác trong tài liệu của hãng, nhãn sản phẩm và các bài viết chuyên ngành. Người mới tìm hiểu có thể gặp khó khăn khi đối chiếu tên thành phần, điều kiện sử dụng và mức độ phù hợp của từng nguồn. Nhóm chọn đề tài này để thử nghiệm một cách tra cứu bằng câu hỏi tiếng Việt, có thể hỏi tiếp và xem lại nguồn được hệ thống sử dụng.

Về mặt học tập, dự án kết hợp xử lý văn bản, truy xuất thông tin, quản lý ngữ cảnh, cơ sở dữ liệu và xây dựng giao diện. Nội dung chatbot dùng để tham khảo và không thay thế tư vấn của bác sĩ hoặc chuyên gia da liễu.

## Mục tiêu đề tài

**Mục tiêu tổng quát** là xây dựng chatbot tiếng Việt hỗ trợ tra cứu thành phần mỹ phẩm và kiến thức chăm sóc da dựa trên kho dữ liệu đã chuẩn bị.

**Mục tiêu cụ thể**

- Chuẩn hóa câu hỏi, tìm ứng viên phù hợp và kiểm tra căn cứ trước khi trả lời.
- Xử lý câu hỏi tiếp nối, yêu cầu làm rõ và nhận diện yêu cầu ngoài phạm vi.
- Xây dựng giao diện hỏi đáp, tài khoản, lịch sử hội thoại và khu vực quản trị.
- Đóng băng cấu hình và tài nguyên truy xuất để đối chiếu khi cài đặt và đánh giá.

## Phạm vi đề tài

Chatbot phục vụ người muốn tra cứu bằng tiếng Việt. Các nhóm câu hỏi gồm công dụng hoặc lưu ý của thành phần mỹ phẩm, cách sử dụng sản phẩm và các bước chăm sóc da thông thường. Mức độ chi tiết phụ thuộc vào dữ liệu và nguồn có sẵn. Hệ thống xử lý yêu cầu ngoài chủ đề, câu hỏi thiếu thông tin và yêu cầu vượt phạm vi, chẳng hạn chẩn đoán bệnh hoặc kê đơn.

## Chức năng chính

| Đối tượng | Chức năng |
|---|---|
| Khách | Tra cứu, chọn câu hỏi gợi ý, hỏi tiếp và tạo hội thoại mới. Hội thoại khách được quản lý trong phiên trình duyệt và không được lưu vào MySQL như lịch sử tài khoản. |
| Người dùng có tài khoản | Đăng ký, đăng nhập bằng tên người dùng hoặc email, hỏi đáp và xem lại lịch sử. Có thể tạo, đổi tên, ghim, bỏ ghim, lưu trữ, khôi phục và xóa hội thoại. Có luồng đổi mật khẩu bằng mật khẩu hiện tại, khôi phục qua email khi cấu hình SMTP và đăng xuất. |
| Quản trị viên | Xem tổng quan, lọc thống kê và lịch sử, quản lý thông tin và quyền người dùng, tra cứu kho hỏi đáp và danh mục, ghi chú nguồn, kiểm tra Neo4j và SHA-256, xem cấu hình truy xuất. Khi tái lập bản đóng băng, giữ các tham số đã phát hành. |

## Công nghệ sử dụng

| Công nghệ | Vai trò trong dự án |
|---|---|
| Python 3.13 | Chạy ứng dụng và các công cụ cài đặt, kiểm tra dữ liệu. |
| Streamlit và Starlette | Hiển thị giao diện. `serve.py` tạo host Streamlit và đăng ký tuyến HTTP hỗ trợ cookie phiên đăng nhập. |
| LangChain Core và LCEL | Ghép các bước `prepare → retrieve → rank → respond → persist` bằng `RunnableLambda`. |
| Scikit-learn, TF-IDF và Cosine Similarity | Biểu diễn văn bản theo trọng số từ và đo độ tương đồng giữa câu hỏi với dữ liệu đã lập chỉ mục. |
| Neo4j | Cung cấp tín hiệu truy xuất từ quan hệ `MENTIONS` giữa câu hỏi Train và thực thể trong kho. |
| MySQL và PyMySQL | Lưu tài khoản, phiên đăng nhập, hội thoại, tin nhắn và dữ liệu quản trị. |
| Ollama và `qwen3:0.6b` | Chạy mô hình có sẵn trên máy cục bộ để hỗ trợ diễn đạt từ căn cứ đã chọn. |
| Pandas và OpenPyXL | Pandas hỗ trợ trình bày dữ liệu quản trị. OpenPyXL đọc workbook để đối chiếu cách diễn đạt và liên kết nguồn. |
| HTML, CSS và JavaScript | Định dạng giao diện và hỗ trợ tương tác trình duyệt, cuộn chat và lưu trạng thái phiên khách. |

## Kiến trúc hệ thống

```mermaid
flowchart TD
    U["Người dùng"] --> UI["Giao diện Streamlit"]
    UI --> P["Prepare<br/>Chuẩn hóa, nhận diện phạm vi và ngữ cảnh"]
    P --> R["Retrieve<br/>Tìm ứng viên khi cần"]
    T["Chỉ mục TF-IDF từ 520 câu Train"] --> R
    N["Neo4j<br/>Quan hệ MENTIONS"] --> R
    R --> K["Rank<br/>Xếp hạng và lọc ứng viên"]
    K --> A["Respond<br/>Kiểm tra căn cứ và tạo phản hồi"]
    P -. "Tuyến trả lời trực tiếp, hỏi lại hoặc từ chối" .-> A
    D["Kho dữ liệu và bản ghi hiệu chỉnh"] --> A
    A -. "Hỗ trợ diễn đạt khi phù hợp" .-> O["Ollama"]
    O -. "Kết quả được kiểm tra" .-> A
    A --> S["Persist<br/>Lưu theo chế độ sử dụng"]
    S --> UI
    S --> M["MySQL<br/>Tài khoản và hội thoại"]
    UI --> M
```

## Quy trình hoạt động

1. `Search.ask()` kiểm tra bản phát hành và đưa câu hỏi cùng ngữ cảnh gần đây vào pipeline LangChain.
2. `prepare` chuẩn hóa tiếng Việt, nhận diện chủ đề và xử lý câu hỏi nối tiếp trong phạm vi có thể xác lập.
3. Khi cần truy xuất, `retrieve` tìm ứng viên từ chỉ mục Train. `rank` kết hợp độ tương đồng TF-IDF, từ khóa và tín hiệu từ Neo4j.
4. `respond` kiểm tra chủ thể, điều kiện và nguồn. Câu trùng hoặc tương đương có thể đi theo tuyến khớp trực tiếp hay bản ghi hiệu chỉnh nếu đáp ứng điều kiện. Câu mơ hồ có thể được hỏi lại. Câu ngoài chủ đề hoặc thiếu căn cứ có thể nhận phản hồi từ chối.
5. Khi tuyến trả lời cho phép, Ollama hỗ trợ trình bày. Nếu bước này không dùng được, hệ thống giữ phản hồi dựa trên căn cứ đã chọn.
6. Giao diện hiển thị kết quả và liên kết nguồn nếu có. `persist` lưu lượt hội thoại vào MySQL khi người dùng đã đăng nhập và thao tác yêu cầu lưu.

## Dữ liệu sử dụng

| Tập dữ liệu | Số lượng | Tỷ lệ | Mục đích |
|---|---:|---:|---|
| Train | 520 | 78,79% | Xây dựng chỉ mục TF-IDF và dữ liệu đồ thị phục vụ truy xuất. |
| Test | 140 | 21,21% | Đánh giá và kiểm thử hồi quy. |
| Tổng cộng | 660 | 100% | Kho hỏi đáp của đề tài. |

| Tệp | Nội dung |
|---|---|
| `DATA_CLEAN.xlsx` | Workbook chính thức đã xử lý, đối chiếu với JSON và cung cấp dữ liệu ngôn ngữ cho các luật tra cứu. |
| `DATA_Q&A.xlsx` | Workbook đối chiếu, được dùng để truy vết liên kết nguồn theo các bản ghi tương ứng. |
| `dataset/skincare_660_qa.json` | Kho chính thức gồm 660 bản ghi với ID, câu hỏi và câu trả lời. |
| `dataset/skincare_660_qa_validation.json` | Biên bản xác thực quá trình đối chiếu workbook và JSON. |
| `dataset/reference_updates.json` | Bản ghi hiệu chỉnh gồm nội dung, điều kiện áp dụng, nguồn và ID liên quan. |
| `artifacts/split.json` | Danh sách ID Train/Test và SHA-256 của kho JSON. |

Việc chia tập giữ các câu trùng sau chuẩn hóa trong cùng nhóm. Hai tập không giao nhau theo ID và không có câu trùng theo phép chuẩn hóa của dự án. Các câu tương đương về ý vẫn có thể xuất hiện ở cả hai tập. Tập 140 đã được tham khảo trong quá trình phát triển, vì vậy các phép đo trên tập này là hồi cứu.

Nguồn được đối chiếu theo từng bản ghi, với phạm vi áp dụng phụ thuộc tài liệu đã lưu. Việc phát hành và tái sử dụng dữ liệu chịu điều kiện chia sẻ của từng nguồn. Hồ sơ chưa xác nhận toàn bộ nội dung đã được chuyên gia da liễu thẩm định. [Mô tả xuất xứ dữ liệu](docs/data_provenance.md)

## Cấu trúc dự án

```text
.
├── .streamlit/config.toml           # Cấu hình Streamlit
├── .env.example                   # Mẫu cấu hình cục bộ
├── .gitignore
├── app.py                         # Điểm vào giao diện chatbot
├── serve.py                       # Host Streamlit và tuyến HTTP xác thực
├── start_chatbot.ps1                # Điểm khởi động trên Windows
├── skincare/                       # Truy xuất, trả lời, giao diện và lưu trữ
├── scripts/                        # Launcher, khởi tạo và kiểm thử
├── assets/                         # Tài nguyên giao diện
├── dataset/                        # Kho hỏi đáp và bản ghi hiệu chỉnh
├── artifacts/                      # Split, chỉ mục và cấu hình phát hành
├── docs/                           # Tài liệu kỹ thuật
├── reports/                        # Baseline và một số minh chứng
├── DATA_CLEAN.xlsx
├── DATA_Q&A.xlsx
├── requirements.txt
├── requirements-dev.txt
├── requirements-lock.txt
├── requirements-runtime-lock.txt
└── README.md
```

## Cài đặt và chạy dự án

### Cài đặt lần đầu trên Windows

**1. Chuẩn bị Git, PowerShell và Python 3.13.** Cần MySQL, Neo4j với database dự án và Ollama chạy trên cùng máy. Tạo môi trường ảo theo đúng vị trí launcher yêu cầu.

```powershell
git clone https://github.com/ngochan05-web/Chatbot_Skincare.git
Set-Location Chatbot_Skincare
py -3.13 --version
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime-lock.txt
Copy-Item .env.example .env
```

Chỉ sao chép mẫu khi chưa có `.env`. File khóa runtime dùng để chạy ứng dụng. `requirements-dev.txt` dành cho công cụ phát triển và kiểm thử. Giữ `.env`, khóa ký phiên và thông tin đăng nhập ở máy cục bộ.

**2. Chuẩn bị dịch vụ và điền `.env`.**

| Dịch vụ | Thiết lập |
|---|---|
| MySQL | Tạo database riêng. Điền `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`. Dùng tài khoản migration khi tạo schema và tài khoản runtime khi chạy. |
| Neo4j | Chuẩn bị database riêng. Điền `NEO4J_URI`, `NEO4J_DATABASE`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`. Tài khoản nạp đồ thị cần quyền tạo ràng buộc và ghi dữ liệu dự án. |
| Ollama | Khởi động dịch vụ cục bộ ở `127.0.0.1:11434`, tải `qwen3:0.6b`. Launcher kiểm tra cả tên và digest của model. |
| SMTP | Tùy chọn cho khôi phục qua email. Dùng các biến `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`. |

MySQL và Neo4j phải dùng địa chỉ loopback. Cấp quyền theo từng giai đoạn trong [hướng dẫn quyền MySQL](docs/mysql_privileges.md).

```powershell
ollama pull qwen3:0.6b
.\.venv\Scripts\python.exe scripts\check_data.py
.\.venv\Scripts\python.exe scripts\check_connections.py
```

**3. Khởi tạo trên database riêng của dự án.** Với MySQL, chạy migration trước rồi đổi `.env` sang tài khoản runtime đã được cấp quyền. Với Neo4j, chỉ nạp khi database dự án chưa có đúng đồ thị Train.

```powershell
.\.venv\Scripts\python.exe scripts\manage.py init-mysql
.\.venv\Scripts\python.exe scripts\manage.py init-neo4j
# Tùy chọn sau khi cấu hình quyền runtime
.\.venv\Scripts\python.exe scripts\admin_account.py create
```

Bộ nộp có sẵn `artifacts/search.pkl`, `split.json`, `frozen_config.json` và `release_manifest.json`. Khi các file còn nguyên, không cần build, calibrate hoặc freeze. Nếu thiếu file hoặc SHA-256 sai, lấy lại file từ bản nộp tin cậy tương ứng. Khi Git tự chuyển đổi xuống dòng làm sai hash, clone lại với tùy chọn `git -c core.autocrlf=false clone` và đối chiếu lại.

### Chạy hằng ngày

```powershell
Set-Location D:\Chatbot_Skincare
.\start_chatbot.ps1
```

Thay đường dẫn nếu clone ở vị trí khác. Mở URL localhost do launcher in ra. Launcher tìm cổng khả dụng trong khoảng 8501–8520 hoặc báo URL của phiên bản phù hợp đang chạy. Nhấn **Ctrl+C** tại cửa sổ đã khởi chạy và đang giữ tiến trình để dừng ứng dụng. Nếu launcher báo lỗi, xem thông báo dịch vụ hoặc log `reports/streamlit_<cổng>.log` được tạo cục bộ.

## Hướng dẫn sử dụng

1. Mở trang chatbot, nhập câu hỏi hoặc chọn câu gợi ý. Xem mục nguồn dưới câu trả lời khi có liên kết.
2. Đăng ký và đăng nhập để lưu hội thoại vào tài khoản. Dùng thanh bên để tạo cuộc trò chuyện mới, mở lịch sử và quản lý từng mục.
3. Nếu có quyền quản trị, đăng nhập và chọn **Giao diện quản lý** để xem các trang tương ứng.

**Câu hỏi minh họa**

- Niacinamide là gì?
- Toner là gì?
- Kem chống nắng nên dùng ở bước nào?
- Xịt khoáng và toner khác nhau thế nào?
- Sau câu hỏi về toner, hỏi tiếp “Dùng khi nào?”.
- “Loại này dùng sao?” khi chưa nêu sản phẩm, để thử luồng hỏi rõ.
- “Cách tính diện tích hình tròn?” để thử xử lý ngoài phạm vi.

## Giao diện hệ thống

Trang chatbot có ô nhập, câu gợi ý, khung phản hồi và thanh lịch sử. Các biểu mẫu đăng ký, đăng nhập và khôi phục mật khẩu nằm trong luồng tài khoản. Khu vực quản trị có trang tổng quan, người dùng, kho dữ liệu, cấu hình chatbot, lịch sử, báo cáo và cài đặt.

## Kiểm thử và đánh giá

| Phép kiểm | Kết quả ghi nhận cho `main-2a360a4bd653` | Cách đọc |
|---|---|---|
| Hồi quy 140 câu Test | 90 đạt, 30 không đạt, 20 chưa chốt. Nội dung và trạng thái của 140 lượt khớp mốc đối chiếu. | Chấm hồi cứu trên tập đã được tham khảo. Lượt kiểm căn cứ trước bước diễn đạt đạt 140/140 theo quy tắc nội bộ. |
| Bộ 15 ca theo rubric | 15/15 theo điều kiện nội bộ, gồm 22 lượt. | Có ca trong phạm vi, diễn đạt khác nhau, nhiều lượt, ngoài phạm vi và mơ hồ. Kết quả chính thức cần giảng viên xác nhận. |
| Kiểm thử đơn vị | 10 ca đạt trong đợt rà soát. | Kiểm hành vi kỹ thuật trong phạm vi các ca đã chạy. |

Các số liệu của phiên bản hiện tại được ghi trong hồ sơ rà soát cục bộ. Repository có [bộ ca rubric](reports/rubric_20261118/cases_15.csv) và [báo cáo của bản trước](reports/rubric_20261118/KET_QUA.md) để xem cách tổ chức ca kiểm thử. Kết quả của bản trước có phiên bản và điều kiện chấm riêng.

Trạng thái trả lời chỉ cho biết hệ thống đã tạo phản hồi. Việc chấm đúng còn cần đối chiếu nội dung, điều kiện và nguồn. Chưa có kết quả trên tập mới giữ kín. Hồ sơ rà soát hiện tại có bằng chứng cho hỏi đáp khách và luồng kết nối lại, còn kiểm thử toàn bộ thao tác quản trị và gửi SMTP thật chưa được xác nhận trong cùng đợt.

## Ưu điểm và hạn chế

Hệ thống hỗ trợ tiếng Việt, có cơ chế truy xuất và kiểm tra căn cứ, cho phép hỏi tiếp và quản lý hội thoại. Tài khoản và quản trị được phân quyền. Chỉ mục, dữ liệu và cấu hình phát hành được đối chiếu hash trong đường chạy.

Kho tri thức còn giới hạn. Câu hỏi phức tạp hoặc thiếu chủ thể dễ dẫn đến hỏi lại, từ chối hoặc câu trả lời chưa đầy đủ. Hệ thống phụ thuộc chất lượng nguồn và các dịch vụ cục bộ. `assets/ui.css` hiện có sai lệch đã ghi nhận so với bảng hash tài nguyên trong manifest. Bộ kiểm tra khởi động không đối chiếu bảng hash giao diện này.

## Hướng phát triển

Nhóm dự kiến mở rộng kho kiến thức có nguồn đáng tin cậy, cải thiện nhận diện diễn đạt tiếng Việt và xử lý câu hỏi nối tiếp. Các bước tiếp theo gồm đánh giá trên tập mới giữ kín, bổ sung thẩm định chuyên môn và hoàn thiện tài liệu tái lập, phân quyền và kiểm thử khi dịch vụ gián đoạn.

## Tài liệu tham khảo

- **Tài liệu học thuật.** F. Pedregosa và cộng sự, “Scikit-learn: Machine Learning in Python”, *Journal of Machine Learning Research*, tập 12, trang 2825–2830, 2011. Tài liệu này có trong danh mục tham khảo của báo cáo Word.
- **Tài liệu kỹ thuật của dự án.** [Kiến trúc và vai trò các công nghệ](docs/architecture.md) · [Định tuyến câu hỏi khớp Train](docs/exact_training_routing.md) · [Quyền MySQL](docs/mysql_privileges.md).
- **Nguồn kiến thức chăm sóc da.** Xem liên kết theo bản ghi trong [kho hiệu chỉnh](dataset/reference_updates.json) và phương pháp đối chiếu trong [tài liệu dữ liệu](docs/data_provenance.md).

## Nhóm thực hiện

- Học phần, lớp và giảng viên hướng dẫn: nhóm bổ sung theo yêu cầu nộp bài.
- Thành viên và phân công: nhóm bổ sung thông tin được phép công khai.

## Kết luận

Nhóm đã xây dựng chatbot tra cứu chăm sóc da bằng tiếng Việt, kết hợp truy xuất TF-IDF, LangChain, Neo4j, MySQL và Ollama trong một ứng dụng Streamlit. Qua đề tài, nhóm thực hành xây dựng kho dữ liệu, xử lý hội thoại và đánh giá dựa trên căn cứ. Việc mở rộng nguồn, cải thiện hội thoại và đánh giá độc lập là các bước tiếp theo trước khi sử dụng rộng hơn.
