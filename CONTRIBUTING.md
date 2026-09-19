# Quy trình làm việc trên GitHub

Tài liệu này là **giao kèo của nhóm**. Đọc một lần, làm theo mỗi lần.

---

## 1. Nguyên tắc bất di bất dịch

1. **Không ai push thẳng vào `main`.** Kể cả leader. Kể cả "sửa 1 dòng thôi mà".
2. **Mọi thay đổi vào `main` đều qua Pull Request.**
3. **Mỗi PR cần ít nhất 1 người approve** trước khi merge.
4. **Người tạo PR không tự approve PR của mình.**
5. Nhánh đã merge thì **xoá**. Repo sạch, không rối.

Lý do tồn tại của những luật này nằm thẳng trong đề bài: môn CO3103 yêu cầu "Git với branch/PR, issue và lịch sử đóng góp của từng thành viên", và rubric ghi rõ điểm nhóm **có thể điều chỉnh cho từng cá nhân** dựa trên issue, PR, commit và phần trả lời vấn đáp. Lịch sử PR và review không phải thủ tục hình thức: nó là bằng chứng chấm điểm của từng người. Nó cũng thật sự cứu nhóm khỏi việc ghi đè code của nhau.

Điều luật số 4 là điều hay bị bỏ qua nhất và cũng là điều tốn điểm nhất. PR tự mở tự merge thì trong mắt người chấm không khác gì push thẳng vào `main`.

---

## 2. Cài đặt bắt buộc sau khi clone

```bash
sh scripts/setup.sh
```

Chạy đúng một lần, trên máy của **mỗi** thành viên. Lệnh này trỏ `core.hooksPath` vào `.githooks/`, bật hai rào chắn:

| Hook | Tác dụng |
|---|---|
| `pre-push` | Chặn `git push` vào `main`. Đẩy lên là bị từ chối ngay tại máy. |
| `commit-msg` | Từ chối commit message không đúng Conventional Commits, và cảnh báo khi bạn đang commit trên `main`. |

Vì sao cần: repo private trên GitHub Free **không có** branch protection phía máy chủ. Đây là điều đã kiểm chứng, không phải phỏng đoán: gọi API ruleset trên repo private của org free trả về `403 Upgrade to GitHub Pro or make this repository public`. Không chạy `setup.sh` thì `main` của nhóm hoàn toàn không được bảo vệ.

> Hook có thể bị vượt qua bằng `--no-verify`. Đó là cố ý phá giao kèo, không phải tai nạn, và lịch sử git ghi lại tên người làm.

---

## 3. Nếu bạn dùng AI agent

Nhóm có [`AGENTS.md`](AGENTS.md) quy định agent được và không được làm gì. Tóm lại: agent được mở PR, **không** được merge, không được push vào `main`, không được force-push.

Claude Code tự đọc `CLAUDE.md` (đã trỏ sang `AGENTS.md`). Cursor, Copilot, Codex, Gemini CLI đọc thẳng `AGENTS.md`. Nếu bạn dùng công cụ khác, hãy chỉ nó đọc `AGENTS.md` khi bắt đầu phiên làm việc.

Đề bài **bắt buộc khai báo minh bạch** việc dùng AI và dịch vụ bên thứ ba. Ghi vào [`docs/report/ai-usage.md`](docs/report/ai-usage.md) ngay khi phát sinh, đừng hồi tưởng vào phút chót.

---

## 4. Mô hình nhánh

Nhóm dùng **GitHub Flow**: một nhánh chính duy nhất, nhánh phụ ngắn ngày.

```
main ──●──────●──────●──────●───▶   (luôn ở trạng thái chạy được)
        \    /  \   /
         ●──●    ●─●                  (feature/*, sống 2 tới 5 ngày rồi merge & xoá)
```

Không dùng `develop` hay `release` (GitFlow). Với quy mô một học kỳ, nó chỉ tạo thêm merge conflict chứ không giải quyết vấn đề gì.

### Đặt tên nhánh

```
<loại>/<số-issue>-<mô-tả-ngắn-không-dấu>
```

| Loại | Dùng khi | Ví dụ |
|---|---|---|
| `feature/` | Thêm chức năng mới | `feature/12-course-enrollment` |
| `fix/` | Sửa lỗi | `fix/34-duplicate-progress-row` |
| `docs/` | Viết báo cáo, tài liệu, diagram | `docs/7-interim-report` |
| `chore/` | Cấu hình, CI, dọn dẹp, không đụng logic | `chore/3-setup-ci` |
| `exp/` | Thử nghiệm phần nâng cao, **không bao giờ merge vào `main`** | `exp/tfidf-vs-popularity` |

Nhánh đặt tên theo **số issue**, không theo tên người. Issue mô tả việc, không mô tả ai làm; ai làm thì xem ở ô `Assignees`. Nhờ vậy quy ước này không phụ thuộc vào chuyện nhóm chia vai theo tính năng hay theo tầng.

### Riêng về `exp/`

Phần nâng cao (hướng 2, gợi ý lộ trình học cá nhân hoá) bắt buộc phải so với một baseline, nên sẽ có notebook, thử nghiệm tham số và những hướng đi vào ngõ cụt. Cho chúng một chỗ có tên rõ ràng: code thử nghiệm sống và chết trên nhánh `exp/`, còn **kết quả đo được thì viết vào `docs/advanced/`** rồi mở PR bình thường. Đừng để code thử nghiệm lẫn vào `main`, cũng đừng để kết quả đo biến mất cùng cái nhánh bị xoá.

---

## 5. Quy ước commit: Conventional Commits

```
<loại>(<phạm vi>): <mô tả ở thì hiện tại, chữ thường>
```

Ví dụ:

```
feat(enrollment): thêm kiểm tra đã ghi danh trùng khoá học
fix(progress): sửa lỗi cộng dồn tiến độ khi học lại bài cũ
docs(report): bổ sung sơ đồ luồng cho phần nộp bài tập
test(grading): phủ ca chấm bài nộp trễ hạn
exp(recsys): so lọc cộng tác với baseline phổ biến nhất
chore(ci): thêm workflow chạy test cho backend
```

Các loại dùng được: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `exp`.

Commit nhỏ, thường xuyên, mỗi commit một ý. Đừng dồn cả ngày vào một commit tên `update`. Đây không phải chuyện thẩm mỹ: người chấm nhìn commit của bạn để đánh giá phần đóng góp của riêng bạn, và mười commit `Update file.js` trông y hệt như không làm gì.

---

## 6. Ba mốc của môn và Milestone trên GitHub

Repo có sẵn ba milestone trùng đúng ba deadline. Mỗi issue phải được gắn vào một milestone.

| Milestone | Hạn | Trọng số |
|---|---|---|
| `Proposal` | 23:59 CN 20/09/2026 | 20% |
| `Interim report` | 23:59 CN 01/11/2026 | 30% |
| `Final + Demo` | 23:59 CN 13/12/2026 | 50% |

Trễ bị trừ 20% điểm của hạng mục đó **mỗi ngày**. File hỏng, link không cấp quyền, hay deployment không truy cập được đều bị tính là chưa nộp cho tới khi sửa xong.

Thanh tiến độ của milestone trên GitHub cho nhóm thấy ngay tuần nào đang trôi, và cho người chấm thấy nhóm có kế hoạch thật.

---

## 7. Vòng đời một nhiệm vụ

```
Issue  ──▶  Nhánh  ──▶  Commit  ──▶  PR  ──▶  Review  ──▶  Merge  ──▶  Xoá nhánh
```

### Bước 1. Nhận việc

Mở tab **Issues**, chọn issue chưa có ai nhận, tự gán (`Assignees`) cho mình. Gắn milestone nếu chưa có.
Chưa có issue cho việc mình định làm? Tạo issue trước rồi hãy code.

### Bước 2. Tạo nhánh

```bash
git checkout main
git pull origin main          # LUÔN pull trước khi tạo nhánh mới
git checkout -b feature/12-course-enrollment
```

### Bước 3. Làm và commit

```bash
git add .
git commit -m "feat(enrollment): thêm kiểm tra đã ghi danh trùng khoá học"
git push -u origin feature/12-course-enrollment
```

### Bước 4. Mở Pull Request

Lên GitHub, bấm **Compare & pull request**. Điền đủ template hiện ra.
Gán ít nhất 1 `Reviewer`. Liên kết issue bằng cách viết `Closes #12` trong phần mô tả: issue sẽ tự đóng khi PR được merge.

### Bước 5. Xử lý review

Reviewer để lại comment. Người viết code sửa, commit tiếp lên **cùng nhánh đó**, PR tự cập nhật.
Đừng mở PR mới chỉ để sửa góp ý.

### Bước 6. Merge

Khi đã có approve, người **tạo PR** tự bấm merge. Chọn **Squash and merge** để lịch sử `main` gọn gàng, mỗi PR thành một commit.
Bấm **Delete branch** ngay sau đó.

```bash
git checkout main
git pull origin main
git branch -d feature/12-course-enrollment   # dọn nhánh ở máy mình
```

---

## 8. Hướng dẫn cho người đi review

Đừng chỉ bấm Approve cho xong. Một review có ích trả lời được:

1. Code này có làm đúng điều issue yêu cầu không?
2. Có xử lý trường hợp biên chưa? Ví dụ trong bối cảnh nền tảng học trực tuyến: ghi danh hai lần vào cùng khoá, nộp bài sau hạn, giảng viên xoá bài học mà học viên đang học dở, học viên xem lại bài đã hoàn thành, tài khoản bị khoá giữa buổi học.
3. Có chỗ nào để lộ dữ liệu người dùng, hoặc cho người dùng thường gọi được API của admin không?
4. Tên biến và tên hàm đọc có hiểu không?
5. Có đụng vào file người khác đang sửa không?

Cách phản hồi: **Approve** nghĩa là ổn, merge được. **Comment** nghĩa là có thắc mắc nhưng không chặn. **Request changes** nghĩa là có vấn đề thật, phải sửa mới merge.

Cam kết của nhóm: **review trong vòng 24 giờ.** PR nằm chờ 3 ngày là quy trình chết.

---

## 9. Khi gặp conflict

Bình tĩnh, conflict là chuyện bình thường.

```bash
git checkout main
git pull origin main
git checkout feature/12-course-enrollment
git merge main
# Mở file bị conflict, xử lý các đoạn <<<<<<< ======= >>>>>>>
git add .
git commit
git push
```

Không chắc thì **hỏi trong nhóm trước khi push**, đừng đoán rồi ghi đè mất code người khác.

---

## 10. Điều tuyệt đối tránh

| Đừng | Vì sao |
|---|---|
| `git push --force` lên `main` | Xoá vĩnh viễn lịch sử của cả nhóm, và lịch sử chính là bằng chứng chấm điểm |
| Commit file `.env`, mật khẩu, API key | Đề bài chấm trừ trực tiếp; lộ rồi thì coi như lộ vĩnh viễn, dù có xoá commit |
| Commit thư mục `node_modules/`, `target/`, `build/` | Repo phình lên hàng trăm MB |
| PR khổng lồ 50 file | Không ai review nổi, và sẽ được approve cho có |
| Sửa trực tiếp trên giao diện web GitHub vào `main` | Bỏ qua toàn bộ quy trình. Đây đúng là cách đồ án môn Hệ điều hành kỳ trước hỏng: commit toàn `Update mm.h` và không PR nào có review. |
| Tự approve PR của chính mình | Trong mắt người chấm không khác gì push thẳng vào `main` |
