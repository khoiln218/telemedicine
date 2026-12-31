-- T51 – In dữ liệu dùng cho buổi demo (chỉ đọc). Chạy sau sql/reset.sql, ngay trước giờ demo:
--   psql -d telemedicine -f docs/9_demo/T51_chuan_bi.sql
-- Ký hiệu [BS], [BN1]... là ký hiệu trong docs/9_demo/T51_KichBan_Demo.md. Mật khẩu chung: Telemed@2026
\set ON_ERROR_STOP on
\pset footer off

\echo '[BS] Bác sĩ đa khoa còn nhiều giờ trống nhất từ bây giờ đến hết hôm nay (không có dòng nào: hôm nay hết ca, dùng [DP])'
SELECT nv.ho_ten AS bac_si, tk.ten_dang_nhap AS tai_khoan, c.ma_ca,
       c.thoi_gian_bd::time(0) AS ca_tu, c.thoi_gian_kt::time(0) AS ca_den, x.phut_trong
FROM ca_lam_viec c
JOIN bac_si_da_khoa USING (ma_bac_si)
JOIN nhan_vien nv ON nv.ma_nv = c.ma_bac_si
JOIN tai_khoan tk ON tk.ma_nv = c.ma_bac_si AND tk.trang_thai = 'HOAT_DONG'
CROSS JOIN LATERAL (
    SELECT (extract(epoch FROM c.thoi_gian_kt - greatest(c.thoi_gian_bd, LOCALTIMESTAMP)) / 60
            - COALESCE(sum(extract(epoch FROM l.thoi_gian_kt - greatest(l.thoi_gian_bd, LOCALTIMESTAMP)) / 60), 0))::int AS phut_trong
    FROM lich_hen l
    WHERE l.ma_bac_si = c.ma_bac_si AND l.trang_thai NOT IN ('HUY', 'VANG_MAT')
      AND l.thoi_gian_kt > greatest(c.thoi_gian_bd, LOCALTIMESTAMP) AND l.thoi_gian_bd < c.thoi_gian_kt
) x
WHERE c.trang_thai = 'DA_XEP' AND c.thoi_gian_bd::date = CURRENT_DATE AND x.phut_trong >= 60
ORDER BY x.phut_trong DESC, c.ma_ca LIMIT 3;

\echo '[BN1] Bệnh nhân có dị ứng, có tài khoản, chưa có lịch từ hôm nay; kèm thuốc bị chặn và thuốc kê được'
SELECT bn.ho_ten, bn.sdt, tk.ten_dang_nhap AS tai_khoan, hc.ten_hoat_chat AS di_ung,
       (SELECT string_agg(t.ten_thuoc || ' ' || t.ham_luong, '; ') FROM thuoc t JOIN thuoc_hoat_chat h USING (ma_thuoc)
         WHERE h.ma_hoat_chat = du.ma_hoat_chat) AS thuoc_bi_chan,
       (SELECT t.ten_thuoc || ' ' || t.ham_luong FROM thuoc t WHERE NOT EXISTS (
            SELECT 1 FROM thuoc_hoat_chat h JOIN di_ung d2 USING (ma_hoat_chat)
             WHERE h.ma_thuoc = t.ma_thuoc AND d2.ma_bn = bn.ma_bn) ORDER BY t.ma_thuoc LIMIT 1) AS thuoc_ke_duoc
FROM benh_nhan bn
JOIN tai_khoan tk ON tk.ma_bn = bn.ma_bn AND tk.trang_thai = 'HOAT_DONG'
JOIN di_ung du ON du.ma_bn = bn.ma_bn
JOIN hoat_chat hc ON hc.ma_hoat_chat = du.ma_hoat_chat
WHERE EXISTS (SELECT 1 FROM thuoc_hoat_chat h WHERE h.ma_hoat_chat = du.ma_hoat_chat)
  AND NOT EXISTS (SELECT 1 FROM lich_hen l WHERE l.ma_bn = bn.ma_bn AND l.thoi_gian_bd >= CURRENT_DATE)
ORDER BY bn.ma_bn LIMIT 2;

\echo '[BN2] Bệnh nhân thứ hai, chưa có lịch từ hôm nay (đặt trùng giờ)'
SELECT bn.ho_ten, bn.sdt FROM benh_nhan bn
WHERE NOT EXISTS (SELECT 1 FROM lich_hen l WHERE l.ma_bn = bn.ma_bn AND l.thoi_gian_bd >= CURRENT_DATE)
  AND NOT EXISTS (SELECT 1 FROM di_ung d WHERE d.ma_bn = bn.ma_bn)
ORDER BY bn.ma_bn LIMIT 2;

\echo '[DP] Dự phòng cho bước 4: lịch đã đến ngày khám, chưa ghi lần khám, bệnh nhân có dị ứng'
SELECT l.ma_lh, l.thoi_gian_bd, l.trang_thai, bn.ho_ten AS benh_nhan, tk.ten_dang_nhap AS tai_khoan_bac_si
FROM lich_hen l
JOIN benh_nhan bn USING (ma_bn)
JOIN tai_khoan tk ON tk.ma_nv = l.ma_bac_si AND tk.trang_thai = 'HOAT_DONG'
WHERE l.trang_thai IN ('DA_XAC_NHAN', 'HOAN_THANH') AND l.thoi_gian_bd::date <= CURRENT_DATE
  AND NOT EXISTS (SELECT 1 FROM lan_kham k WHERE k.ma_lh = l.ma_lh)
  AND EXISTS (SELECT 1 FROM di_ung d JOIN thuoc_hoat_chat h USING (ma_hoat_chat) WHERE d.ma_bn = l.ma_bn)
ORDER BY l.thoi_gian_bd DESC LIMIT 2;
