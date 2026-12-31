-- T51 – Demo mảng A bằng psql (màn hình T48 chưa có). Mỗi bước nằm trong giao dịch rồi ROLLBACK, dữ liệu không đổi.
--   psql -d telemedicine -v ca=<ma_ca của [BS]> -f docs/9_demo/T51_demo_A.sql
-- Thông báo ERROR ở bước 2, 3, 4 là kết quả mong đợi.
\set ON_ERROR_STOP off
\pset footer off

\echo '1. Ca đang xét và số lịch hẹn còn hiệu lực trong ca'
SELECT v.ma_ca, v.ten_bac_si, v.chuyen_khoa, v.thoi_gian_bd, v.thoi_gian_kt, count(l.ma_lh) AS so_lich_hen
FROM v_lich_truc_bac_si v
LEFT JOIN lich_hen l ON l.ma_bac_si = v.ma_bac_si AND l.trang_thai NOT IN ('HUY', 'VANG_MAT')
     AND l.thoi_gian_bd >= v.thoi_gian_bd AND l.thoi_gian_kt <= v.thoi_gian_kt
WHERE v.ma_ca = :ca
GROUP BY v.ma_ca, v.ten_bac_si, v.chuyen_khoa, v.thoi_gian_bd, v.thoi_gian_kt;

\echo '2. Lễ tân hủy ca: không có quyền (BR-A09)'
BEGIN;
SET LOCAL ROLE r_le_tan;
UPDATE ca_lam_viec SET trang_thai = 'HUY' WHERE ma_ca = :ca;
ROLLBACK;

\echo '3. Quản trị nhân sự có quyền, nhưng ca đang có lịch hẹn nên trigger chặn (BR-A08)'
BEGIN;
SET LOCAL ROLE r_quan_tri_nhan_su;
UPDATE ca_lam_viec SET trang_thai = 'HUY' WHERE ma_ca = :ca;
ROLLBACK;

\echo '4. Xếp thêm ca chồng giờ cho cùng bác sĩ: EXCLUDE chặn (BR-A04)'
BEGIN;
SET LOCAL ROLE r_quan_tri_nhan_su;
INSERT INTO ca_lam_viec (thoi_gian_bd, thoi_gian_kt, ma_bac_si)
SELECT thoi_gian_bd + INTERVAL '1 hour', thoi_gian_kt + INTERVAL '1 hour', ma_bac_si FROM ca_lam_viec WHERE ma_ca = :ca;
ROLLBACK;
