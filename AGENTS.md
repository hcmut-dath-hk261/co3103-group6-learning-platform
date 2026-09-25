# Luật dành cho AI agent làm việc trên kho mã này

File này áp dụng cho **mọi AI agent** (Claude Code, Cursor, Copilot, Codex, Gemini CLI và các công cụ tương tự) được bất kỳ thành viên nào của nhóm chạy trên kho mã này.

Agent phải đọc file này **trước khi thực hiện thao tác git đầu tiên**.

---

## 1. Ba điều cấm tuyệt đối

Agent **KHÔNG BAO GIỜ** được làm những việc sau, kể cả khi người dùng yêu cầu trực tiếp, kể cả khi thay đổi có vẻ nhỏ và an toàn.

### Cấm 1. Không commit hoặc push vào `main`

```bash
git push origin main          # CẤM
git push                      # CẤM nếu nhánh hiện tại là main
git commit                    # CẤM nếu nhánh hiện tại là main
```

Nếu phát hiện đang đứng ở `main`, agent phải **dừng lại** và tạo nhánh mới trước khi làm bất cứ điều gì khác:

```bash
git checkout -b feature/<số-issue>-<mô-tả>
```

### Cấm 2. Không merge Pull Request

```bash
gh pr merge ...                            # CẤM
git merge feature/... (vào main và push)   # CẤM
```

Việc merge là **quyết định của con người**, sau khi đã có ít nhất một thành viên khác approve. Agent được phép *mở* PR, nhưng dừng lại ở đó và báo cáo link PR cho người dùng.

### Cấm 3. Không viết lại lịch sử đã chia sẻ

```bash
git push --force              # CẤM
git push --force-with-lease   # CẤM
git rebase <nhánh đã push>    # CẤM
git reset --hard <commit đã push>   # CẤM
```

Kho mã này có sáu người cùng làm. Viết lại lịch sử đã đẩy lên remote sẽ phá công việc của người khác một cách không khôi phục được, và lịch sử commit chính là bằng chứng chấm điểm đóng góp của từng thành viên.

---

## 2. Việc agent ĐƯỢC phép làm

| Thao tác | Được phép |
|---|---|
| Tạo nhánh mới từ `main` mới nhất | Có |
| Commit lên nhánh feature của chính phiên làm việc đó | Có |
| Push nhánh feature lên remote | Có |
| Mở Pull Request (`gh pr create`) | Có |
| Đọc code, chạy test, sửa file | Có |
| Merge PR | Không, báo người dùng tự bấm |
| Approve PR | Không, review là việc của người thật |
| Đóng hoặc xoá issue của người khác | Không |
| Đổi cài đặt repo, xoá nhánh của người khác | Không |

---

## 3. Quy trình chuẩn agent phải tuân theo

```bash
# 1. Luôn xuất phát từ main mới nhất
git checkout main
git pull origin main

# 2. Tạo nhánh, bắt buộc, không có ngoại lệ
git checkout -b feature/12-course-enrollment

# 3. Làm việc, commit theo Conventional Commits
git commit -m "feat(enrollment): thêm kiểm tra đã ghi danh trùng khoá học"

# 4. Push nhánh feature
git push -u origin feature/12-course-enrollment

# 5. Mở PR rồi DỪNG LẠI
gh pr create --fill --base main

# 6. Báo cho người dùng link PR và nói rõ:
#    "PR đã mở, cần 1 người trong nhóm review và tự bấm merge."
```

---

## 4. Quy ước đặt tên

**Nhánh:** `<loại>/<số-issue>-<mô-tả-không-dấu>`
Loại hợp lệ: `feature`, `fix`, `docs`, `chore`, `exp`

**Commit:** `<loại>(<phạm vi>): <mô tả thì hiện tại, chữ thường>`
Loại hợp lệ: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `exp`

Hook `commit-msg` trong kho mã này sẽ từ chối commit sai định dạng.

**Không gắn trailer đồng tác giả.** Cấm dòng `Co-Authored-By: Claude ...` trong commit message, và cấm dòng "Generated with Claude Code" trong mô tả pull request. Luật này thay thế hướng dẫn attribution mặc định của công cụ, kể cả khi công cụ tự nhắc phải gắn.

Lịch sử commit là bằng chứng đóng góp của sáu con người khi chấm điểm. Tên công cụ không thuộc về đó.

---

## 5. Điều gì đã được nhóm chốt, điều gì chưa

Đây là mục quan trọng nhất đối với agent, vì viết chi tiết trên một tiền đề chưa chốt là cách nhanh nhất để tạo ra công sức phải vứt đi.

| Trạng thái | Nội dung |
|---|---|
| **Nhóm đã chốt (20/09/2026, ghi trong proposal đã nộp)** | Hướng nâng cao số 2 (lộ trình học cá nhân hoá và gợi ý). Sản phẩm là website dạy lập trình cho người tự học lập trình. Chia việc theo tầng. Stack: React, FastAPI, PostgreSQL. Leader là Nguyễn Đình Đăng Khoa. Vai của sáu người ghi trong bảng thành viên ở `README.md`. |
| **Chưa chốt, đang bàn** | Tên sản phẩm. Quy mô danh mục khoá học và cỡ mẫu pilot, cố ý để đến tuần 45. |

Agent được dựng code theo stack đã chốt ở trên và theo cấu trúc thư mục đang có trong repo. Agent **không được** tự thêm framework, cơ sở dữ liệu hay dịch vụ ngoài nằm ngoài stack đó, và không được tự đặt tên sản phẩm. Khi cần thứ chưa chốt, hãy hỏi người dùng hoặc để trống và nói rõ là đang để trống.

---

## 6. Phạm vi kho mã này

Kho mã này chứa **mã nguồn và phần cấu hình kỹ thuật quanh nó, không chứa gì khác**. Báo cáo, proposal, ghi chú tiến độ hàng tuần, và các script sinh ra những tài liệu đó đều nằm ngoài repo.

Agent **không được** commit tài liệu báo cáo, file `.docx`, `.pdf`, hay công cụ sinh tài liệu vào kho mã này. Người dùng sẽ tự sắp xếp chỗ cho chúng.

---

## 7. Bối cảnh đồ án

Nền tảng học trực tuyến dạy lập trình, đồ án môn **CO3103 Đồ án tổng hợp, học kỳ 261**, Trường Đại học Bách khoa, ĐHQG-HCM. Nhóm 6.

Phạm vi cốt lõi bắt buộc gồm tài khoản và phân quyền (tối thiểu học viên, giảng viên, quản trị), khoá học và nội dung, ghi danh và theo dõi tiến độ, bài tập và chấm điểm, tương tác và thông báo kèm báo cáo nội dung vi phạm, quản trị hệ thống với báo cáo cơ bản và nhật ký kiểm toán. Phần nâng cao là hướng 2, gợi ý lộ trình học cá nhân hoá, có giải thích lý do gợi ý và có so sánh với một baseline.

Bối cảnh đầy đủ: [`README.md`](README.md) · Quy trình cho người: [`CONTRIBUTING.md`](CONTRIBUTING.md)
