# T50–T51 — Đặc tả và kịch bản demo mảng C

**Phụ trách:** Nguyễn Đăng Khoa  
**Mảng:** C — Hồ sơ bệnh án và đơn thuốc điện tử  
**Căn cứ:** `sql/C_schema.sql`, `sql/C_trigger_view.sql`, `sql/rbac.sql`, báo cáo v3 mục 4–5.  
**Trạng thái:** đã bổ sung màn hình và luồng Flask mảng C trong `app/benh_an.py` và các template tương ứng. Chạy theo README với CSDL đã nạp seed trước buổi demo.

> Chỉ dùng dữ liệu giả lập. Nội dung demo không phải hướng dẫn chẩn đoán hay điều trị.

## 1. Mục tiêu luồng demo

Minh họa một lượt khám đã hoàn thành, bác sĩ xem thông tin lịch hẹn, ghi tóm tắt và chẩn đoán, lập đơn thuốc; CSDL chặn thuốc có hoạt chất bệnh nhân đã ghi nhận dị ứng và giữ nguyên lịch sử khi bản ghi bị hủy. Cuối luồng minh họa bác sĩ xem hồ sơ lâm sàng và bệnh nhân chỉ xem hồ sơ của chính mình qua view đã cấp quyền.

## 2. Các màn hình/luồng tối thiểu

| Màn hình | Nội dung | Tác vụ / nguồn dữ liệu |
|---|---|---|
| Tra cứu lượt khám | Lịch hoàn thành, mã bệnh nhân, thời gian, hình thức khám | Bảng `lich_hen`; chỉ hiển thị lượt thuộc bác sĩ đang đăng nhập, không cho sửa lượt đã hoàn thành |
| Ghi nhận lần khám | Tóm tắt, thời điểm, lịch hẹn được chọn | Thêm `lan_kham`; đặt `created_by` từ phiên đăng nhập phía server, không lấy từ trường nhập tự do |
| Chẩn đoán | Mã ICD-10, mô tả, chính/phụ, ghi chú | Đọc `ma_icd10`, thêm `chan_doan` trước khi kê đơn |
| Lập đơn | Chọn thuốc, số lượng, liều dùng; hiển thị dị ứng liên quan | Thêm `don_thuoc` và `chi_tiet_don_thuoc` trong cùng transaction; nếu vi phạm BR-C01 thì rollback toàn bộ giao dịch |
| Hồ sơ lâm sàng | Lần khám, chẩn đoán hiệu lực, đơn hiệu lực và thuốc | Bác sĩ đọc `v_ho_so_tom_tat`; bệnh nhân đọc `v_ho_so_cua_toi` và `v_di_ung_cua_toi` |
| Hủy bản ghi sai | Hủy chẩn đoán hoặc đơn, xem trạng thái | Chỉ chuyển `HIEU_LUC` → `DA_HUY`; không xóa vật lý hoặc sửa nội dung đã ghi |

### Ranh giới bảo mật

- Không cho trình duyệt kết nối PostgreSQL trực tiếp. Backend xác thực người dùng, chọn kết nối/role phù hợp và dùng truy vấn tham số hóa.
- `created_by` lấy từ danh tính đã xác thực ở backend. Trigger kiểm tra đó là bác sĩ được phân công và lịch đã hoàn thành (BR-C02).
- Với view bệnh nhân, backend đặt `app.ma_bn` sau khi xác thực tài khoản, trong cùng transaction đọc view. Không nhận mã bệnh nhân tùy ý từ client để đặt biến này; không dùng chung một SQL login trực tiếp cho người bệnh.
- Không ghi mật khẩu, thông tin nhạy cảm hoặc dữ liệu bệnh nhân thật vào log. Dữ liệu demo chỉ là giả lập.

## 3. Giao dịch lập đơn

Backend thực hiện một giao dịch nguyên tử theo thứ tự:

1. Tạo `don_thuoc` gắn với `ma_lan_kham`, `created_by` lấy từ phiên đăng nhập.
2. Thêm một hoặc nhiều `chi_tiet_don_thuoc`.
3. Commit để constraint trigger kiểm tra đơn có ít nhất một dòng thuốc.
4. Nếu bất kỳ bước nào lỗi, rollback giao dịch và trả thông báo nghiệp vụ đã được làm sạch cho giao diện.

Không commit đơn rỗng rồi mới thêm chi tiết ở giao dịch khác. Khi người dùng nhập thuốc dị ứng, hiển thị lỗi BR-C01, giữ dữ liệu form chưa nhạy cảm nếu phù hợp và cho chọn lại; không bỏ qua trigger.

## 4. Tiêu chí nghiệm thu T50

- Có thể chọn một lịch `HOAN_THANH` và tạo lần khám, chẩn đoán, đơn có chi tiết trong đúng thứ tự.
- Không thể tạo lần khám/đơn cho lịch chưa hoàn thành hoặc bằng tài khoản không phải bác sĩ được phân công.
- Đơn không có chẩn đoán hiệu lực bị CSDL từ chối; đơn rỗng bị từ chối khi commit.
- Thuốc chứa hoạt chất bệnh nhân dị ứng bị từ chối; bản ghi hợp lệ được lưu.
- Hủy bản ghi chỉ đổi trạng thái, hồ sơ cũ vẫn truy vấn được theo quy tắc lịch sử.
- Bác sĩ xem được hồ sơ lâm sàng; bệnh nhân chỉ xem hồ sơ và dị ứng của chính mình; các role khác không đọc được bảng lâm sàng.
- Giao diện không cho xóa/sửa lịch sử đã ghi và không đưa ra khuyến nghị điều trị.

## 5. Kịch bản demo đề xuất (5–7 phút)

Mã bệnh nhân, lịch hẹn, username và mã thuốc bên dưới là placeholder. Khi tích hợp, thay bằng mã từ `seed.sql` hoặc fixture riêng đã kiểm tra; không giả định IDENTITY cụ thể.

1. **Mở hồ sơ lượt khám (45 giây):** đăng nhập bằng tài khoản bác sĩ giả lập; mở một lịch đã hoàn thành và cho thấy bác sĩ/lịch hẹn được liên kết.
2. **Ghi lần khám (60 giây):** nhập tóm tắt giả lập, chọn ICD-10 và lưu chẩn đoán; nêu rằng đơn chỉ được tạo sau khi có chẩn đoán hiệu lực.
3. **Thử ràng buộc dị ứng (60 giây):** chọn bệnh nhân có dị ứng fixture và thuốc chứa đúng hoạt chất; hệ thống từ chối với thông báo BR-C01. Không commit đơn lỗi.
4. **Kê đơn hợp lệ (60 giây):** chọn thuốc fixture không xung đột dị ứng, số lượng dương và liều dùng không rỗng; lưu đơn và chi tiết trong một giao dịch.
5. **Xem hồ sơ và hủy sai (60 giây):** hiển thị hồ sơ từ view bác sĩ; hủy một đơn/chẩn đoán thử bằng trạng thái, xác nhận dữ liệu vẫn còn và không thể xóa nội dung.
6. **Kiểm tra giới hạn bệnh nhân (45 giây):** đăng nhập/đóng vai bệnh nhân fixture và xem view của mình; đổi phiên sang bệnh nhân khác chỉ qua xác thực backend, không sửa mã bệnh nhân trong request để vượt quyền.
7. **Kết luận (30 giây):** chỉ ra PK/FK, trigger BR-C01/C02/C03/C05, view và role tương ứng trong CSDL.

## 6. Checklist trước buổi demo

- [ ] Lấy branch mới nhất và dùng đúng phiên bản schema tích hợp của nhóm.
- [ ] Chạy README trên CSDL demo sạch: schema → trigger/view → seed → RBAC; ghi lại lỗi nếu có.
- [ ] Xác định fixture chính xác cho lịch hoàn thành, bác sĩ sở hữu, tài khoản bác sĩ, bệnh nhân có dị ứng, thuốc gây xung đột và thuốc hợp lệ.
- [ ] Chạy lại các thao tác hợp lệ và bị từ chối trên app, không chỉ chạy SQL trực tiếp.
- [ ] Kiểm tra transaction rollback khi một dòng thuốc bị từ chối.
- [ ] Kiểm tra quyền bằng role thực, không chỉ tài khoản owner/superuser.
- [ ] Chuẩn bị dữ liệu khôi phục hoặc reset DB demo; không chạy thao tác phá hủy trên CSDL dùng chung.
- [ ] Dùng cửa sổ/fixture giả lập; ẩn mật khẩu và thông tin cấu hình kết nối khỏi hình chiếu.

## 7. T51 — Nội dung slide để trưởng nhóm gộp

### Slide 1 · Hồ sơ liên kết lịch hẹn
- `LAN_KHAM` tham chiếu lịch đã hoàn thành; bác sĩ và bệnh nhân lấy qua lịch.
- Chẩn đoán tham chiếu ICD-10; đơn có nhiều dòng thuốc.
- Mỗi thuốc liên kết hoạt chất; dị ứng gắn với bệnh nhân và hoạt chất.
- Lời nói: chỉ vào ERD C và giải thích vì sao không lưu lặp mã bác sĩ, bệnh nhân.

### Slide 2 · CSDL kiểm soát kê đơn
- BR-C02: lịch hoàn thành và tài khoản bác sĩ được phân công.
- BR-C03: có chẩn đoán hiệu lực trước khi lập đơn.
- BR-C01: so hoạt chất với dị ứng; BR-C04: số lượng dương, liều dùng có nội dung.
- BR-C05: hủy bằng trạng thái để giữ lịch sử; đơn và chi tiết lưu cùng giao dịch.
- Lời nói: minh họa lỗi dị ứng, sau đó chọn thuốc không xung đột và lưu.

### Slide 3 · Tra cứu và phân quyền
- Bác sĩ tra cứu lịch sử; bệnh nhân đọc view theo danh tính đã xác thực.
- Lễ tân không có quyền đọc bảng lâm sàng; quản trị danh mục quản lý danh mục.
- Backend đặt ngữ cảnh bệnh nhân trong giao dịch; không cấp kết nối SQL trực tiếp cho bệnh nhân.
- Lời nói: chuyển sang tài khoản bệnh nhân giả lập và mở Hồ sơ của tôi.

## 8. T53 — Câu hỏi diễn tập

1. Vì sao `LAN_KHAM` có khóa ngoại duy nhất tới `LICH_HEN`? Giải thích quan hệ 1:1 và cách lấy bác sĩ, bệnh nhân.
2. Vì sao CHECK không đủ cho BR-C01? Theo đường JOIN từ dòng đơn qua lần khám, lịch và hoạt chất tới dị ứng; chỉ ra trigger kiểm tra khi INSERT.
3. Vì sao đơn và dòng thuốc cần cùng giao dịch? Giải thích constraint trigger trì hoãn và rollback khi một dòng sai.
4. Hủy đơn ảnh hưởng thế nào đến lịch sử và BR-C03? Chỉ ra trạng thái và điều kiện chặn hủy chẩn đoán cuối.
5. View bệnh nhân dựa vào đâu để lọc? Giải thích vai trò xác thực backend và giới hạn của biến `app.ma_bn`.
6. Với mảng B, giải thích cách EXCLUDE ngăn hai lịch trùng giờ và vì sao khoảng thời gian dùng cận phải mở. Với mảng A, giải thích phân lớp bác sĩ đa khoa/chuyên khoa.

Khi diễn tập, mở `sql/C_trigger_view.sql`, `sql/queries_C.sql` và `sql/rbac.sql` để chỉ đúng cơ chế. Chọn dữ liệu từ seed hiện tại; lịch đã có lần khám dùng để xem hoặc lập đơn mới, lịch hoàn thành chưa có lần khám dùng để ghi mới.

## 9. Các điểm tích hợp cần thống nhất

1. Framework, cấu trúc app, cách cấu hình kết nối và điểm vào chạy ứng dụng do người phụ trách app/nhóm chọn.
2. Cách ánh xạ tài khoản ứng dụng sang PostgreSQL role và cách bảo vệ `app.ma_bn`; không coi biến session do client tự đặt là cơ chế xác thực.
3. Endpoint hoặc hàm dịch vụ nào nhận trách nhiệm tạo đơn trong một transaction.
4. Fixture ổn định và tài khoản demo được nhóm chọn; không mã hóa IDENTITY đoán trước vào app.
5. Người review giao diện và tiêu chí nghiệm thu cuối của T50/T51.

Đây là tài liệu giao diện tích hợp cho mảng C, không thay thế quyết định kiến trúc app của trưởng nhóm.
