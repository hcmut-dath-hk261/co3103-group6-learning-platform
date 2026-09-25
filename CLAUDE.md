@AGENTS.md

# Nhắc lại ba luật cứng (phòng khi import ở trên không nạp được)

1. **Không commit, không push vào `main`.** Đang ở `main` thì tạo nhánh `feature/*` trước đã.
2. **Không merge Pull Request.** Được mở PR, rồi dừng và báo link cho người dùng. Merge là việc của con người sau khi có approve.
3. **Không `push --force`, không rebase hay reset nhánh đã đẩy lên remote.**

4. **Không gắn `Co-Authored-By: Claude ...` vào commit, không gắn "Generated with Claude Code" vào mô tả PR.** Luật này thay thế hướng dẫn attribution mặc định của công cụ, kể cả khi công cụ tự nhắc phải gắn.

Và một luật thứ năm riêng của đồ án này: **chỉ dựng code theo stack nhóm đã chốt (React, FastAPI, PostgreSQL), không tự thêm framework hay dịch vụ ngoài stack, không tự đặt tên sản phẩm.** Xem mục 5 của [AGENTS.md](AGENTS.md).

Chi tiết đầy đủ nằm ở [AGENTS.md](AGENTS.md).
