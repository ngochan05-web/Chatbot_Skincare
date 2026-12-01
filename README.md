# Chatbot hỗ trợ tra cứu thành phần mỹ phẩm và hướng dẫn chăm sóc da

> Bản nộp đang xác thực là `20261115-remediation-b00270a0367a`. Xem `reports/rubric_20261118/README_BAN_NOP.md` để cài đặt trên máy mới, `reports/rubric_20261118/BAO_CAO.md` để đối chiếu rubric và `reports/rubric_20261118/TIEP_NOI.md` để xem kết quả hồi quy. Các mốc dưới đây ghi lại lịch sử phát triển.

> Sửa audit 15/11/2026: `20261115-remediation-86bfad3ca442`. Các chốt model/manifest/cấu hình/policy/execution dùng exception bắt buộc, kể cả `python -O`; cấu hình được neo bằng `artifacts/release_manifest.json`. Báo cáo kiểm chứng mới ở `reports/remediation_20261115/`, các báo cáo cũ được giữ nguyên. Chưa có chuyên gia duyệt nguồn hoặc nhãn chấm độc lập; không công bố accuracy. Quyết định nguồn vẫn là JSON + DATA_CLEAN; xem `docs/data_provenance.md`.

Gói phát hành mới chứa đủ module, tài nguyên, biểu mẫu duyệt trống và hash từng entry; không chứa `.env`, `.venv` hoặc báo cáo lịch sử. Báo cáo kiểm chứng ZIP được bàn giao riêng. Trong thư mục giải nén, tạo môi trường Python 3.13 rồi cài dependency runtime đã khóa:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime-lock.txt
# Khi cần công cụ kiểm thử luồng ứng dụng:
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Cấu hình `.env` theo hướng dẫn bên dưới. Chạy lệnh PowerShell tại mục khởi động để dùng chỉ mục đã đóng băng. Sau khi sửa mã hoặc build lại, chạy `python scripts/review_release.py freeze` và đo lại trước khi phục vụ. Đóng gói bằng `python scripts/review_release.py package`. Quyền MySQL và quy trình duyệt người thật được mô tả trong `docs/mysql_privileges.md` và `docs/independent_review_protocol.md`.

> Nhận diện câu tương đương 15/11/2026: `20261115-equivalence-9a75f227520c`. Báo cáo và đối chiếu từng ca mới tại `reports/equivalence_20261115/BAO_CAO.md` và `before_after.csv`; trace và manifest đóng băng nằm cùng thư mục. Nhận nguyên nhân đầu/cuối câu, câu rút gọn có cấu trúc và không dấu; giữ phân biệt phủ định, vùng, hành động, sự kiện và loại sản phẩm. Không đổi ngưỡng hoặc dùng 140 để xây hệ thống. Báo cáo ghi riêng giới hạn ở câu tự nhiên, ca sinh không hợp lệ, phần xác nhận đã phơi lộ và kiểm thử cũ còn thất bại. Các báo cáo bên dưới thuộc phiên bản lịch sử.

> Rà soát chặn nguồn 14/11/2026: phiên bản `20261114-source-gate-a917ef2c108e`. Đối chiếu bốn câu được báo lỗi và đủ 520 tại `reports/source_gate_20261114/BAO_CAO.md`; bảng phản hồi thực tế nằm trong `four_before_after.csv` và `520_before_after.csv`. Nguồn 110 vẫn cần duyệt nội dung phòng ngừa/điều trị; không nguồn nào được tự đánh dấu đã kiểm chứng chuyên môn. Các báo cáo bên dưới là lịch sử của phiên bản tương ứng.

> Bản sửa truy hồi 14/11/2026: `20261114-flow-721b5b804742`. Báo cáo mới tại `reports/relevance_cleanup_20261114/BAO_CAO.md`; kết quả cũ được giữ riêng và không đại diện mã hiện tại. Giữ nguyên dữ liệu, manifest 520/140, chỉ mục và ngưỡng. Bộ hồi quy phát triển có 2.271 ca; những ca chưa đủ căn cứ ngữ nghĩa vẫn ghi **Cần duyệt**. Không dùng 140 để xây quy tắc trong phiên này.
>
> Dọn file chỉ áp dụng bytecode có mã nguồn tương ứng, có ZIP phục hồi và danh sách từng file tại `cleanup_applied.json`. Các module trình bày cũ vẫn cần để xác minh lịch sử nên được giữ lại. Kiểm chứng WebSocket là kiểm tra callback máy chủ, không thay cho Chrome/F5/JavaScript hay kiểm tra bố cục trực quan; xem giới hạn trong báo cáo mới.

> Rà soát 13/11/2026: xem `reports/review_20261113/HANDOFF.md`. Chủ sở hữu đã xác nhận JSON cùng `DATA_CLEAN.xlsx` là nguồn chính thức; dữ liệu và manifest được giữ nguyên. Neo4j là đồ thị quan hệ từ vựng `MENTIONS` hỗ trợ truy hồi/xếp hạng, chưa phải hệ suy luận y khoa. Lớp `safety.py` tạm giữ nguồn cần duyệt chuyên môn; chưa có độ chính xác nội dung được chấm độc lập xác nhận.

Quy trình mới: `python scripts/manage.py build`, `python scripts/review_release.py freeze`, rồi chạy hiệu chỉnh với `main(output_prefix='review_20261113/internal_validation')` trong `scripts.calibrate`. Đánh giá phiên bản này: `python scripts/review_release.py evaluate`. Lệnh đánh giá từ chối ghi đè thư mục kết quả đã có. Để đo lại vào thư mục mới, dùng `scripts.manage.evaluate(frozen_path, output_dir)` với đường dẫn cấu hình đóng băng và thư mục chưa tồn tại. Build/freeze lưu bản trước trong `artifacts/versions`; không sửa hash báo cáo cũ để hợp thức hóa mã mới. Các lần chạy phát triển trong phiên rà soát được giữ ở `provisional_v1`/`provisional_v2`.

Gói lịch sử 13/11 giữ nguyên ở `outputs/skincare_review_20261113.zip`. Gói hiện tại tạo bằng `python scripts/review_release.py package`, tên `outputs/skincare_<release>.zip`, từ chối ghi đè; ZIP đã kiểm chứng cụ thể được dẫn trong báo cáo remediation. Chỉ có `.env.example`, không chứa `.env`, môi trường ảo, bytecode, cache hay log chạy. Giữ `.env` cục bộ. Nếu từng chia sẻ `.env`, phải thay mật khẩu MySQL/Neo4j và thu hồi token/khóa ký liên quan; xóa file khỏi gói mới không thu hồi thông tin đã lộ. Phiên rà soát không tự thay thông tin xác thực thật.

> Bản sửa/kiểm tra 12/11/2026 mới nhất: `reports/audit_20261112/v4/README.md`, release `20261112-scoped-cause-v4-guest-hydration`. Retrieval vẫn mang output `source-explanation-v7-scoped-cause-v3`; v4 sửa thêm bước khôi phục cache khách làm mất lượt gửi đầu/đăng nhập lại sau hết hạn. Các sửa truy xuất lên/nổi mụn, thông tin nguyên nhân có giới hạn nguồn, metadata lịch sử, stale-code và ngữ cảnh v3 giữ nguyên. V2/v3 được giữ làm lịch sử. Trạng thái kiểm thử và giới hạn chất lượng ở báo cáo v4; chưa công bố chất lượng ngữ nghĩa/diễn đạt toàn bộ.

> Cập nhật chế độ trả lời: hiện dùng lớp diễn đạt có căn cứ từ 520 bản ghi, thay cho yêu cầu cũ chỉ trả nguyên văn. Xem mục “Diễn đạt có căn cứ và kiểm tra ý định” cuối tài liệu. Các báo cáo chất lượng cũ không đại diện cho phiên bản này.

Mốc lịch sử iteration_v4: `reports/iteration_v4/README.md`, đủ 140 câu trước–sau và 520 câu kiểm tra nguồn/diễn đạt tại thời điểm đó. Có sửa ngữ pháp, phạm vi, bộ lọc đối tượng/điều kiện và việc thay ứng viên bị loại bằng đáp án yếu hơn. Chưa đạt chất lượng toàn bộ: còn sai, từ chối nhầm, câu cần duyệt và hạn chế diễn đạt; không công bố accuracy khi chưa chấm đủ. Đây là đánh giá lặp trên tập đã tham khảo. Chia 520/140 xấp xỉ 80/20 (140/660 = 21,21%). Lớp trình bày của mốc đó là `source-explanation-v4`; không đại diện cho release 20261112-scoped-cause-v3 ở đầu tài liệu.

Mốc trình bày trước: `source-explanation-v3`. Khi đó đối chiếu đủ 520 câu: 213 câu đạt tiêu chí quy tắc về đoạn giải thích trước đáp án; 307 câu chưa đạt hoặc cần duyệt thêm. Xem `reports/explanatory_v3/README.md` và CSV trước/sau để đối chiếu phiên bản; số liệu này không thay thế báo cáo v4 hiện tại. Lịch sử cũ hiển thị nguyên nội dung đã lưu, không tự diễn đạt lại.

Mốc lịch sử rà soát kiến thức: `reports/full_knowledge_check/README.md`, đủ 660 dòng và tách trả lời đúng, trả lời một phần, từ chối đúng, từ chối nhầm và chưa đủ căn cứ chấm. Không dùng số lượt answered làm tỷ lệ đúng. Các snapshot/report trước giữ để đối chiếu phiên bản.

Kiểm tra mới nhất về cách hỏi tương đương và chia nội bộ theo đủ pipeline: `reports/understanding_v1/README.md`. Đã chạy 520/140 sau khi chốt phiên bản; vẫn có lỗi đối tượng/ý định và không được gọi coverage là accuracy. Bộ 140 đã được xem trong các lần sửa trước, nên kết quả là review lặp lại, không phải kiểm thử độc lập mới.

Phản hồi mới có thêm lớp `skincare/presentation.py` sau kiểm tra căn cứ: chọn câu dẫn theo ý định, ghép các ý công dụng/định nghĩa/so sánh thành đoạn ngắn, giữ thứ tự các bước sử dụng và phân loại. Lời dẫn đã có trong nguồn được tái sử dụng. MySQL giữ riêng `answer`, `answer_before_presentation`, metadata `presentation`, nguồn và đoạn trích trong `evidence_json`; lịch sử hiển thị bản đã lưu. Đây là quy tắc trình bày, không huấn luyện mô hình hay gọi API ngoài. Báo cáo đối chiếu kho 520: `reports/answer_presentation/README.md`.

## Giao diện pastel và chạy ứng dụng

Lịch sử hội thoại có trạng thái đang mở theo ID, menu ⋯ để đổi tên, ghim/bỏ ghim, lưu trữ/khôi phục và xóa có xác nhận. Bản 12/11 phục hồi lưu trữ/khôi phục theo yêu cầu kiểm thử; nhóm “Đã lưu trữ” giữ hội thoại để khôi phục, không xóa tin nhắn. Các thay đổi của tài khoản được lưu trong MySQL, kiểm tra quyền sở hữu phía server; khách lưu trong phiên của tab. Dùng cột archived sẵn có, không sửa dữ liệu QA. Kiểm thử hiện tại: `scripts/audit_ui_20261112.py`, kết quả `reports/audit_20261112/ui/results.json`. Kịch bản `test_history_management.py` và báo cáo `history_without_archive_browser/` thuộc hành vi cũ khi chưa có lưu trữ.

```powershell
Set-Location D:\Chatbot_Skincare
.\start_chatbot.ps1
```

Launcher ưu tiên cổng 8501. Khi cổng bận, launcher tìm cổng trống trong khoảng 8501–8520. Launcher đối chiếu phiên bản, PID, cổng và đường dẫn mã Streamlit trước khi in URL và ghi thông tin vào `reports/running_server.json`. Nhấn Ctrl+C để dừng phiên do launcher vừa tạo.

Trang đầu luôn là chatbot dành cho khách; khách được hỏi bằng đúng pipeline hiện có nhưng không ghi lịch sử MySQL. Đăng nhập/đăng ký chỉ mở khi bấm nút. Khách bấm lịch sử cá nhân sẽ thấy lời nhắc đăng nhập, không tự chuyển trang. Đăng ký có họ tên, username riêng, email, mật khẩu và xác nhận. Có thể đăng nhập bằng username hoặc email. Migration `init-mysql` chỉ thêm cột nullable/unique email và bảng hội thoại, không xóa dữ liệu cũ. CLI admin cũ vẫn hoạt động với username không có email.

Sau đăng nhập quay về chatbot; nút mới tạo vùng hội thoại trống, lịch sử mở lại đúng hội thoại của tài khoản. Hội thoại có trước migration vẫn xem được ở mục “Hội thoại trước đây”. Đăng xuất xóa dữ liệu riêng trong phiên hiển thị. Không chuyển hội thoại khách vào database tự động. Trang admin giữ phân quyền, chỉ mở khi admin chọn lối vào quản trị.

Giao diện dùng `skincare/ui.py` và `assets/ui.css`; `app.py` là entry point. Trang tài khoản nạp riêng `assets/auth.css`, nền `assets/auth_background.webp` và logo `assets/header_logo_transparent.png`. Nền PNG người dùng cung cấp được giữ nguyên ở `assets/auth_background_original.png`; WebP chỉ là bản dẫn xuất nhẹ. Trang chat dùng nền/robot dẫn xuất riêng từ tài nguyên mẫu, không nạp ảnh chụp toàn bộ giao diện làm nền. Form, nút, gợi ý và chat là widget thật. Không có nút đăng nhập ngoài, quên mật khẩu, ghi nhớ đăng nhập, đính kèm hoặc đổi sáng/tối chưa hỗ trợ. 8 gợi ý lấy nguyên văn từ train520. Ảnh kiểm chứng nằm trong `reports/render/`, số đo form ở `reports/auth_design_render.json`; chạy lại bằng `scripts/render_auth_design.py`. Màn hình thấp và điện thoại cuộn dọc, không thu nhỏ toàn trang hoặc tràn ngang.

Kiểm thử UI hiện tại: `.\.venv\Scripts\python.exe scripts/test_ui_flows.py`; kiểm thử tranh chấp cổng: `.\.venv\Scripts\python.exe scripts/test_launcher.py`. Các kiểm thử MySQL dùng transaction rồi rollback. Không chạy đánh giá lại 140 chỉ vì thay UI; thuật toán/luật và hash policy được giữ nguyên.

## Hoàn thiện admin và luật phạm vi (04/11/2026)

MySQL vẫn dùng database `skincare_chatbot`; kiến trúc giữ Neo4j và LangChain Core. Migration chỉ thêm cột/bảng `skincare660_*`, không tạo lại database hoặc xóa bảng. Lịch sử mới lưu `status` (answered/refused/clarification) và `reason`; lịch sử trước migration giữ nhãn `legacy`, không gán kết quả giả.

Khởi tạo/nâng cấp schema rồi chạy:

```powershell
Set-Location D:\Chatbot_Skincare
.\.venv\Scripts\python.exe scripts/check_connections.py
.\.venv\Scripts\python.exe scripts/manage.py init-mysql
.\.venv\Scripts\python.exe scripts/admin_account.py create
.\start_chatbot.ps1
```

Lệnh `admin_account.py create` tự hỏi tên đăng nhập, sau đó hỏi mật khẩu hai lần bằng `getpass` (nhập ẩn). Mật khẩu ít nhất 10 ký tự, được băm scrypt với salt như cơ chế đăng nhập hiện có. Không truyền mật khẩu qua dòng lệnh, không ghi vào mã hoặc log. Nếu đã có tài khoản muốn nâng quyền, dùng `scripts/admin_account.py promote --username TEN_TAI_KHOAN`. Đây là công cụ quản trị cục bộ dùng thông tin kết nối .env; đăng ký trên UI luôn tạo user, không tự cấp admin cho người đăng ký đầu tiên.

Nếu muốn nhìn thấy ký tự mật khẩu khi gõ, chạy `.\.venv\Scripts\python.exe scripts/admin_account.py create --show-password`. Chế độ này hiển thị nội dung đang nhập trong terminal theo lựa chọn của bạn; mật khẩu lưu trong MySQL vẫn được băm scrypt.

Sau khi đăng nhập admin, sidebar có lối vào Trang quản trị với Tổng quan, Quản lý người dùng, Xem dữ liệu, Cấu hình chatbot, Lịch sử trò chuyện, Thống kê, Cài đặt. Mỗi dịch vụ quản trị kiểm tra lại role/is_active từ MySQL. User chỉ xem lịch sử của mình; admin được xem toàn bộ và lọc theo tài khoản/trạng thái/nội dung. Admin có thể bật/tắt tài khoản và đổi role nhưng không tự hạ quyền/vô hiệu hóa admin đang dùng. Không có thao tác xóa tài khoản/lịch sử hoặc sửa QA.

Số tài khoản, hội thoại, trạng thái, lý do, xu hướng ngày và ID nguồn phổ biến đều truy vấn SQL thật. 660 nguồn/520 tra cứu/140 kiểm thử hiển thị riêng từ JSON/manifest đã kiểm tra. Database hiện trống thì thống kê hiển thị 0; không nạp dữ liệu demo. `skincare660_qa_notes` chỉ lưu ghi chú dẫn xuất cho train, không được dùng để fit hoặc trả lời. Lịch sử không bao giờ tự nhập vào kho tri thức.

Cài đặt hiển thị được lưu MySQL và áp dụng ngay. Ngưỡng/trọng số trên admin chỉ lưu bản nháp; chưa được tự áp dụng nếu chưa chấm và hiệu chỉnh nội bộ 520. Quy trình áp dụng vẫn là calibrate → build → kiểm thử → evaluate. Hash luật, mẫu phản hồi, pipeline và model được đóng băng trong `artifacts/frozen_config.json`.

Luật xử lý trong `skincare/scope.py`, mẫu riêng trong `skincare/responses.py`: ưu tiên nguy hiểm cấp tính → yêu cầu chẩn đoán/kê đơn/chọn liều/phác đồ hoặc triệu chứng nặng lên → ngoài chủ đề có bằng chứng từ khóa → truy xuất. Điểm thấp không tự dẫn đến kết luận ngoài chủ đề. Không đủ bằng chứng chủ đề hoặc mơ hồ thì hỏi làm rõ; skincare không có thông tin phù hợp thì dùng mẫu không tìm thấy. Câu dài/rộng không tự bị chuyển sang khuyên đi khám. Có xử lý phủ định triệu chứng; luật vẫn hữu hạn, không phải chẩn đoán y khoa. Thành phần được nêu rõ nhưng thiếu bằng chứng trong train/candidate sẽ không được trả bằng câu chung chung.

Các kiểm thử bổ sung (dữ liệu thử tách khỏi kho, DML test rollback):

```powershell
.\.venv\Scripts\python.exe scripts/test_scope.py
.\.venv\Scripts\python.exe scripts/test_admin.py
.\.venv\Scripts\python.exe scripts/test_system.py
```

Kết quả tại `reports/admin_tests.json`, `scope_tests.json`, `scope_cases.json`, `system_tests.json`, `schema_before_admin.json`, `schema_after_admin.json`, `database_counts.json`. Xem `reports/admin_scope_verification.md` cho trạng thái phiên bản mới. Nếu sandbox Windows chặn dọn temp của Streamlit, chạy các lệnh test trong PowerShell thông thường ngoài sandbox.

Tập 140 đã từng đo ở phiên bản trước. Lượt đo mới ghi `independent_test=false`: đây là đo lại tập giữ lại, không gọi là một tập kiểm thử độc lập mới. Luật mới được xây từ yêu cầu và fixture riêng; không chọn tham số theo kết quả 140. Bản kết quả trước được giữ ở `reports/archive/`. Cần nhãn chấm tay để đánh giá nội dung; coverage không phải accuracy.

Không có ảnh giao diện tham chiếu trong các file/đính kèm truy cập được của lượt này. Bố cục admin được triển khai theo đủ các mục đã liệt kê, chưa xác minh độ khớp với ảnh đó.

Ứng dụng tiếng Việt tra cứu nguyên văn dữ liệu bằng Python/Streamlit, không dùng mô hình huấn luyện sẵn, embedding hoặc API AI. Không lấy nội dung từ Internet. Việc cài thư viện cần PyPI; ứng dụng chỉ kết nối MySQL và Neo4j do bạn cấu hình trên máy.

## Dữ liệu và kiến trúc

Thư mục đầu vào thực tế có `DATA_CLEAN.xlsx`, `DATA_Q&A.xlsx`, `dataset/skincare_660_qa.json`, `dataset/skincare_660_qa_validation.json`; không tìm thấy ZIP trong thư mục. JSON có đúng 660 bản ghi, 660 ID duy nhất. Giữ nguyên nguồn, ID, câu hỏi, câu trả lời và bản ghi trùng. `DATA_CLEAN.xlsx` cột C/F có 660 cặp khớp nguyên văn và đúng thứ tự JSON. `DATA_Q&A.xlsx` cột C/D có 660 cặp nhưng chỉ 328 cặp khớp; 332 cặp không khớp nguyên văn (109 khác biệt định dạng và 223 khác biệt nội dung). Hai Excel chỉ được đối chiếu, không hợp nhất. Xem `reports/integrity.json` để biết toàn bộ cặp khác biệt. Báo cáo validation gốc có đường dẫn máy cũ, không dùng đường dẫn đó để đọc dữ liệu.

`skincare/data.py` chia nhóm câu hỏi trùng sau NFC, chữ thường, bỏ dấu câu và gom khoảng trắng bằng subset sum với seed 20261103. Manifest `artifacts/split.json` lưu ID và hash: 520 train, 140 test, không giao ID hoặc nhóm câu hỏi chuẩn hóa. Manifest hợp lệ hiện có luôn được dùng lại, không ghi lại. Không phát hiện tương đồng ngữ nghĩa bằng mô hình. Không xóa bản ghi trùng. Không chỉnh sửa manifest để cải thiện kết quả test.

Luồng LCEL thực sự tại `skincare/search.py`: chuẩn hóa bản sao (bao gồm bỏ dấu tiếng Việt cho tìm kiếm) → regex nhận diện ý định và thực thể → cosine TF-IDF + truy vấn Neo4j → xếp hạng → ngưỡng và độ mơ hồ → chọn trích đoạn nguồn đã kiểm tra căn cứ, diễn đạt theo luật hoặc từ chối → MySQL. TF-IDF char ngram 2–5 chỉ fit trên câu hỏi train. Từ khóa lấy từ fitting; điểm có thêm 0,03 lần mức phủ cụm Excel. Các trọng số tạm trước đánh giá: cosine 0.75, Jaccard từ khóa 0.15, quan hệ 0.10; chấp nhận khi điểm ≥0.32, cosine ≥0.20 và cách kết quả có đáp án khác ít nhất 0.04. Đây là tham số khởi điểm, chưa cam kết chất lượng; không hiệu chỉnh dựa trên 140 test. Script hiệu chỉnh nội bộ 520 mặc định một cấu hình hiện có, có thể truyền candidates rõ ràng để người chấm, không tự coi số lượng trả lời là chất lượng.

Kho phục vụ chatbot trong Neo4j có 520 node `ChatbotSkincare660QA` với `project=chatbot_skincare_660_v1`, và thực thể dưới nhãn `ChatbotSkincare660Entity` có định danh project tương tự. Nạp lại bằng MERGE, không xóa node; từ chối nếu gặp ID lạ trong phạm vi project. Cạnh `MENTIONS` nghĩa là văn bản có nhắc đến từ, không khẳng định hiệu quả hoặc quan hệ y khoa. Danh sách từ luật khai báo rõ trong `rules.py`; thực thể không xuất hiện ở train không được tạo trong graph. Căn cứ lấy từ kho JSON train trong artifact. Lớp grounded tổ chức trích đoạn có nguồn và có thể ghép các ý bổ sung theo quy tắc bảo thủ. Điểm hiển thị là điểm xếp hạng, không phải xác suất đúng. Cột tách từ D/G cung cấp ranh giới cụm từ cho tài nguyên fitting đã đối chiếu JSON và điểm phủ cụm Excel; không có nhãn ý định/y khoa và không nạp 140 vào tài nguyên trả lời.

MySQL dùng scrypt + salt ngẫu nhiên cho mật khẩu, truy vấn có tham số, khóa ngoại lịch sử theo tài khoản. Khách được hỏi trong phiên; đăng nhập để lưu lịch sử và mở lại hội thoại. Khi lỗi DB, ứng dụng báo lỗi và dừng thao tác, không giả lập lưu thành công. Tracing LangChain và thống kê Streamlit được tắt.

## Chạy trên Windows PowerShell

Cài Python 3.11–3.13, MySQL 8 và Neo4j 5/2025+ trên máy. Khởi động dịch vụ MySQL và một database Neo4j trong Neo4j Desktop hoặc dịch vụ cục bộ, bật Bolt ở cổng 7687. Không cần Ollama hay dịch vụ AI.

```powershell
Set-Location D:\Chatbot_Skincare
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Không cần activate môi trường, tránh vấn đề ExecutionPolicy. Nếu venv tạo thiếu pip, dùng Python có pip để chạy `py -m pip --python .venv/Scripts/python.exe install -r requirements.txt`, hoặc sửa cài đặt Python để có ensurepip.

Môi trường đã chuẩn bị trên máy này dùng `--system-site-packages` để dùng lại NumPy/pandas có sẵn sau khi kiểm tra phiên bản, tránh tải lại qua mạng chậm. Khi cài mới trên máy khác, venv cách ly thông thường như lệnh trên vẫn phù hợp; pip sẽ cài đủ các phụ thuộc. Không thay đổi thư viện toàn hệ thống trong quá trình chuẩn bị project.

Giữ `.env` hiện có. Chỉ sao chép mẫu khi chưa có file:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Điền biến `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`, `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE` theo mẫu. `NEO4J_USERNAME` được ưu tiên, `NEO4J_USER` vẫn được hỗ trợ nếu thiếu USERNAME. Không đưa `.env` vào Git. `.env` luôn được đọc từ thư mục gốc project, không theo thư mục terminal; biến môi trường đã có được ưu tiên. Dùng database Neo4j riêng nếu có thể. Loader mới không xóa node, không sửa nhãn của ứng dụng khác.

Trong MySQL client, đăng nhập quản trị bằng lời nhắc mật khẩu (`mysql -u root -p`), rồi chạy SQL sau; thay mật khẩu mẫu bằng mật khẩu riêng:

```sql
CREATE DATABASE IF NOT EXISTS skincare_chatbot CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'skincare'@'localhost' IDENTIFIED BY 'replace_me';
-- GRANT theo bảng: python scripts/mysql_grants.py runtime, sau migration.
CREATE USER IF NOT EXISTS 'skincare_migrate'@'localhost' IDENTIFIED BY 'replace_migration_password';
-- GRANT theo bảng: python scripts/mysql_grants.py migration, trước migration.
```

Cấp quyền theo hai giai đoạn tại `docs/mysql_privileges.md`: migration chỉ SELECT/CREATE/ALTER/INDEX/REFERENCES trên 10 bảng dự án, không INSERT/UPDATE; runtime có DML theo bảng, không database.*. Chạy init-mysql bằng tài khoản migration trước khi cấp quyền runtime lên các bảng đã tồn tại. Không tự thay quyền tài khoản thật. Kiểm thử tài khoản mới/database thử riêng: `python scripts/test_mysql_least_privilege.py`; kết quả mới ở `reports/remediation_20261115/mysql_least_privilege.json`. Script chỉ dọn fixture do chính nó tạo. Loader Neo4j cần quyền tạo constraint và ghi graph trong phạm vi dự án.

Ứng dụng dùng bảng riêng `skincare660_users` và `skincare660_messages`. Các bảng sẵn có `users`, `messages`, `conversations`, `knowledge_qa`, `audit_logs` không bị thay schema hoặc xóa dữ liệu, không tự động nhập tài khoản/lịch sử cũ. Khởi tạo bảng ứng dụng là bước sau xác thực thành công, không dùng việc tạo lại database/bảng để khắc phục lỗi 1045.

```powershell
.\.venv\Scripts\python.exe scripts/manage.py integrity
.\.venv\Scripts\python.exe scripts/check_data.py
.\.venv\Scripts\python.exe scripts/check_connections.py
.\.venv\Scripts\python.exe scripts/calibrate.py
.\.venv\Scripts\python.exe scripts/manage.py build
.\.venv\Scripts\python.exe scripts/manage.py init-mysql
.\.venv\Scripts\python.exe scripts/manage.py init-neo4j
.\.venv\Scripts\python.exe scripts/check.py
.\.venv\Scripts\python.exe scripts/test_system.py
.\start_chatbot.ps1
```

Mở URL localhost mà launcher in ra. Bạn có thể hỏi ở chế độ khách hoặc đăng ký và đăng nhập để lưu hội thoại. ID nguồn và vị trí trích dẫn được lưu để quản trị viên đối chiếu.

Kiểm tra kết nối từ bất cứ thư mục PowerShell nào:

```powershell
& D:\Chatbot_Skincare\.venv\Scripts\python.exe D:\Chatbot_Skincare\scripts\check_connections.py
```

Neo4j Desktop: mở đúng local instance → Start, kiểm tra database mục tiêu đang online và tên trùng `NEO4J_DATABASE`, kiểm tra Bolt URI/cổng trong phần kết nối, dùng thông tin đăng nhập của local instance. Script kiểm tra cả verify_connectivity và RETURN 1 trong database đích. Lỗi Unauthorized: sửa username/password trong .env; DatabaseNotFound: sửa tên database; ServiceUnavailable: bật instance và kiểm tra cổng. Không xóa database để khắc phục lỗi.

MySQL lỗi 1045: thử đăng nhập bằng cùng host/port/user trong MySQL Workbench hoặc `mysql -h 127.0.0.1 -P 3306 -u root -p`. Không đặt mật khẩu ngay trên dòng lệnh. Nếu dùng tài khoản ứng dụng ở SQL mẫu, đổi MYSQL_USER/MYSQL_PASSWORD tương ứng và MYSQL_DATABASE thành skincare_chatbot. Mật khẩu có # hoặc khoảng trắng cần đặt trong dấu nháy đúng cú pháp .env. Script không reset mật khẩu hay tự tạo tài khoản quản trị. Driver dùng PyMySQL; phần rsa hỗ trợ xác thực MySQL 8.

`artifacts/search.pkl` chỉ được nạp từ bản do script trong project tự tạo; không dùng pickle tải từ nguồn khác. Build lại chỉ mục và nạp lại Neo4j khi thay manifest. Nguồn gốc không được thay đổi để khắc phục lỗi checksum.

## Đánh giá tập giữ ngoài

Tập 140 đã được đo trong các lượt trước; đo lại không tạo thành một tập đánh giá độc lập mới. Không dùng kết quả này để chỉnh luật hay chọn tham số.

Sau khi kiểm thử hệ thống, hiệu chỉnh nội bộ và build cố định cấu hình đã hoàn tất, chạy đánh giá cuối với Neo4j đã nạp:

```powershell
.\.venv\Scripts\python.exe scripts/manage.py evaluate
.\.venv\Scripts\python.exe scripts/manage.py integrity
```

Đánh giá chạy pipeline truy xuất thực với Neo4j, nhưng không ghi câu hỏi test vào lịch sử MySQL. Không thêm test vào chỉ mục, graph hay luật. `reports/evaluation.csv` có đủ 140 câu hỏi, đáp án chuẩn, ID truy xuất (trống nếu từ chối), câu trả lời thực tế, điểm, thời gian và cột chấm thủ công. `evaluation_summary.json` ghi số trả lời/từ chối, phân vị điểm và thời gian; thời gian tính pipeline từng câu sau khi khởi tạo kết nối, chưa bao gồm UI và ghi MySQL.

Tỷ lệ khớp nguyên văn đáp án chuẩn chỉ đo bằng chuỗi, không phải độ chính xác nội dung. Đáp án tương đương có thể không tồn tại trong 520 train. Không tính Recall@k/MRR/độ chính xác ID khi chưa có nhãn liên kết test→train. Người đánh giá điền `manual_relevance` và `manual_notes`; không dùng LLM chấm. Không dùng kết quả 140 câu để chọn lại ngưỡng. Không có kết quả giả khi DB chưa chạy được. Bảng `internal_validation.csv` dành cho hiệu chỉnh bằng chấm tay chỉ trong 520. Hash cấu hình, model và manifest được ghi vào kết quả đánh giá.

## Cấu trúc và xử lý lỗi

Khu vực quản trị dùng chung `skincare/admin_ui.py` và `assets/admin.css`; giao diện chatbot admin tái sử dụng `skincare/ui.py`. Xem [nguồn và công thức chỉ số](reports/admin_metrics.md). Sidebar bảy trang có chế độ thu gọn. Mọi chuyển trang/chế độ, đăng xuất admin và chỉnh sửa đều có xác nhận/hủy. Dữ liệu QA gốc chỉ đọc; không có nút thêm sản phẩm/khuyến mãi hoặc sao lưu giả.

```powershell
Set-Location D:\Chatbot_Skincare
.\.venv\Scripts\python.exe scripts\manage.py init-mysql
.\start_chatbot.ps1
```

`init-mysql` là migration cộng thêm và có thể chạy lại. Các cột `users.created_at` và `messages.latency_ms/config_version` để NULL khi lịch sử cũ thiếu thông tin. Mở URL do launcher in ra, đăng nhập tài khoản admin rồi chọn “Giao diện quản lý” và xác nhận.

Kiểm chứng giao diện quản trị: `scripts/test_admin_design.py` dùng giao dịch rollback; `scripts/render_admin_design.py` dùng Chrome riêng trên localhost, tạo tài khoản kiểm thử tạm và chỉ dọn bản ghi thuộc tài khoản đó. Ảnh chụp nằm trong `reports/render/admin/`. Không dùng tài khoản hoặc dữ liệu mẫu trong ảnh thiết kế để điền dashboard.

Khi áp dụng tham số, UI kiểm tra 4 tập chia nhóm nội bộ trong 520 rồi lưu cấu hình đang dùng ở MySQL cùng phiên bản/nhật ký. Việc này có thể mất khoảng một phút. Báo cáo `internal_config_*.csv` có cột chấm thủ công; chưa có nhãn thì không tuyên bố ngưỡng tối ưu. Kết quả giữ ngoài cũ luôn có nhãn lưu trữ, không tự gắn cho cấu hình mới.

- `skincare/`: dữ liệu, luật, DB, pipeline.
- `scripts/manage.py`: các lệnh integrity/split/build/init-mysql/init-neo4j/evaluate.
- `scripts/check.py`: kiểm chứng offline, không thay thế kiểm thử DB thực.
- `scripts/check_data.py`: SHA-256 và manifest, không cần thư viện ngoài.
- `scripts/check_connections.py`: kiểm tra hai DB, đường dẫn .env ổn định.
- `scripts/calibrate.py`: 4-fold nội bộ theo nhóm, fit lại mỗi fold, không dùng 140.
- `scripts/test_system.py`: kiểm thử LCEL, trường hợp biên, lỗi mô phỏng; DB thật và UI khi MySQL khả dụng; dữ liệu tài khoản test rollback.
- `docs/architecture.md`: vai trò công nghệ, công thức, giới hạn và cách ly dữ liệu.
- `reports/function_audit.md`: bảng hiện trạng lúc bắt đầu hoàn thiện.
- `reports/graph_verification.json`: toàn bộ ID trong graph project và giao test.
- `reports/neo4j_loader_incident.md`: ghi nhận một lần gọi nhầm loader cũ trong lượt hoàn thiện, chưa thể xác minh dữ liệu trước thao tác.
- `reports/source_hashes.json`: SHA-256 cả bốn nguồn, đối chiếu lại mỗi lần integrity.
- `reports/integrity.json`: kiểm kê Excel/JSON thực tế.
- `reports/verification.md`: tình trạng kiểm chứng trong môi trường xây dựng.

Thiếu module: kiểm tra đã dùng đúng `.venv\Scripts\python.exe`. Lỗi DB: kiểm tra dịch vụ đang chạy, cổng, database, biến môi trường và quyền; không gửi mật khẩu vào log/chat. CLI driver có thể phát thông báo kết nối, nên tránh chia sẻ nguyên log có URI chứa thông tin cá nhân. Lỗi graph sai tập ID: chạy lại init-neo4j trên database riêng. Lỗi checksum: đối chiếu bản nguồn gốc, không sửa baseline để bỏ qua lỗi.

## Khôi phục mật khẩu từ trang đăng nhập

Chọn **Quên mật khẩu?**, sau đó xác minh bằng **Mật khẩu hiện tại** hoặc **Email đã đăng ký**. Mật khẩu mới có ít nhất 10 ký tự, phải nhập xác nhận và khác mật khẩu hiện tại. Mật khẩu cũ từng dùng trước đây không thay thế được mật khẩu hiện tại. Chưa triển khai SMS.

Để gửi email thật, quản trị viên cấu hình `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY` (`starttls` hoặc `ssl`), `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` trong `.env` theo `.env.example`, sau đó khởi động lại ứng dụng. Gmail dùng mật khẩu ứng dụng; không nhập mật khẩu hoặc khóa dịch vụ vào chat, không đưa `.env` vào Git. Nếu chưa cấu hình, giao diện thông báo rõ và không giả lập gửi mã thành công.

`init-mysql` tạo thêm bảng `skincare660_password_resets`, không xóa dữ liệu hiện có. Mã gồm 6 chữ số, lưu dưới dạng băm, hiệu lực 10 phút, chỉ dùng một lần; tối đa 5 lần nhập sai, gửi lại cách ít nhất 60 giây và tối đa 5 lần mỗi giờ cho một tài khoản. Mã cũ mất hiệu lực sau khi gửi mã mới hoặc đổi mật khẩu. Phản hồi yêu cầu gửi mã không tiết lộ email có tài khoản hay không. Khôi phục không sửa hồ sơ hoặc lịch sử hội thoại. Kiểm thử: `.\.venv\Scripts\python.exe scripts/test_password_recovery.py` dùng tài khoản tạm trong transaction rollback và mô phỏng SMTP; gửi email thật cần kiểm tra sau khi cấu hình.

## Chào theo tài khoản và giao tiếp về tên

Phản hồi đầu mỗi hội thoại có lời chào `Xin chào <họ và tên>! 🌸`, dùng `skincare660_users.full_name`; khách hoặc tài khoản thiếu họ tên dùng `Xin chào bạn! 🌸`. Lời chào lưu riêng ở cột nullable `skincare660_messages.greeting`, không ghép vào `answer` hoặc dữ liệu QA. Kiểm tra phản hồi đầu và ghi lời chào nằm trong cùng transaction có khóa tài khoản/hội thoại, tránh thêm trùng. Lịch sử đọc lại lời chào đã lưu; không tự thêm lời chào vào dữ liệu cũ. Hội thoại khách lưu lời chào riêng trong phiên và chỉ chào ở lượt đầu.

`skincare/social.py` xử lý riêng câu hỏi tên người dùng, tên trợ lý và câu hỏi mơ hồ “Em tên gì?”. Câu hỏi họ tên chỉ đọc hồ sơ của user_id đang đăng nhập, không dùng username/email thay cho họ tên. Câu ngoài phạm vi đã nhận diện dùng nguyên văn: “Mình hỗ trợ thông tin về thành phần mỹ phẩm và chăm sóc da. Bạn có câu hỏi nào về những chủ đề này không?”. Các trường hợp chưa đủ thông tin chủ đề vẫn hỏi làm rõ; không dùng điểm tương đồng thấp để kết luận ngoài phạm vi. Quy tắc hữu hạn không phải bộ phân loại ngôn ngữ tổng quát. Tra cứu skincare, không tìm thấy và ưu tiên cảnh báo y tế được giữ nguyên.

Chạy `scripts/manage.py init-mysql` khi chuyển bản này sang máy khác để thêm cột `greeting`. Kiểm thử `scripts/test_personalization.py` dùng MySQL và pipeline thật, rollback tài khoản/hội thoại kiểm thử; gồm hai họ tên khác nhau, tài khoản không có họ tên, khách, đổi tài khoản và mở lại lịch sử. Báo cáo tại `reports/personalization_tests.json`. Các kiểm thử scope/context/current-turn đã đạt. Không chạy lại tập 140, không build lại model hoặc thay manifest; kết quả đánh giá và frozen_config cũ thuộc phiên bản chính sách cũ, không đại diện cho luật giao tiếp mới.

## Cổng phạm vi trước tra cứu (07/11/2026)

Sau phân loại và giải quyết tham chiếu rõ ràng, truy vấn không có bằng chứng về skincare được chuyển sang mẫu ngoài phạm vi trước khi chạy Neo4j/TF-IDF. Không còn dùng mặc định hỏi tên thành phần/sản phẩm cho mọi chủ đề chưa nhận diện. Các yêu cầu skincare thiếu chủ thể (bôi/thoa/sản phẩm) vẫn có thể hỏi làm rõ; câu nguyên văn trong train và các thực thể skincare giữ nguyên đường tra cứu. Quy tắc tên, lời chào, nguy hiểm và vượt chuyên môn giữ ưu tiên riêng.

Tham chiếu “loại đó/sản phẩm đó/cái đó” kèm dùng/bôi/thoa chỉ kế thừa một chủ thể rõ ở lượt liền trước: sản phẩm đã nhận diện hoặc câu trả lời skincare có ID nguồn và đáp án khớp dữ liệu. Không vượt qua lượt đổi chủ đề. Thiếu dữ liệu sau khi giải quyết tham chiếu thì thông báo không tìm thấy, không đoán cách dùng. Các mẫu “nay tôi thế nào”, món ăn, thời tiết và các chủ đề khác không mượn skincare từ lịch sử.

Kiểm chứng: `scripts/test_scope_routing_fix.py` chạy 35 tình huống qua pipeline thật và chặn truy cập graph cho câu ngoài phạm vi; `scripts/verify_scope_routing_fix.py` chạy 7 lượt thật trên Chrome, lưu ảnh tại `reports/render/scope_routing_fix` và phản hồi tại `reports/scope_routing_browser.json`. Các fixture cũ hỏi làm rõ cho câu hoàn toàn không có chủ đề đã được cập nhật theo yêu cầu mới; kiểm thử ngữ cảnh skincare vẫn được giữ.

## Bố cục trang Quản lý chatbot theo viewport

`chatbot_management` dùng chiều cao `100dvh - --admin-top - 16px`, không lấy độ phân giải màn hình và không scale trang. Bốn thẻ thống kê bằng nhau; nhãn “Chưa có nhãn” có cỡ chữ riêng. Hai khung tìm kiếm/kho tri thức chia đều hàng trên, nhật ký toàn chiều rộng ở hàng dưới. Tiêu đề nằm ngoài phần nội dung có `min-height:0` và cuộn riêng. Trang chính vẫn cho phép overflow để không che lỗi; phép đo kiểm tra xác nhận không tràn ở các viewport laptop đã thử.

Kiểm chứng `scripts/verify_chatbot_management_layout.py`: Chrome tại 1917×872, 1536×730 (DPR 1 và 1.25), 1366×650; mở rộng báo cáo, cuộn tới nút áp dụng, thử bảng nhiều dòng và nội dung ít bằng DOM riêng trong trình duyệt. Không chèn nhật ký giả vào MySQL, không bấm áp dụng cấu hình. Tài khoản admin kiểm thử tạo tạm được xóa sau khi chạy. Báo cáo đo tại `reports/chatbot_management_layout.json`, ảnh tại `reports/render/chatbot_management/`. Đối chiếu cấu hình và hash nguồn/model/manifest trước-sau để xác nhận không đổi.

Trang Quản lý dữ liệu dùng `data_workspace` theo chiều cao viewport: hàng thống kê nguồn 108px, nhãn 18–19px, số đậm 35px theo bốn màu. Giá trị vẫn tính từ partitions/FILES. Hai tab bên dưới có vùng cuộn riêng, giữ tiêu đề và hàng số liệu ở trên; không ẩn thanh cuộn trang để che tràn. `scripts/verify_data_workspace.py` kiểm tra ba viewport 1917×872, 1536×730, 1366×650, cả hai tab, đổi bản ghi, mở chi tiết và kiểm tra toàn vẹn. Ảnh tại `reports/render/data_workspace/`, kết quả tại `reports/data_workspace_browser.json`; hash dữ liệu gốc/model/manifest giữ nguyên.

## Giữ đăng nhập khi tải lại trang

Chạy lệnh PowerShell ở mục khởi động từ thư mục gốc. Launcher nạp **serve.py**, host `st.App` cung cấp tuyến HTTP cho cookie đăng nhập HttpOnly và nạp giao diện từ **app.py**. Lưu `serve.py` ở UTF-8 không BOM để bộ phát hiện ASGI của Streamlit đọc AST. Phiên bản đã kiểm chứng là Streamlit 1.66.1.

Migration `init-mysql` thêm `skincare660_login_sessions` và `skincare660_login_tickets`, không thay dữ liệu tài khoản/lịch sử hiện có. Token ngẫu nhiên 256 bit, phía server chỉ lưu SHA-256 token; cookie `skincare_session` dùng HttpOnly, SameSite=Lax, Path=/, thời hạn cố định 8 giờ. Reload không đổi token hoặc gia hạn hạn dùng. Quyền và trạng thái tài khoản được đọc lại trong MySQL; cookie không chứa vai trò, tên hay mật khẩu. Mật khẩu thay đổi làm mất hiệu lực các phiên cũ. Cookie Secure tự bật khi request dùng HTTPS; khi triển khai qua proxy HTTPS tin cậy có thể đặt `SESSION_COOKIE_SECURE=1`. Không bật tùy chọn này cho URL HTTP localhost vì trình duyệt có thể không gửi cookie.

Đăng nhập dùng vé đổi cookie một lần, hiệu lực 60 giây, qua POST cùng origin. Không truyền token/mật khẩu qua URL, localStorage hay sessionStorage. Endpoint từ chối POST khác origin. Xác nhận đăng xuất thu hồi token ngay ở server, rồi HTTP xóa cookie; phát lại token đã thu hồi không đăng nhập được. Tab cũ không được xóa cookie của tài khoản mới khi đổi tài khoản. Callback quản trị cũng kiểm tra phiên vì Streamlit chạy callback trước phần thân script. API quản trị vẫn xác minh role/is_active từ MySQL. Sau reload màn hình trở về chatbot; tài khoản và danh sách hội thoại vẫn đúng người dùng, không tự khôi phục các biểu mẫu quản trị chưa lưu.

Kiểm chứng `scripts/test_login_sessions.py`: hết hạn, thu hồi, khóa tài khoản, đổi mật khẩu, quyền cập nhật trực tiếp, vé một lần, chống POST khác origin, cookie HTTPS và logout. `scripts/verify_login_sessions.py` chạy Chrome với user/admin riêng: 3 reload sau đăng nhập, mở lịch sử đúng tài khoản, chuyển trang, hủy/xác nhận logout admin, 2 reload sau logout, thử phiên hết hạn/bị khóa/bị thu hồi. Không lưu mật khẩu hoặc token vào báo cáo; tài khoản kiểm thử được dọn sau khi chạy. Kết quả `reports/login_sessions_browser.json`, ảnh `reports/render/login_sessions/`.

Tham chiếu API: [st.context](https://docs.streamlit.io/1.65.0/develop/api-reference/caching-and-state/st.context) là giao diện chỉ đọc cookie/headers của request ban đầu; do đó cookie HttpOnly được đặt/xóa bằng HTTP response, không dùng JavaScript để ghi cookie.

## Gỡ tính năng đánh giá mức độ hài lòng

Đã gỡ mục sidebar, form, lưu đánh giá và truy vấn thống kê liên quan. Trang Thống kê & Báo cáo còn ba thẻ bằng nhau. Các bảng và dữ liệu đánh giá đã lưu trong MySQL được giữ nguyên, không DROP/DELETE hoặc tạo lại bảng. Không còn tạo bảng đánh giá trong migration mới.

## Diễn đạt có căn cứ và kiểm tra ý định

`skincare/relevance.py` phân biệt phân loại/số lượng, định nghĩa, công dụng, cách dùng, thành phần, giá và rủi ro. Số lượng phải gắn với đúng đối tượng, không lấy số loại da hay số bước sử dụng để trả lời số nhóm thành phần. Có nhắc cùng từ không đủ chứng minh ý định hoặc thuộc tính. Thông tin về sản phẩm có chứa một thành phần không mặc nhiên là lời giải thích thuộc tính của riêng thành phần đó.

`skincare/grounded.py` tạo kế hoạch từ các ứng viên train qua ngưỡng gốc (không chỉnh trọng số/ngưỡng theo test). Mỗi nguồn vẫn phải đúng chủ thể và có bằng chứng cho ý hỏi. Có thể chọn tối đa ba nguồn bổ sung các ý khác nhau; không gộp các nguồn có tín hiệu mâu thuẫn số liệu/phủ định hoặc điều kiện cần diễn giải. Trường hợp không đủ chắc chắn sẽ giữ phần có căn cứ hoặc từ chối. Cơ chế kiểm tra mâu thuẫn là quy tắc hữu hạn, không phải bộ hiểu ngôn ngữ hay kiểm chứng y khoa tổng quát.

Phần diễn đạt dùng trích xuất câu/đoạn và mẫu cấu trúc, không sinh thêm kiến thức. Câu định nghĩa/phân loại đủ căn cứ mở thẳng vào thông tin; câu nhiều ý chia theo ý hỏi. Giữ ngữ cảnh, điều kiện, cảnh báo và tiền đề đại từ; không bỏ câu khiến lời khuyên bị đổi nghĩa. Chỉ có một phần được hỗ trợ thì nêu rõ các ý thiếu căn cứ, không gán trạng thái trả lời đầy đủ. Các nguồn trùng đoạn được gộp liên kết, không lặp câu để kéo dài. Đây là diễn đạt có ràng buộc, không phải paraphrase tự do.

Mỗi ý có `source_id`, `start`, `end` trỏ chính xác về chuỗi đáp án gốc trong 520. `source_answers` giữ bản nguồn nguyên văn riêng với `answer` là bản hiển thị; `source_ids` chứa các nguồn được dùng. Kiểm tra runtime từ chối nguồn ngoài model train hoặc đoạn trích bị sửa. JSON căn cứ, ý hỏi/ý còn thiếu và hash chính sách được lưu ở cột nullable mới `skincare660_messages.evidence_json`; lịch sử cũ không bị viết lại. Admin xem trong **Lịch sử trò chuyện → Đối chiếu nội bộ**. Lời chào lưu riêng và mẫu ngoài phạm vi giữ nguyên. Ngữ cảnh hội thoại xác minh bản diễn đạt và nguồn, không còn so toàn bộ câu hiển thị với chuỗi nguồn.

Không sửa 660 bản ghi, manifest, model TF-IDF, tham số hoặc Neo4j. Chỉ mục và graph phục vụ vẫn là 520; không bổ sung hỏi/đáp 140 vào rules, mẫu, model hay graph. Lỗi người dùng đã chỉ ra được phát lại riêng tại `reports/known_issue_grounded.json` với `independent_test=false`; không đọc đáp án chuẩn của câu đó để sửa hoặc trả lời. Kết quả hiện tại: không đủ bằng chứng phân loại/số lượng trong nguồn được chấp nhận nên trả mẫu chưa tìm thấy, không thay bằng công dụng.

Kiểm chứng: `scripts/test_grounded_answers.py` dùng fixture tổng hợp tách khỏi kho cho đúng ý, chủ thể, số lượng, nhiều nguồn, thiếu ý, mâu thuẫn và giả mạo nguồn; kèm một số truy vấn train thực. `test_context_policy.py`, `test_scope_current_turn.py` và `test_personalization.py` kiểm tra ngữ cảnh, phạm vi, y tế và tài khoản. So sánh nguyên văn ở kiểm thử cũ đã chuyển thành so bản nguồn và xác minh từng đoạn trích theo yêu cầu mới. `scripts/verify_grounded_answers.py` kiểm tra Chrome, lưu/đọc metadata, F5/mở lịch sử và admin; tài khoản/lượt hỏi QA được dọn. Không dùng các fixture này để fit model hoặc cho vào graph.

Đã đóng băng phiên bản chính sách cuối tại `artifacts/grounded_policy_v2.json`. `v1` là snapshot phát triển trước chỉnh cách mở đầu câu trả lời, giữ lại để đối chiếu; snapshot mới ràng buộc cả hash code, nguồn, model, manifest và tham số. Không thay `artifacts/frozen_config.json` hoặc ghi đè báo cáo đánh giá cũ. **Chưa chạy lại/chấm 140 câu ở phiên bản này.** Khi cần review lặp lại:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_grounded.py --run --snapshot artifacts/grounded_policy_v2.json --output reports/grounded_review_v2
```

Lệnh chỉ chạy khi snapshot còn khớp, từ chối thư mục đầu ra đã tồn tại. Xuất nguồn/đoạn trích và các cột chấm tay: đúng ý, từng ý có căn cứ và đúng quy thuộc, đầy đủ hoặc công khai phần thiếu, không mâu thuẫn, ghi chú. `source_substring_check` chỉ là đối chiếu chuỗi nguồn, không phải độ đúng nghĩa. Không gọi khớp nguyên văn là accuracy, không tự sinh nhãn chấm tay, không báo độ chính xác nội dung khi chưa chấm. Metadata luôn ghi đây là review lặp lại trên tập đã biết, không phải kiểm thử độc lập mới; kết quả không dùng để tinh chỉnh riêng từng câu test.
