# Kiến trúc và giới hạn

## Rà soát ngày 13/11/2026

Neo4j hiện là đồ thị quan hệ từ vựng `MENTIONS` hỗ trợ truy hồi/xếp hạng. Chưa có quan hệ chuyên môn hoặc cơ chế suy luận y khoa được kiểm chứng. Loader so sánh toàn bộ tập cạnh, hỗ trợ `load(dry_run=True)`, chỉ xóa cạnh `MENTIONS` lỗi thời giữa hai nhãn và thuộc tính project của dự án; không xóa node hoặc dữ liệu ngoài phạm vi. Việc xóa cạnh thừa và MERGE cạnh mong đợi nằm trong cùng transaction.

Nguồn chính thức được chủ sở hữu xác nhận ngày 13/11/2026 là JSON hiện dùng cùng `DATA_CLEAN.xlsx`. Không chỉnh sửa 660 bản ghi hoặc manifest. Bảng khác biệt với `DATA_Q&A.xlsx` là chứng cứ đối chiếu, không phải lịch sử làm sạch được suy đoán.

`safety.py` bổ sung lớp tạm giữ các nguồn có dấu hiệu nội dung điều trị/y khoa hoặc nguy cơ, ghi lý do `clinical_review_required`. Đây là sàng lọc từ khóa thận trọng, có thể từ chối nhầm và bỏ sót; chưa có bác sĩ duyệt toàn bộ dữ liệu. Câu không bị gắn cờ vẫn chưa được công nhận an toàn. Danh sách rà soát 140 nằm riêng, không được engine đọc.

Cấu hình hiện tại là `artifacts/frozen_config.json`, neo bằng `artifacts/release_manifest.json`; chạy `python scripts/review_release.py evaluate`. Snapshot `reports/review_20261113/frozen_config.json` thuộc lịch sử, không được tự dùng để chứng minh mã hiện tại. Lệnh cũ dùng cấu hình cũ sẽ bị từ chối khi hash khác. Không cập nhật hash trong báo cáo đánh giá cũ. 140 câu đã được tham khảo trong quá trình phát triển trước đây, nên lần chạy mới không phải kiểm thử độc lập. Chưa có độ chính xác nội dung được người chấm độc lập xác nhận.

## UI pastel và hội thoại khách

Entry point app.py chỉ cấu hình Streamlit và gọi main trong skincare/ui.py. CSS duy nhất assets/ui.css, hai ảnh nền trống được đọc nội bộ từ assets; không có call ảnh/font/API ngoài. UI route chat/login/register/admin được lưu riêng trong session, route đầu mặc định chat. Form input có draft riêng để giữ nội dung khi chuyển qua lại; sau login/logout xóa trạng thái riêng và password draft. Không dùng toàn ảnh screenshot giao diện để giả widget.

Khách gọi Search.ask(persist=False), lưu question/result trong session; tài khoản gọi cùng Search.ask và context db.in_conversation để bước persist LCEL gắn conversation_id vào MySQL. ContextVar tránh dùng biến toàn cục chung giữa session. DB kiểm tra user_id sở hữu conversation khi đọc và ghi. New chat xóa lựa chọn hiện tại, không xóa hội thoại cũ; cuộc hội thoại DB mới được tạo khi gửi câu đầu. Legacy messages conversation_id NULL vẫn được lọc theo user_id. Không chuyển lịch sử khách vào DB tự động.

Migration thêm full_name/email nullable cho tài khoản cũ, unique email chuẩn hóa casefold, conversation_id nullable cho messages và bảng skincare660_conversations. Public registration yêu cầu rõ username thay vì sinh từ họ tên. Login chọn email khi identity chứa @, còn username giữ cơ chế case-sensitive hiện có. Không đổi cơ chế scrypt hoặc role.

Mỗi event gửi được đặt request UUID; pending pop trước khi xử lý và giữ danh sách handled trong session, tránh lặp khi rerun. Enter/nút gửi dùng st.chat_input gốc; gợi ý dùng on_click cùng hàng đợi. Nội dung gợi ý lấy nguyên văn từ train, không lấy test hoặc tạo câu mới. Luật, TF-IDF, Neo4j, trả lời/refusal giữ nguyên; không đánh giá lại holdout chỉ do đổi UI.

Launcher start_chatbot.ps1 gọi Python .venv và scripts/launch_chatbot.py: bind thử 8502–8520, kiểm tra child process và health, gặp xung đột thì thử tiếp. Không dừng listener hiện có. scripts/start.ps1 chỉ chuyển tiếp, không còn launcher cố định 8501 thứ hai.

## Phiên bản admin và xử lý phạm vi

Pipeline LCEL thực tế: `prepare` (chuẩn hóa bản sao, regex, phân loại phạm vi) → `retrieve` (cosine và Neo4j cho tra cứu hợp lệ) → `rank` → `respond` (ngưỡng, khoảng cách điểm, bằng chứng thành phần) → `persist` (MySQL, status/reason). Các nhánh emergency/professional/outside dừng truy xuất kiến thức nhưng vẫn đi qua persist. Thiếu thông tin skincare và chủ đề không rõ được xử lý sau truy xuất; chỉ có điểm thấp không đủ để gán ngoài chủ đề.

Mẫu phản hồi ở responses.py, hoàn toàn riêng với dataset. Scope rules không đọc Excel/JSON test hoặc lịch sử; evidence_tokens chỉ được rút từ phần fit của mỗi fold/train. Nhận diện nguy hiểm có kiểm tra câu phủ định và câu hỏi kiến thức giả định; không dùng độ dài câu hỏi làm căn cứ chuyển khám. Luật hữu hạn vẫn có thể bỏ sót diễn đạt hoặc hiểu sai ngữ cảnh; không có chức năng chẩn đoán.

MySQL migration ở schema.py chỉ thêm role/is_active cho tài khoản, status/reason cho hội thoại và ba bảng settings/admin_audit/qa_notes riêng. Không xóa hoặc sửa cặp QA. Dòng lịch sử cũ không có nhãn được giữ legacy. Đăng ký public chỉ tạo user; admin được cấp qua CLI cục bộ. Mỗi thao tác admin kiểm tra lại quyền và trạng thái từ DB; thay role/khóa tài khoản có hiệu lực ở lần thao tác kế tiếp. Cài đặt hiển thị áp dụng thật, cấu hình retrieval trên UI chỉ là draft cần hiệu chỉnh train trước khi build. Notes và lịch sử không tham gia tri thức.

Trang admin hoạt động cả khi Neo4j không kết nối để xem thống kê MySQL/kiểm tra cấu hình; trang chatbot hiện vẫn yêu cầu kiểm tra graph khi mở bộ truy xuất. Nếu Neo4j không truy cập được, UI báo lỗi, không giả lập câu trả lời từ kho. Có đủ bảy mục: tổng quan, người dùng, dữ liệu, cấu hình, hội thoại, thống kê, cài đặt. Số QA lấy riêng từ nguồn/manifest, số hoạt động lấy từ SQL thật, không nạp mẫu.

Lượt đánh giá phiên bản này sử dụng lại 140 holdout đã đo; report đánh dấu independent_test=false. Không dùng nội dung holdout để thiết kế scope rules; fixture ngoài chủ đề, nguy hiểm và phân quyền chỉ nằm trong script test. Báo cáo cũ được lưu archive. Không suy diễn chất lượng từ coverage hoặc điểm cosine.

| Công nghệ | Vai trò thực tế |
|---|---|
| Streamlit | UI tiếng Việt, đăng ký/đăng nhập/đăng xuất, hội thoại và nguồn, lịch sử riêng tài khoản |
| LangChain Core | `RunnableLambda` ghép LCEL: prepare → retrieve → rank → respond → persist |
| Python/Unicode/regex | Chuẩn hóa bản sao, bỏ dấu khi tìm, luật ý định và nhận diện cụm từ; không dùng mô hình tách từ |
| scikit-learn | TF-IDF char_wb ngram 2–5, cosine; vocab và IDF fit đúng tập xây dựng |
| Neo4j | Lưu ID train và thực thể có nhắc trong văn bản; truy vấn MENTIONS thật khi tra cứu |
| MySQL/PyMySQL | Tài khoản băm scrypt với salt, lịch sử theo user_id, SQL tham số |
| JSON/Excel | Nguồn gốc bất biến. Runtime đọc cột tách từ Excel, chỉ nhận dòng fitting đã đối chiếu JSON; không nạp 140 vào reply resources |

Luồng: câu hỏi → NFC/chữ thường/bỏ dấu câu/gom khoảng trắng/bỏ dấu tiếng Việt trên bản sao → regex ý định/thực thể → TF-IDF cosine + từ khóa + Neo4j → điểm tổng hợp → ngưỡng và độ mơ hồ → nguyên văn một câu trả lời hoặc mẫu từ chối → lưu MySQL.

Xếp hạng: `0.75*cosine + 0.15*Jaccard_từ_khóa + 0.10*tỷ_lệ_thực_thể_truy_vấn_khớp + 0.03*mức_phủ_cụm_Excel`. Cụm thực thể khớp theo ranh giới từ trong câu hỏi/câu trả lời train; không có suy diễn tác dụng, chống chỉ định hay quan hệ y khoa. Jaccard dùng từ có tần suất tài liệu 2..80% trên phần fit. Neo4j chỉ chứa các từ luật thực sự xuất hiện ở train.

Ngưỡng tạm: điểm ≥0.32, cosine ≥0.20, khoảng cách với kết quả có đáp án khác ≥0.04. Hai bản ghi có cùng đáp án không được coi là mơ hồ chỉ vì ID khác. Hai đáp án khác nhau nhưng điểm gần nhau bị từ chối. Điểm không phải xác suất. Chưa có nhãn liên kết truy vấn với đáp án phù hợp nên không gọi cấu hình này tối ưu.

`calibrate.py` chia 4 fold nhóm câu hỏi trong 520 train, fit lại vocab/IDF/từ khóa, chỉ mục sản phẩm và cụm Excel chỉ từ fitting. Truy vấn Neo4j thật với allowed_graph_ids giới hạn fitting; verify đọc graph 520 để kiểm tra toàn vẹn nhưng không đưa validation vào tài nguyên trả lời của fold. Mặc định một cấu hình hiện có; có thể truyền candidates rõ ràng, không mặc định ba cấu hình. Số trả lời không nói lên chất lượng. Người chấm cần xác định candidate phù hợp/không phù hợp/không có đáp án trong kho của fold trước khi chọn trọng số/ngưỡng.

Sau khi cấu hình được cố định trong `artifacts/frozen_config.json`, tập 140 chỉ được dùng bởi script đánh giá, không dùng để sửa luật hoặc fit. Kết quả đánh giá gắn hash model và manifest. Các bước điều chỉnh sau khi xem bảng 140 sẽ khiến cùng tập không còn là kiểm thử độc lập; phải ghi rõ nếu thực hiện. Không có Recall@k, MRR hoặc độ chính xác ID khi chưa có nhãn phù hợp.

Graph mới dùng nhãn `ChatbotSkincare660QA`/`ChatbotSkincare660Entity`, thuộc tính `project=chatbot_skincare_660_v1`, unique composite key `(project,id)` và `(project,key)`. Nạp bằng MERGE có thể chạy lại, không xóa dữ liệu. Nếu phát hiện ID ngoài manifest trong phạm vi project, dừng để kiểm tra thủ công. Không sử dụng các nhãn chung `SkincareQA`/`SkincareEntity` của loader cũ trong runtime mới.

Tài khoản MySQL dùng hai bảng riêng `skincare660_users`/`skincare660_messages`, không thay đổi bảng của ứng dụng cũ. UI lấy user_id từ kết quả đăng nhập, không cho nhập/chọn user_id khác. Lịch sử SQL luôn có WHERE user_id=%s; không dùng thông tin tài khoản từ prompt để đổi quyền. Lỗi DB không được đổi thành trả lời/lưu thành công. Kiểm thử tích hợp tạo hai tài khoản trong transaction và rollback, không dừng dịch vụ. Không dùng mock thành bằng chứng kết nối thật: mock chỉ kiểm chứng các đường lỗi.

Giới hạn: truy xuất ký tự/từ khóa có thể khớp từ nhưng sai ý; thiếu dấu, diễn đạt khác, phủ định và câu hỏi nhiều ý vẫn có thể gây sai. Hệ thống chỉ phản ánh dữ liệu gốc, không xác nhận độ đúng y khoa của dữ liệu; không tạo/ghép lời tư vấn mới. Lịch sử chỉ hiển thị cho tài khoản đang đăng nhập trong ứng dụng. Chưa có xác minh email, khôi phục mật khẩu, giới hạn đăng nhập hay cơ chế vận hành Internet. Mặc định bind localhost.

Kiểm tra phù hợp trước ngưỡng nằm trong `relevance.py`: cụm tên Latin được trích bằng regex chỉ từ phần fit; ứng viên phải có căn cứ cho tên được hỏi và loại thông tin như giá, thành phần, cách dùng. Một sản phẩm chỉ được liệt kê ở một dòng của danh sách nhiều sản phẩm không được dùng làm đáp án chi tiết về sản phẩm đó. Câu hỏi nguyên văn vẫn giữ hợp đồng QA gốc, kể cả bản ghi trùng. Đây là cổng bằng chứng từ vựng, không phải bộ phân loại ngữ nghĩa hoặc bảo đảm đúng mọi diễn đạt. Không có dữ liệu chi tiết thì từ chối thay vì tự bổ sung.

`Search.revision` gắn SHA chỉ mục và các file luật. Trước lượt hỏi, UI đối chiếu revision và đóng/tạo lại engine nếu đã đổi; không giữ engine cũ trong session sau build hoặc sửa luật. Lịch sử cũ không bị viết lại. Muốn kiểm tra bản sửa cần gửi câu hỏi mới; các câu trả lời sai đã lưu trước đó vẫn là lịch sử thực tế.
