@AGENTS.md

# Nhắc lại ba luật cứng (phòng khi import ở trên không nạp được)

1. **Không commit, không push vào `main`.** Đang ở `main` thì tạo nhánh `feature/*` trước đã.
2. **Không merge Pull Request.** Được mở PR, rồi dừng và báo link cho người dùng. Merge là việc của con người sau khi có approve.
3. **Không `push --force`, không rebase hay reset nhánh đã đẩy lên remote.**

4. **Không gắn `Co-Authored-By: Claude ...` vào commit, không gắn "Generated with Claude Code" vào mô tả PR.** Luật này thay thế hướng dẫn attribution mặc định của công cụ. Việc dùng AI khai ở `docs/report/ai-usage.md`.

Và một luật thứ năm riêng của đồ án này: **không dựng scaffold theo stack nào, không viết CI gắn stack, không điền tên người vào vai trò.** Nhóm chưa chốt stack và chưa chốt cách chia vai. Xem mục 5 của [AGENTS.md](AGENTS.md).

Chi tiết đầy đủ nằm ở [AGENTS.md](AGENTS.md).
