# Telemedicine – Đồ án INT1313 Cơ sở dữ liệu (Nhóm G5)

Đề tài #5: Cổng thông tin phòng khám & y tế từ xa. HK1 2026-2027, tổ 06, GV Lê Hà Thanh.

| Thành viên                     | Mảng nghiệp vụ                       |
| -------------------------------- | --------------------------------------- |
| Lê Ngọc Khôi (trưởng nhóm) | B. Bệnh nhân & Lịch hẹn             |
| Đặng Hữu Khoa                 | A. Nhân viên y tế & Lịch làm việc |
| Nguyễn Đăng Khoa              | C. Hồ sơ bệnh án & Đơn thuốc     |

Kế hoạch, phân công và báo cáo tuần: [docs/KeHoach_G5_Telemedicine.xlsx](docs/KeHoach_G5_Telemedicine.xlsx).

## Cấu trúc thư mục

```
docs/            Báo cáo (docx), kế hoạch (xlsx)
  0_de-bai/      Đề bài, mẫu báo cáo, kế hoạch đánh giá của môn học
  1_khao-sat/    Khảo sát nghiệp vụ (T03–T05)
  2_quy-tac/     Quy tắc nghiệp vụ (T07–T09)
  3_erd/         Sơ đồ ER/EER (.drawio, .png) (T11–T14); lược đồ quan hệ LuocDo_QuanHe (.dot, .png) (T31)
  4_truy-vet/    Ma trận truy vết quy tắc → ERD (T15)
  5_anh-xa/      Ánh xạ ERD → lược đồ quan hệ (T19–T21)
  6_chuan-hoa/   Phụ thuộc hàm, khóa, chứng minh chuẩn hóa (T22–T28)
  8_giao-dien/   Bản thiết kế giao diện (HTML tĩnh, mở index.html): chung/, mang-A/, mang-B/, mang-C/, trang-chu/ (dashboard theo vai trò)
  9_demo/        Slide và kịch bản demo (T51), script lấy dữ liệu demo, ảnh chụp các màn hình (anh-man-hinh/)
sql/             Script SQL – xem thứ tự chạy bên dưới
app/             Ứng dụng Flask (GĐ4, tuần 11)
```

Tên file trong `sql/` theo kế hoạch:

| File                                                             | Nội dung                                               | Việc    |
| ---------------------------------------------------------------- | ------------------------------------------------------- | -------- |
| `A_schema.sql`, `B_schema.sql`, `C_schema.sql`             | DDL từng mảng                                         | T32–T34 |
| `schema.sql`                                                   | DDL tích hợp ba mảng (A → B → C)                   | T35      |
| `reset.sql` | Xóa, tạo lại CSDL và nạp toàn bộ (dữ liệu demo mới) | — |
| `A_trigger_view.sql`, `B_…`, `C_…`                       | Trigger + view từng mảng                              | T36–T38 |
| `A_seed.sql`, `B_seed.sql`, `C_seed.sql`, `seed.sql`     | Dữ liệu mẫu từng mảng; `seed.sql` gọi cả ba    | T39      |
| `queries_A.sql`, `queries_B.sql`, `queries_C.sql`          | 4 truy vấn mỗi mảng                                  | T40–T42 |
| `tests_A.sql`, `tests_B.sql`, `tests_C.sql`, `tests.sql` | Test ràng buộc từng mảng; `tests.sql` gọi cả ba | T43      |
| `rbac.sql`                                                     | Role, GRANT/REVOKE                                      | T45      |
| `performance.sql`                                              | EXPLAIN ANALYZE trước/sau chỉ mục (báo cáo 4.2.3) | T44      |

## Cài đặt

### 1. Git

```bash
git clone https://github.com/khoiln218/telemedicine.git
cd telemedicine
```

### 2. PostgreSQL 16

Cả nhóm dùng **PostgreSQL 16** để script chạy giống nhau trên mọi máy.

**Windows**

1. Tải bộ cài EDB tại https://www.postgresql.org/download/windows/ và chọn bản 16.x.
2. Khi cài: đặt mật khẩu cho user `postgres` và giữ cổng `5432`. Có thể bỏ chọn Stack Builder.
3. Thêm `C:\Program Files\PostgreSQL\16\bin` vào biến môi trường `PATH`, rồi mở terminal mới.

**macOS (Homebrew)**

```bash
brew install postgresql@16
brew services start postgresql@16
echo 'export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"' >> ~/.zshrc   # postgresql@16 là keg-only
```

Nếu máy đã có PostgreSQL bản khác chạy ở cổng 5432, sửa `port = 5433` trong `/opt/homebrew/var/postgresql@16/postgresql.conf`, chạy `brew services restart postgresql@16`, rồi thêm `-p 5433` vào các lệnh bên dưới.

**Kiểm tra và tạo CSDL** (Windows thêm `-U postgres`):

```bash
psql --version                      # phải là 16.x
psql -d postgres -c "CREATE DATABASE telemedicine ENCODING 'UTF8' TEMPLATE template0;"
psql -d telemedicine -c "CREATE EXTENSION IF NOT EXISTS btree_gist;"
```

`btree_gist` cần cho ràng buộc `EXCLUDE` chống trùng lịch hẹn (BR-B02). Extension này có sẵn trong bộ cài, chỉ cần bật.

Công cụ GUI (tùy chọn): pgAdmin 4 (có sẵn trong bộ cài Windows) hoặc DBeaver.

### 3. draw.io

- Bản desktop: https://github.com/jgraph/drawio-desktop/releases (macOS: `brew install --cask drawio`).
- Hoặc dùng bản web https://app.diagrams.net, hoặc extension **Draw.io Integration** trong VS Code.
- Vẽ ERD theo ký hiệu Chen/Elmasri: vào **+ More Shapes** → bật **Entity Relation**.
- Lưu file `.drawio` vào `docs/3_erd/`, đặt tên theo mảng: `A.drawio`, `B.drawio`, `C.drawio`, `ERD_tong.drawio`.

### 4. Python (từ GĐ4)

Cần Python 3.11+. Chạy ứng dụng Flask (T47), sau khi đã nạp CSDL như phần dưới:

```bash
cd app
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # sửa DATABASE_URL (user, cổng) cho khớp máy
flask --app app run --debug --port 5001                # http://127.0.0.1:5001, đăng nhập bs01 / Telemed@2026
```

Tạo `SECRET_KEY` (khóa ký phiên đăng nhập) rồi dán vào dòng `SECRET_KEY=` trong `.env`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"     # Windows: thay python3 bằng python
```

Mỗi máy dùng một khóa riêng, không commit `.env`. Đổi khóa thì khởi động lại ứng dụng và đăng nhập lại.

`DATABASE_URL` là tài khoản chủ sở hữu CSDL: dùng để kiểm tra mật khẩu, sau đó mỗi yêu cầu chạy `SET LOCAL ROLE`
theo vai trò đăng nhập nên quyền ở `rbac.sql` có hiệu lực trong ứng dụng.

**Chạy lại những lần sau** (đã cài và nạp CSDL):

```bash
brew services start postgresql@16      # Windows: service PostgreSQL tự chạy sau khi cài
cd app && source .venv/bin/activate    # Windows: cd app rồi .venv\Scripts\activate
flask --app app run --debug --port 5001
```

**Dừng** (nhấn `Ctrl+C` ở terminal đang chạy ứng dụng, hoặc dùng lệnh):

```bash
kill $(lsof -ti tcp:5001 -sTCP:LISTEN)   # dừng ứng dụng (macOS/Linux; Windows dùng Ctrl+C)
brew services stop postgresql@16         # dừng PostgreSQL
```

**Tài khoản demo** (tạo bởi `seed.sql`), mật khẩu chung `Telemed@2026`:

| Vai trò | Tài khoản |
|---|---|
| Bác sĩ đa khoa | `bs01` |
| Bác sĩ chuyên khoa | `bs10` |
| Lễ tân | `lt21` … `lt24` |
| Quản trị nhân sự | `qt25` |
| Quản trị tài khoản | `qt26` |
| Quản trị danh mục | `qt27` |
| Bệnh nhân | `bn0001`, `bn0002`, … |

Màn hình mảng B (T49), lỗi vi phạm quy tắc hiện kèm mã BR:

| Vai trò                                            | Màn hình                                                                                                           |
| --------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| Lễ tân (`lt21`)                                 | Bệnh nhân: tìm, thêm, sửa, tạo tài khoản, đặt lại mật khẩu; lịch hẹn: đặt, sửa, đổi trạng thái |
| Bác sĩ (`bs01` đa khoa, `bs10` chuyên khoa) | Xem bệnh nhân, lịch hẹn (mặc định của mình); bác sĩ đa khoa lập giấy chuyển                           |
| Bệnh nhân (`bn0001`)                            | Lịch hẹn của mình                                                                                                |
| Quản trị tài khoản (`qt26`)                   | Cấp tài khoản nhân viên, khóa, mở khóa                                                                       |
| Mọi vai trò                                       | Đổi mật khẩu                                                                                                     |

Màn hình mảng C (T50):

| Vai trò | Màn hình |
|---|---|
| Bác sĩ | Bệnh án: ghi lần khám cho lịch hoàn thành của mình, kê đơn, xem lịch sử, hủy đơn và ghi nhận dị ứng |
| Bệnh nhân | Hồ sơ của tôi: xem chẩn đoán, đơn hiệu lực và dị ứng của mình |
| Quản trị danh mục | Trang chủ thống kê danh mục thuốc, hoạt chất và ICD-10 |

Luồng ghi lần khám và đơn lưu trong giao dịch; lỗi BR-C01 hiển thị khi thuốc chứa hoạt chất dị ứng.
Kịch bản demo cả ba mảng, phân vai, cách chuẩn bị: [T51](docs/9_demo/T51_KichBan_Demo.md).
Slide thuyết trình: [T51_Slide_G5.pptx](docs/9_demo/T51_Slide_G5.pptx).
Đặc tả và câu hỏi diễn tập mảng C: [T50–T51–T53](docs/9_demo/T50_T51_Demo_MangC.md).

## Chạy script SQL

**Tạo dữ liệu demo mới** (dừng ứng dụng trước; **xóa toàn bộ** dữ liệu trong CSDL `telemedicine`):

```bash
psql -d postgres -f sql/reset.sql                     # Windows thêm -U postgres
psql -d postgres -v so_ngay=365 -f sql/reset.sql      # 1 năm dữ liệu thay vì 91 ngày
```

Muốn giữ CSDL hiện tại thì thêm `-v db=ten_csdl_khac`. Ngày trong dữ liệu tính theo ngày chạy.

`reset.sql` chạy lần lượt `schema.sql` → `A_`, `B_`, `C_trigger_view.sql` → `seed.sql` → `rbac.sql`. Sau đó chạy test:

```bash
psql -d telemedicine -f sql/tests.sql      # in kết quả từng ca, mỗi mảng một dòng tổng; ROLLBACK cuối
```

Test màn hình mảng B, C của ứng dụng (đăng nhập, gửi form, đối chiếu CSDL); cần `app/.env` và `psql` trong PATH:

```bash
cd app && source .venv/bin/activate
python -m unittest discover tests          # xóa, tạo lại CSDL riêng telemedicine_thu; không đụng telemedicine
```

`schema.sql` gọi `A_schema.sql`, `B_schema.sql`, `C_schema.sql`; trigger/view chạy sau toàn bộ schema vì trigger
mảng A đọc bảng lịch hẹn của B. Ba file test đều cần `rbac.sql` (có ca thử quyền theo vai trò); `tests_A.sql`,
`tests_B.sql` tự tạo dữ liệu thử nên chạy được cả khi chưa có dữ liệu mẫu, `tests_C.sql` cần dữ liệu mẫu. `seed.sql` chỉ chạy trên CSDL vừa tạo schema (mã cố định); ngày trong dữ liệu
tính theo ngày chạy nên truy vấn mẫu luôn có kết quả. Dữ liệu mô phỏng phòng khám đã hoạt động 3 tháng theo quy mô
ở báo cáo mục 1 (20 bác sĩ, khoảng 150 lượt khám mỗi ngày thường, 20% từ xa); chạy hết khoảng vài giây.
Tài khoản mẫu: `bs01`…`bs19`, `lt21`…`lt24`, `qt25`…`qt27`, `bn0001`…; mật khẩu chung `Telemed@2026`.

Đo hiệu năng (T44) trên CSDL riêng có dữ liệu 1 năm (khoảng 52.000 lịch hẹn): chạy `seed.sql` với
`-v so_ngay=365` rồi `psql -f sql/performance.sql`; script tạm bỏ chỉ mục trong giao dịch rồi ROLLBACK.

## Quy ước làm việc

- `git pull` trước khi làm, commit nhỏ và thường xuyên.
- Commit message bắt đầu bằng mã việc, ví dụ: `T12: ERD mảng B`.
- File Excel / Word chỉ một người sửa tại một thời điểm (git không gộp được file nhị phân). Báo trong nhóm trước khi sửa.
- Sau khi xong việc: cập nhật Trạng thái / % trong sheet Kế hoạch và thêm một dòng vào sheet Báo cáo tuần.
