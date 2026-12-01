# Quyền MySQL theo bảng dự án

Không cấp DML trên `database.*` nếu database dùng chung. `skincare/privileges.py` liệt kê đủ 10 bảng dự án và các quyền runtime theo câu SQL đang dùng. Migration chỉ cần SELECT, CREATE, ALTER, INDEX, REFERENCES trên các bảng này; không cần INSERT/UPDATE. Không tự đổi tài khoản đang dùng hoặc thu hồi quyền trong ứng dụng.

Quản trị viên tạo database và hai tài khoản riêng bằng mật khẩu riêng, sau đó:

1. In kế hoạch `python scripts/mysql_grants.py migration`. Rà lại đúng database/tài khoản, chạy các GRANT này bằng tài khoản quản trị.
2. Đặt MYSQL_USER/MYSQL_PASSWORD của migration, chạy `python scripts/manage.py init-mysql` hai lần để kiểm tra idempotence.
3. Sau khi bảng đã tồn tại, in `python scripts/mysql_grants.py runtime` và áp dụng bằng tài khoản quản trị. GRANT quyền runtime lên bảng chưa tồn tại có thể bị MySQL từ chối (1146); không gộp hai giai đoạn.
4. Chạy ứng dụng bằng tài khoản runtime. Không dùng tài khoản root để chứng minh quyền tối thiểu.

Các script in kế hoạch không sửa MySQL. Với tài khoản cũ đã có quyền rộng, cần kế hoạch chuyển đổi và kiểm tra quyền hiệu lực trước khi thu hồi quyền cũ; không tự REVOKE có thể gây mất truy cập ứng dụng khác.

`python scripts/test_mysql_least_privilege.py` tạo database và hai tài khoản ngẫu nhiên mới, chạy migration thật hai lần, register/login/update/delete/admin thật và thử từ chối SELECT/INSERT/UPDATE/DELETE trên bảng ứng dụng khác, ALTER/CREATE ngoài phạm vi. Nó chỉ dọn fixture đã tạo, không cấp lại quyền của tài khoản thật. Kết quả mới: `reports/remediation_20261115/mysql_least_privilege.json`.
