# T51 – Kịch bản demo và phân vai thuyết trình

| | |
|---|---|
| Người viết / review | Lê Ngọc Khôi / cả nhóm |
| Ngày | 31/12/2026 |
| Dùng cùng | Slide: [T51_Slide_G5.pptx](T51_Slide_G5.pptx); [T51_chuan_bi.sql](T51_chuan_bi.sql), [T51_demo_A.sql](T51_demo_A.sql); đặc tả mảng C: [T50_T51_Demo_MangC.md](T50_T51_Demo_MangC.md) |
| Đã tập thử | 31/12/2026 trên CSDL `telemedicine_thu`, đủ 5 bước, kết quả đúng như cột "Phải thấy" |

Chỉ dùng dữ liệu giả lập. Thời lượng dự kiến: slide khoảng 16 phút, demo khoảng 8 phút; đổi lại khi biết giờ chính thức.

## 1. Phân vai

| Slide | Nội dung | Người nói |
|---|---|---|
| 1–5 | Vấn đề, phạm vi, mô hình chung, ánh xạ và chuẩn hóa | Khôi |
| 6–7 | Mảng A: phân lớp bác sĩ, ca làm việc | Hữu Khoa |
| 8–9 | Mảng B: vòng đời lịch hẹn, chống trùng giờ | Khôi |
| 10–12 | Mảng C: bệnh án, kê đơn, phân quyền | Đăng Khoa |
| 13 | 12 truy vấn, mỗi người nói kỹ một truy vấn | Cả nhóm |
| 14–15 | Hiệu năng, kiểm thử | Đăng Khoa |
| 16 | Demo trực tiếp (mục 3) | Cả nhóm |
| 17 | Kết luận, giới hạn | Khôi |

Lời nói gợi ý nằm ở phần ghi chú của từng slide.

## 2. Chuẩn bị (30 phút trước giờ)

`reset.sql` **xóa toàn bộ** CSDL `telemedicine` rồi tạo lại; dừng ứng dụng trước khi chạy. Dữ liệu tính theo ngày chạy nên phải chạy **đúng ngày demo**.

```bash
psql -d postgres -f sql/reset.sql                          # Windows thêm -U postgres
psql -d telemedicine -f docs/9_demo/T51_chuan_bi.sql       # in bác sĩ, bệnh nhân, thuốc dùng cho demo
cd app && source .venv/bin/activate && flask --app app run --port 5001
```

- [ ] Ghi lại các giá trị in ra:

| Ký hiệu | Lấy từ | Ghi ở đây |
|---|---|---|
| [BS] | Tên, tài khoản, `ma_ca` của bác sĩ đa khoa còn giờ trống hôm nay | |
| [BN1] | Tên, SĐT, tài khoản; thuốc bị chặn, thuốc kê được | |
| [BN2] | Tên, SĐT của bệnh nhân thứ hai | |
| [DP] | Lịch dự phòng cho bước 4 | |

- [ ] Mở ba cửa sổ trình duyệt tách phiên đăng nhập (ví dụ: thường, ẩn danh, trình duyệt khác): lễ tân `lt21`, bác sĩ [BS], bệnh nhân [BN1]. Mật khẩu chung `Telemed@2026`.
- [ ] Mở một terminal `psql` cỡ chữ lớn và các file `sql/queries_A.sql`, `queries_B.sql`, `queries_C.sql`.

## 3. Các bước demo

Câu chuyện: một bệnh nhân gọi đặt lịch, đến khám và nhận đơn, đi qua cả ba mảng.

### Bước 1. Hai người đặt cùng một giờ (Khôi, 2 phút) – BR-B02

1. Ở cửa sổ lễ tân, mở **hai tab** Đặt lịch. Tab 1 chọn [BN1], tab 2 chọn [BN2].
2. Ở cả hai tab: chọn cùng bác sĩ [BS], ngày hôm nay, **cùng một ô Trống**, nhập lý do khám. Chưa bấm Đặt lịch.
3. Bấm **Đặt lịch** ở tab 1, rồi ở tab 2.

**Phải thấy:** tab 1 báo "Đã đặt lịch hẹn cho …"; tab 2 báo "Không đặt được lịch: Bác sĩ đã có lịch hẹn khác trùng giờ này", kèm mã, giờ của lịch đang trùng, và giữ nguyên dữ liệu đã nhập.

**Nói:** lúc hai tab mở, ô giờ đều trống, nên kiểm tra ở giao diện không đủ. EXCLUDE trong CSDL quyết định ai được giờ này.

### Bước 2. Xác nhận lịch (Khôi, 1 phút) – BR-B05, BR-B08

1. Tab 1: vào Lịch hẹn, **lọc theo bác sĩ [BS]** (danh sách có phân trang), bấm **Xác nhận** ở lịch của [BN1].

**Phải thấy:** lịch sang "Đã xác nhận"; lễ tân chỉ còn nút Vắng mặt và Hủy, không có nút hoàn thành.

### Bước 3. Hủy ca đang có lịch hẹn (Hữu Khoa, 1,5 phút) – BR-A09, BR-A08, BR-A04

```bash
psql -d telemedicine -v ca=<ma_ca của [BS]> -f docs/9_demo/T51_demo_A.sql
```

**Phải thấy:** lần lượt ba lỗi mong đợi: lễ tân bị `permission denied`; quản trị nhân sự bị chặn với `BR-A08`; xếp ca chồng giờ bị `ex_ca_lam_viec_bac_si`. Mỗi bước ROLLBACK nên dữ liệu không đổi.

**Nói:** có quyền chưa đủ, thao tác còn phải đúng quy tắc. Khi màn hình T48 xong thì làm bước này trên ứng dụng.

### Bước 4. Khám và kê đơn (Đăng Khoa, 2,5 phút) – BR-C01, C02, C03

1. Cửa sổ bác sĩ [BS]: vào Lịch hẹn, bấm **Khám** ở lịch của [BN1]. Chỉ vào ô vàng "Dị ứng đã ghi nhận".
2. Nhập tóm tắt, chọn chẩn đoán chính J06.9, bấm **+ Thêm thuốc**, chọn **thuốc bị chặn** của [BN1], nhập số lượng, liều dùng, bấm **Lưu lần khám**.
3. Đổi sang **thuốc kê được**, lưu lại.

**Phải thấy:** lần đầu, dòng thuốc có cảnh báo đỏ và khi lưu báo "Không lưu được: Thuốc có hoạt chất bệnh nhân đã ghi nhận dị ứng", lịch vẫn "Đã xác nhận". Lần sau báo "Đã lưu lần khám" và mở bệnh án.

**Nói:** lần khám, chẩn đoán, đơn và việc hoàn thành lịch nằm trong một giao dịch, nên lần lưu lỗi không để lại gì. Mã BR chỉ hiện khi chạy SQL trực tiếp; màn hình hiện câu dễ đọc.

### Bước 5. Bệnh nhân xem hồ sơ (Đăng Khoa, 1 phút) – BR-C06

1. Cửa sổ bệnh nhân [BN1]: mở **Hồ sơ của tôi**, chỉ vào lần khám và đơn vừa ghi.
2. Sửa địa chỉ trên trình duyệt thành `/benh-an/1`.

**Phải thấy:** đơn vừa kê hiện trong hồ sơ; `/benh-an/1` báo Lỗi 403.

## 4. Khi có sự cố

| Tình huống | Cách xử lý |
|---|---|
| Demo ngoài giờ làm việc hoặc Chủ nhật, [BS] không có dòng nào | Bước 1, 2 đặt sang ngày làm việc kế tiếp; bước 3 dùng `ma_ca` của ngày đó; bước 4 dùng lịch [DP], đăng nhập tài khoản bác sĩ của lịch đó; bước 5 bỏ phần xem đơn vừa kê |
| Hai tab lỡ chọn giờ khác nhau | Ở tab 2 chọn lại bác sĩ, giờ khác, rồi làm lại với một ô Trống mới ở cả hai tab |
| Ứng dụng hoặc CSDL không chạy | Dùng ảnh trong [anh-man-hinh/](anh-man-hinh/): bước 1 ảnh 50, 51; bước 2 ảnh 52; bước 3 ảnh 53; bước 4 ảnh 54, 55, 56; bước 5 ảnh 57, 58 |

## 5. Câu hỏi hay gặp

Mỗi người cần trả lời được cả phần của hai người còn lại (T53). Câu hỏi mảng C: mục 8 của [T50_T51_Demo_MangC.md](T50_T51_Demo_MangC.md).

| Mảng | Câu hỏi | Ý trả lời |
|---|---|---|
| A | Vì sao kiểm tra phân lớp phải hoãn đến COMMIT? | Thêm `bac_si` trước, lớp con sau; kiểm tra ngay thì luôn lỗi |
| A | Vì sao bác sĩ ánh xạ 8A, lịch hẹn ánh xạ 8C? | Giấy chuyển cần khóa ngoại tới bảng bác sĩ đa khoa; lịch hẹn cần kiểm tra trùng giờ trên một bảng |
| B | Vì sao không kiểm tra trùng giờ bằng SELECT trước khi INSERT? | Hai giao dịch song song không thấy dữ liệu của nhau nên cùng lọt; EXCLUDE kiểm tra trên chỉ mục |
| B | `btree_gist` để làm gì? | Cho phép so sánh `=` trên cột số nguyên trong chỉ mục GiST, dùng chung với `&&` |
| B | Giờ đã qua được chặn ở đâu? | Hiện chỉ ở ứng dụng, chưa có ở CSDL; giới hạn đã nêu ở slide 17 |
| Chung | Vì sao cần SET LOCAL ROLE? | Ứng dụng kết nối bằng một tài khoản; đổi role trong giao dịch để GRANT áp dụng theo người đăng nhập |
