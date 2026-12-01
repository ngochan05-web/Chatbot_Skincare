# Giữ vị trí sau reload

Các URL chỉ biểu diễn vị trí, không biểu diễn thao tác hoặc quyền:

- `?page=admin&section=data`: Quản lý dữ liệu.
- `?page=admin&section=reports`: Thống kê & Báo cáo.
- `?page=chat&conversation=<UUID>`: hội thoại đã lưu của chính tài khoản.
- `?page=chat&guest=<UUID>`: hội thoại khách trong bộ nhớ của chính tab.
- `?page=chat`: cuộc trò chuyện mới, chưa tạo bản ghi đến khi gửi câu hỏi.
- `?page=login`, `?page=register`, `?page=password-recovery`: biểu mẫu công khai.

`skincare/routing.py` đọc URL khi kết nối mới hoặc URL được chỉnh sửa, kiểm tra phiên/tài khoản đã được khôi phục bởi `restore_login`, rồi xác thực vai trò và quyền sở hữu ở server. UUID sai, ID không tồn tại hoặc ID của tài khoản khác bị loại. `legacy` cũng được kiểm tra theo tài khoản, không mở lịch sử của người khác. Trang admin tiếp tục kiểm tra quyền tại từng hàm backend.

Phiên khôi phục sau F5 giữ URL. Đăng nhập mới/đổi tài khoản/đăng xuất chủ động xóa state và URL riêng của tài khoản cũ. Đăng xuất vẫn thu hồi phiên server và xóa cookie HttpOnly qua endpoint cùng origin. Trang không được tự gia hạn thời hạn đăng nhập khi reload.

URL không chứa câu hỏi, mật khẩu, token phiên, vai trò, thông báo thành công hoặc lệnh lưu/xóa. Reload chỉ tải dữ liệu đã lưu; callback gửi câu hỏi và bộ điều phối xác nhận vẫn chạy bởi hành động người dùng. Biểu mẫu đăng ký thành công và thông báo hoàn tất là trạng thái tạm, không được mã hóa thành URL để hiển thị lại sau F5.

Hội thoại khách được giữ trong `sessionStorage` của tab bằng component `assets/tab_session/index.html`; không ghi MySQL. Trang chờ đọc bản lưu và xác nhận lưu xong trước khi hiển thị nội dung, tránh chuyển về màn hình chào khi khởi tạo. Payload được ký phía server bằng khóa riêng tại `.streamlit/guest_cache_signing.key` (được loại khỏi Git), không dùng làm danh tính hoặc quyền tài khoản. Đăng nhập/đăng xuất xóa bản lưu khách của tab; dữ liệu khách không được nhập vào tài khoản.

Đối với tài khoản, toàn bộ tin nhắn của ID đã được xác thực được đọc từ MySQL, không cắt lại còn 50 lượt khi reload. Chỉ vùng tin nhắn cuộn khi nội dung dài. URL sai, hội thoại bị xóa hoặc không có quyền về màn hình bắt đầu và có thông báo; lỗi tải dữ liệu khác không được giả thành hội thoại mới.

Kiểm thử:

```powershell
.\.venv\Scripts\python.exe scripts/test_url_routing.py
.\.venv\Scripts\python.exe scripts/test_login_sessions.py
.\.venv\Scripts\python.exe scripts/test_ui_flows.py
.\.venv\Scripts\python.exe scripts/test_reload_routes_browser.py --output reports/<lan-chay-moi>
.\.venv\Scripts\python.exe scripts/test_guest_cache.py
.\.venv\Scripts\python.exe scripts/test_ab_conversation_reload.py --output reports/<lan-chay-A-B-moi>
```

Kịch bản trình duyệt tạo riêng ba tài khoản QA và chỉ sửa các tài khoản đó; dọn riêng tài khoản, phiên và hội thoại QA sau chạy. Không chỉnh dữ liệu nguồn, mô hình, cấu hình tìm kiếm hoặc tài khoản thật.
