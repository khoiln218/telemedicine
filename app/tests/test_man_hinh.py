"""Test màn hình mảng B (T49) và mảng C (T50) qua HTTP: đăng nhập, gửi form như người dùng rồi đối chiếu CSDL.

Chạy từ thư mục app (cần psql trong PATH):  python -m unittest discover tests

Mỗi lần chạy XÓA và tạo lại CSDL telemedicine_thu bằng sql/reset.sql, trên cùng máy chủ với DATABASE_URL;
CSDL telemedicine không bị đụng tới. Muốn dùng CSDL khác: đặt TEST_DATABASE_URL (tên phải kết thúc bằng _thu).
"""
import html
import os
import re
import subprocess
import sys
import unittest
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
load_dotenv(APP / ".env")


def _doi_csdl(url, ten):
    return urlunsplit(urlsplit(url)._replace(path="/" + ten))


URL = os.environ.get("TEST_DATABASE_URL") or _doi_csdl(
    os.environ.get("DATABASE_URL", "postgresql://localhost:5432/telemedicine"), "telemedicine_thu")
TEN_CSDL = urlsplit(URL).path.lstrip("/")
if not re.fullmatch(r"\w+_thu", TEN_CSDL):
    raise SystemExit(f"Dừng: test xóa và tạo lại CSDL, tên phải kết thúc bằng _thu (đang là {TEN_CSDL!r}).")
os.environ["DATABASE_URL"] = URL   # đặt trước khi nạp app để ứng dụng dùng CSDL thử

import app as ung_dung  # noqa: E402

MAT_KHAU = "Telemed@2026"
NUA_GIO = timedelta(minutes=30)
ISO = "%Y-%m-%dT%H:%M"
adm = None   # kết nối chủ sở hữu, để chuẩn bị dữ liệu và đối chiếu


def setUpModule():
    global adm
    kq = subprocess.run(["psql", "-X", "-q", "-d", _doi_csdl(URL, "postgres"), "-v", f"db={TEN_CSDL}",
                         "-f", str(APP.parent / "sql" / "reset.sql")],
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if kq.returncode:
        raise RuntimeError("Không tạo được CSDL thử:\n" + kq.stderr)
    adm = psycopg.connect(URL, row_factory=dict_row, autocommit=True)


def tearDownModule():
    adm.close()


# ---------- Tiện ích ----------
def dong(sql, *p):
    return adm.execute(sql, p).fetchone()


def gia_tri(sql, *p):
    r = dong(sql, *p)
    return None if r is None else next(iter(r.values()))


def dem(*bang):
    return [gia_tri(f"SELECT count(*) FROM {b}") for b in bang]


def dang_nhap(ten, mat_khau=MAT_KHAU):
    c = ung_dung.app.test_client()
    r = c.post("/login", data={"ten_dang_nhap": ten, "mat_khau": mat_khau})
    assert r.status_code == 302, f"không đăng nhập được {ten}"
    return c


def chu(r):
    return html.unescape(r.get_data(as_text=True))


def tai_khoan_bs(ma_bac_si):
    return gia_tri("SELECT ten_dang_nhap FROM tai_khoan WHERE ma_nv = %s", ma_bac_si)


def bac_si_khac(ma_bac_si):
    return dang_nhap(tai_khoan_bs(gia_tri("SELECT min(ma_bac_si) FROM bac_si WHERE ma_bac_si <> %s", ma_bac_si)))


def o_trong(so_o=1, da_qua=False, chuyen_khoa=None):
    """(mã bác sĩ, giờ bắt đầu) của `so_o` ô 30 phút liền nhau còn trống, ở ngày sau hoặc trước hôm nay.

    Mặc định bác sĩ đa khoa; chuyen_khoa = True (chuyên khoa bất kỳ) hoặc mã chuyên khoa."""
    r = adm.execute(
        "SELECT c.ma_bac_si, o.bd FROM ca_lam_viec c"
        " JOIN tai_khoan t ON t.ma_nv = c.ma_bac_si AND t.trang_thai = 'HOAT_DONG'"
        " LEFT JOIN bac_si_chuyen_khoa k ON k.ma_bac_si = c.ma_bac_si,"
        " generate_series(c.thoi_gian_bd, c.thoi_gian_kt - %(dai)s, '30 minutes') AS o(bd)"
        " WHERE c.trang_thai = 'DA_XEP'"
        + (" AND c.thoi_gian_bd::date < CURRENT_DATE" if da_qua else " AND c.thoi_gian_bd::date > CURRENT_DATE")
        + (" AND k.ma_chuyen_khoa IS NULL" if chuyen_khoa is None else " AND k.ma_chuyen_khoa IS NOT NULL")
        + (" AND k.ma_chuyen_khoa = %(ck)s" if chuyen_khoa not in (None, True) else "")
        + " AND NOT EXISTS (SELECT 1 FROM lich_hen l WHERE l.ma_bac_si = c.ma_bac_si"
        "     AND l.trang_thai NOT IN ('HUY', 'VANG_MAT')"
        "     AND tsrange(l.thoi_gian_bd, l.thoi_gian_kt) && tsrange(o.bd, o.bd + %(dai)s))"
        " ORDER BY abs(c.thoi_gian_bd::date - CURRENT_DATE) DESC, o.bd, c.ma_bac_si LIMIT 1",
        {"dai": so_o * NUA_GIO, "ck": chuyen_khoa}).fetchone()
    assert r, "dữ liệu mẫu hết ô trống"
    return r["ma_bac_si"], r["bd"]


def benh_nhan(dieu_kien="TRUE", *p):
    """Bệnh nhân có tài khoản hoạt động, chưa có lịch từ hôm nay trở đi, thỏa điều kiện (bảng b)."""
    r = dong("SELECT b.*, t.ten_dang_nhap FROM benh_nhan b JOIN tai_khoan t USING (ma_bn)"
             " WHERE t.trang_thai = 'HOAT_DONG' AND NOT EXISTS (SELECT 1 FROM lich_hen l WHERE l.ma_bn = b.ma_bn"
             f" AND l.thoi_gian_bd >= CURRENT_DATE) AND {dieu_kien} ORDER BY b.ma_bn DESC LIMIT 1", *p)
    assert r, "dữ liệu mẫu không có bệnh nhân phù hợp"
    return r


def form_dat(ma_bac_si, gio, sdt, **kw):
    return {"sdt": sdt, "ma_bac_si": str(ma_bac_si), "ngay": gio.date().isoformat(), "bd": gio.strftime(ISO),
            "kt": (gio + NUA_GIO).strftime(ISO), "ly_do": "Kiểm thử", "hinh_thuc": "TRUC_TIEP", "phong": "P101",
            "nen_tang": "", "phi": "150000", "ma_giay": "", **kw}


class MangB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lt = dang_nhap("lt21")

    def dat(self, bs=None, bd=None, bn=None, **kw):
        if bs is None:
            bs, bd = o_trong()
        r = self.lt.post("/lich-hen/dat", data=form_dat(bs, bd, (bn or benh_nhan())["sdt"], **kw))
        self.assertEqual(r.status_code, 302, re.findall(r"Không đặt được[^<]*", chu(r)))
        return dong("SELECT * FROM lich_hen WHERE ma_bac_si = %s AND thoi_gian_bd = %s AND trang_thai = 'DA_DAT'", bs, bd)

    def bi_tu_choi(self, thong_bao, *a, **kw):
        truoc = dem("lich_hen")
        t = chu(self.lt.post("/lich-hen/dat", data=form_dat(*a, **kw)))
        self.assertIn(thong_bao, t)
        self.assertEqual(dem("lich_hen"), truoc)
        return t

    def trang_thai(self, ma_lh, moi=None):
        if moi:
            self.lt.post(f"/lich-hen/{ma_lh}/trang-thai", data={"trang_thai": moi})
        return gia_tri("SELECT trang_thai FROM lich_hen WHERE ma_lh = %s", ma_lh)

    # ----- Đăng nhập, phân quyền -----
    def test_moi_vai_tro_mo_duoc_cac_trang_trong_menu(self):
        for u in ("lt21", "bs01", "bs10", "bn0001", "qt25", "qt26", "qt27"):
            c = dang_nhap(u)
            r = c.get("/")
            self.assertEqual(r.status_code, 200, u)
            for link in set(re.findall(r'href="(/[^"#]*)"', chu(r))):
                if not link.startswith("/static"):
                    self.assertEqual(c.get(link).status_code, 200, (u, link))

    def test_dang_nhap_sai_hoac_chua_dang_nhap(self):
        c = ung_dung.app.test_client()
        self.assertIn("Sai tên đăng nhập", chu(c.post("/login", data={"ten_dang_nhap": "lt21", "mat_khau": "x"})))
        for u in ("/", "/lich-hen/", "/benh-an/", "/benh-nhan/"):
            self.assertIn("/login", c.get(u).location)

    def test_vai_tro_khong_dung_bi_chan(self):
        for u, ds in {"bs01": ("/lich-hen/dat", "/benh-nhan/them", "/tai-khoan/", "/danh-muc/thuoc"),
                      "bn0001": ("/lich-hen/dat", "/benh-nhan/", "/benh-nhan/2", "/benh-an/", "/benh-an/2"),
                      "lt21": ("/benh-an/", "/benh-an/1", "/benh-an/kham/1", "/tai-khoan/"),
                      "qt26": ("/lich-hen/", "/benh-nhan/", "/benh-an/1")}.items():
            c = dang_nhap(u)
            for d in ds:
                self.assertEqual(c.get(d).status_code, 403, (u, d))

    # ----- Đặt lịch -----
    def test_dat_truc_tiep(self):
        lh = self.dat()
        self.assertEqual((lh["hinh_thuc"], lh["phong_kham"], lh["link_phien"]), ("TRUC_TIEP", "P101", None))
        t = chu(self.lt.get("/lich-hen/", query_string={"ngay": lh["thoi_gian_bd"].date().isoformat(),
                                                        "ma_bac_si": lh["ma_bac_si"]}))
        self.assertIn(f"/lich-hen/{lh['ma_lh']}/sua", t)

    def test_dat_tu_xa_tu_tao_link(self):
        lh = self.dat(hinh_thuc="TU_XA", nen_tang="Zoom", phi="120000")
        self.assertTrue(lh["link_phien"].startswith("https://meet.phongkham.example/"))
        self.assertIsNone(lh["phong_kham"])

    def test_trung_gio_bac_si(self):   # BR-B02
        lh = self.dat()
        t = self.bi_tu_choi("Bác sĩ đã có lịch hẹn khác trùng giờ này", lh["ma_bac_si"], lh["thoi_gian_bd"],
                            benh_nhan()["sdt"])
        self.assertIn(f"Đang trùng lịch {lh['ma_lh']}", t)
        self.assertIn("Kiểm thử", t)   # giữ lại nội dung đã nhập

    def test_trung_gio_benh_nhan(self):   # BR-B02
        lh = self.dat()
        khac = gia_tri(
            "SELECT c.ma_bac_si FROM ca_lam_viec c JOIN bac_si_da_khoa USING (ma_bac_si) WHERE c.trang_thai = 'DA_XEP'"
            " AND c.ma_bac_si <> %s AND c.thoi_gian_bd <= %s AND c.thoi_gian_kt >= %s AND NOT EXISTS ("
            "   SELECT 1 FROM lich_hen x WHERE x.ma_bac_si = c.ma_bac_si AND x.trang_thai NOT IN ('HUY', 'VANG_MAT')"
            "   AND tsrange(x.thoi_gian_bd, x.thoi_gian_kt) && tsrange(%s, %s)) LIMIT 1",
            lh["ma_bac_si"], *[lh["thoi_gian_bd"], lh["thoi_gian_kt"]] * 2)
        self.assertIsNotNone(khac, "dữ liệu mẫu không có bác sĩ thứ hai rảnh cùng giờ")
        self.bi_tu_choi("Bệnh nhân đã có lịch hẹn khác trùng giờ này", khac, lh["thoi_gian_bd"],
                        gia_tri("SELECT sdt FROM benh_nhan WHERE ma_bn = %s", lh["ma_bn"]))

    def test_hai_lich_lien_ke_hop_le(self):   # BR-B02, khoảng nửa mở
        bs, bd = o_trong(so_o=2)
        self.dat(bs, bd)
        self.dat(bs, bd + NUA_GIO)

    def test_ngoai_ca_lam_viec(self):   # BR-B01
        bs, bd = o_trong()
        t = self.bi_tu_choi("nằm trọn trong một ca", bs, bd.replace(hour=2, minute=0), benh_nhan()["sdt"])
        self.assertIn("Ca làm việc của bác sĩ trong ngày", t)
        self.assertNotIn("BR-B01", t)   # mã quy tắc không hiện lên giao diện

    def test_gio_da_qua(self):
        bs, bd = o_trong(da_qua=True)
        self.bi_tu_choi("Giờ khám đã qua", bs, bd, benh_nhan()["sdt"])

    def test_chua_chon_gio_gio_sai_va_sdt_la(self):
        bs, bd = o_trong()
        sdt = benh_nhan()["sdt"]
        self.bi_tu_choi("Chưa chọn giờ khám", bs, bd, sdt, bd="", kt="")
        self.bi_tu_choi("Giờ khám không hợp lệ", bs, bd, sdt, bd="yesterday 08:00")
        self.bi_tu_choi("Không tìm thấy bệnh nhân", bs, bd, "0000000000")

    def test_khung_gio(self):
        bs, bd = o_trong()
        r = self.lt.get("/lich-hen/khung-gio", query_string={"ma_bac_si": bs, "ngay": bd.date().isoformat()})
        self.assertIn(bd.strftime(ISO), chu(r))

    # ----- Giấy chuyển chuyên khoa (BR-B03, B07) -----
    CHUA_KHAM_CK = ("NOT EXISTS (SELECT 1 FROM lich_hen l JOIN bac_si_chuyen_khoa k USING (ma_bac_si)"
                    " WHERE l.ma_bn = b.ma_bn AND l.trang_thai = 'HOAN_THANH' AND k.ma_chuyen_khoa = %s)")

    def test_chuyen_khoa_can_giay_va_giay_dung_mot_lan(self):
        bs, bd = o_trong(chuyen_khoa=True)
        ck = gia_tri("SELECT ma_chuyen_khoa FROM bac_si_chuyen_khoa WHERE ma_bac_si = %s", bs)
        bn = benh_nhan(self.CHUA_KHAM_CK, ck)
        self.bi_tu_choi("cần giấy chuyển chuyên khoa", bs, bd, bn["sdt"], phi="250000")
        dang_nhap("bs01").post(f"/benh-nhan/{bn['ma_bn']}/giay-chuyen",
                               data={"ly_do": "Thử", "so_ngay": "30", "ma_chuyen_khoa": ck})
        giay = gia_tri("SELECT max(ma_giay) FROM giay_chuyen_khoa WHERE ma_bn = %s", bn["ma_bn"])
        self.assertIsNotNone(giay)
        self.assertEqual(self.dat(bs, bd, bn, ma_giay=str(giay), phi="250000")["ma_giay"], giay)
        self.bi_tu_choi("đã dùng cho lịch", *o_trong(chuyen_khoa=ck), bn["sdt"], ma_giay=str(giay), phi="250000")

    def test_lap_giay_bi_tu_choi(self):
        truoc = dem("giay_chuyen_khoa")
        for u, so_ngay, tb in (("bs10", "10", "Chỉ bác sĩ đa khoa"), ("bs01", "31", "tối đa 30 ngày"),
                               ("bs01", "abc", "số ngày hiệu lực không hợp lệ"),
                               ("bs01", "9" * 12, "số ngày hiệu lực không hợp lệ")):
            r = dang_nhap(u).post("/benh-nhan/1/giay-chuyen", follow_redirects=True,
                                  data={"ly_do": "Thử", "so_ngay": so_ngay, "ma_chuyen_khoa": "1"})
            self.assertIn(tb, chu(r))
        self.assertEqual(dem("giay_chuyen_khoa"), truoc)

    # ----- Sửa lịch, trạng thái (BR-B05, B08) -----
    def sua(self, lh, bd, **kw):
        return self.lt.post(f"/lich-hen/{lh['ma_lh']}/sua", data=form_dat(lh["ma_bac_si"], bd, "", **kw))

    def test_sua_doi_gio(self):
        bs, bd = o_trong(so_o=2)
        lh = self.dat(bs, bd)
        self.assertEqual(self.lt.get(f"/lich-hen/{lh['ma_lh']}/sua").status_code, 200)
        self.assertEqual(self.sua(lh, bd + NUA_GIO, ly_do="Đổi giờ").status_code, 302)
        moi = dong("SELECT * FROM lich_hen WHERE ma_lh = %s", lh["ma_lh"])
        self.assertEqual((moi["thoi_gian_bd"], moi["ly_do_kham"]), (bd + NUA_GIO, "Đổi giờ"))

    def test_sua_sang_gio_da_qua(self):
        lh = self.dat()
        self.assertIn("Giờ khám đã qua", chu(self.sua(lh, o_trong(da_qua=True)[1])))

    def test_lich_da_qua_van_sua_duoc_neu_giu_gio(self):
        lh = lich_xac_nhan()
        self.assertEqual(self.sua(lh, lh["thoi_gian_bd"], ly_do="Bổ sung lý do").status_code, 302)
        self.assertEqual(gia_tri("SELECT ly_do_kham FROM lich_hen WHERE ma_lh = %s", lh["ma_lh"]), "Bổ sung lý do")

    def test_chuyen_trang_thai(self):
        ma = self.dat()["ma_lh"]
        for moi, ky_vong in (("VANG_MAT", "DA_DAT"), ("DA_XAC_NHAN", "DA_XAC_NHAN"), ("HOAN_THANH", "DA_XAC_NHAN"),
                             ("HUY", "HUY"), ("DA_DAT", "HUY")):
            self.assertEqual(self.trang_thai(ma, moi), ky_vong, moi)

    def test_doi_trang_thai_lich_khong_ton_tai(self):
        r = self.lt.post("/lich-hen/99999999/trang-thai", data={"trang_thai": "HUY"}, follow_redirects=True)
        self.assertIn("không có lịch hẹn 99999999", chu(r))
        self.assertNotIn("chuyển sang Hủy", chu(r))

    def test_lich_huy_nha_gio(self):
        lh = self.dat()
        self.trang_thai(lh["ma_lh"], "HUY")
        self.dat(lh["ma_bac_si"], lh["thoi_gian_bd"])

    # ----- Danh sách, bệnh nhân, tài khoản -----
    def test_loc_bac_si(self):
        for gt in ("abc", "9" * 25, ""):
            self.assertEqual(self.lt.get("/lich-hen/", query_string={"ma_bac_si": gt}).status_code, 200, gt)
        self.assertRegex(chu(self.lt.get("/lich-hen/?ma_bac_si=1")), r'value="1" selected')

    def test_benh_nhan_chi_thay_lich_cua_minh(self):   # BR-B08
        t = chu(dang_nhap("bn0001").get("/lich-hen/"))
        so = gia_tri("SELECT count(*) FROM lich_hen JOIN tai_khoan USING (ma_bn) WHERE ten_dang_nhap = 'bn0001'")
        self.assertEqual(len(re.findall(r"<tr[ >]", t)) - 1, min(so, 20))

    def test_them_benh_nhan_va_vong_doi_tai_khoan(self):   # BR-B10
        d = {"ho_ten": "Thử Nghiệm", "ngay_sinh": "1990-01-01", "gioi_tinh": "NAM", "sdt": "0999999901", "email": ""}
        self.assertEqual(self.lt.post("/benh-nhan/them", data=d).status_code, 302)
        ma = gia_tri("SELECT ma_bn FROM benh_nhan WHERE sdt = %s", d["sdt"])
        for doi, tb in (({}, "đã thuộc về bệnh nhân khác"), ({"sdt": "123"}, "10 chữ số"),
                        ({"sdt": "0999999902", "ngay_sinh": "2099-01-01"}, "không được sau hôm nay")):
            self.assertIn(tb, chu(self.lt.post("/benh-nhan/them", data={**d, **doi})))
        self.lt.post(f"/benh-nhan/{ma}/sua", data={**d, "ho_ten": "Đã Sửa"})
        self.assertEqual(gia_tri("SELECT ho_ten FROM benh_nhan WHERE ma_bn = %s", ma), "Đã Sửa")

        t = chu(self.lt.post(f"/benh-nhan/{ma}/tai-khoan", data={"ten_dang_nhap": "bnthu"}, follow_redirects=True))
        tam, moi = re.search(r"mật khẩu tạm: (\S+)", t).group(1), "MatKhau@99"
        dang_nhap("bnthu", tam).post("/tai-khoan/doi-mat-khau", data={"cu": tam, "moi": moi, "nhap_lai": moi})
        c = dang_nhap("bnthu", moi)
        dang_nhap("qt26").post("/tai-khoan/bnthu/trang-thai")   # khóa khi đang đăng nhập
        self.assertIn("/login", c.get("/").location)


CO_DI_UNG = ("EXISTS (SELECT 1 FROM di_ung d JOIN thuoc_hoat_chat h USING (ma_hoat_chat) WHERE d.ma_bn = b.ma_bn)")
KHONG_DI_UNG = "NOT EXISTS (SELECT 1 FROM di_ung d WHERE d.ma_bn = b.ma_bn)"


def lich_xac_nhan(dieu_kien_bn=KHONG_DI_UNG, da_qua=True):
    """Tạo thẳng trong CSDL một lịch đã xác nhận, chưa ghi lần khám (không phụ thuộc hôm nay có ca hay không)."""
    bs, bd = o_trong(da_qua=da_qua)
    bn = benh_nhan(dieu_kien_bn + " AND NOT EXISTS (SELECT 1 FROM lich_hen x WHERE x.ma_bn = b.ma_bn"
                   " AND x.thoi_gian_bd::date = %s::date)", bd)
    ma = gia_tri("INSERT INTO lich_hen (thoi_gian_bd, thoi_gian_kt, ly_do_kham, hinh_thuc, phi_kham, phong_kham,"
                 " ma_bn, ma_bac_si) VALUES (%s, %s, 'Kiểm thử', 'TRUC_TIEP', 150000, 'P101', %s, %s) RETURNING ma_lh",
                 bd, bd + NUA_GIO, bn["ma_bn"], bs)
    adm.execute("UPDATE lich_hen SET trang_thai = 'DA_XAC_NHAN' WHERE ma_lh = %s", (ma,))
    return {**dong("SELECT * FROM lich_hen WHERE ma_lh = %s", ma), "tk_bn": bn["ten_dang_nhap"]}


def thuoc(ma_bn, di_ung=False):
    return gia_tri("SELECT min(t.ma_thuoc) FROM thuoc t WHERE EXISTS (SELECT 1 FROM thuoc_hoat_chat h"
                   " JOIN di_ung d USING (ma_hoat_chat) WHERE h.ma_thuoc = t.ma_thuoc AND d.ma_bn = %s) = %s", ma_bn, di_ung)


class MangC(unittest.TestCase):
    BANG = ("lan_kham", "chan_doan", "don_thuoc", "chi_tiet_don_thuoc")

    def ghi(self, lh, **kw):
        c = dang_nhap(tai_khoan_bs(lh["ma_bac_si"]))
        return c, c.post(f"/benh-an/kham/{lh['ma_lh']}", data={"tom_tat": "Khám thử", "ma_icd10": "J06.9", **kw})

    def lan_kham(self, lh):
        return gia_tri("SELECT ma_lan_kham FROM lan_kham WHERE ma_lh = %s", lh["ma_lh"])

    def trang_thai(self, lh):
        return gia_tri("SELECT trang_thai FROM lich_hen WHERE ma_lh = %s", lh["ma_lh"])

    # ----- Ghi lần khám -----
    def test_ghi_lan_kham_kem_don(self):
        lh, truoc = lich_xac_nhan(), dem(*self.BANG)
        a, b = [r["ma_thuoc"] for r in adm.execute("SELECT ma_thuoc FROM thuoc ORDER BY 1 LIMIT 2").fetchall()]
        phu = gia_tri("SELECT min(ma_icd10) FROM ma_icd10 WHERE ma_icd10 <> 'J06.9'")
        c, r = self.ghi(lh, ma_icd10_phu=[phu], ma_thuoc=[a, b], so_luong=["10", "5"], lieu_dung=["1v x2", "1v x1"])
        self.assertEqual(r.status_code, 302)
        self.assertEqual([s - t for s, t in zip(dem(*self.BANG), truoc)], [1, 2, 1, 2])
        self.assertEqual(self.trang_thai(lh), "HOAN_THANH")
        self.assertIn("1v x2", chu(c.get(f"/benh-an/{lh['ma_bn']}")))
        self.assertIn("1v x2", chu(dang_nhap(lh["tk_bn"]).get("/benh-an/cua-toi")))
        self.assertIn("đã có lần khám", chu(self.ghi(lh)[1]))   # mỗi lịch tối đa một lần khám

    def test_thuoc_di_ung_rollback_ca_giao_dich(self):   # BR-C01
        lh, truoc = lich_xac_nhan(CO_DI_UNG), dem(*self.BANG)
        _, r = self.ghi(lh, ma_thuoc=[thuoc(lh["ma_bn"]), thuoc(lh["ma_bn"], True)], so_luong=["1", "1"],
                        lieu_dung=["an toàn", "dị ứng"])
        t = chu(r)
        self.assertIn("đã ghi nhận dị ứng", t)
        self.assertIn('data-di-ung="1"', t)
        self.assertIn("Khám thử", t)
        self.assertNotIn("BR-C01", t)
        self.assertEqual(dem(*self.BANG), truoc)
        self.assertEqual(self.trang_thai(lh), "DA_XAC_NHAN")

    def test_lich_chua_den_ngay_hen(self):
        lh = lich_xac_nhan(da_qua=False)
        c, r = self.ghi(lh)
        self.assertEqual(r.status_code, 302)
        self.assertIsNone(self.lan_kham(lh))
        self.assertEqual(self.trang_thai(lh), "DA_XAC_NHAN")
        ngay, link = lh["thoi_gian_bd"].date().isoformat(), f"/benh-an/kham/{lh['ma_lh']}"
        t = chu(c.get(link, follow_redirects=True))
        self.assertIn("đã đến ngày hẹn", t)
        for trang in (t, chu(c.get(f"/lich-hen/?ngay={ngay}")), chu(c.get(f"/?ngay={ngay}"))):
            self.assertIn(str(lh["ma_lh"]), trang)
            self.assertNotIn(link, trang)   # không hiện nút Khám

    def test_lich_den_ngay_co_nut_kham(self):
        lh = lich_xac_nhan()
        c, ngay = dang_nhap(tai_khoan_bs(lh["ma_bac_si"])), lh["thoi_gian_bd"].date().isoformat()
        for trang in (f"/lich-hen/?ngay={ngay}", f"/?ngay={ngay}"):
            self.assertIn(f"/benh-an/kham/{lh['ma_lh']}", chu(c.get(trang)), trang)

    def test_trang_thai_khong_ghi_duoc(self):   # BR-C02
        for tt in ("DA_DAT", "HUY", "VANG_MAT"):
            lh = dong("SELECT * FROM lich_hen WHERE trang_thai = %s ORDER BY ma_lh LIMIT 1", tt)
            self.assertEqual(self.ghi(lh)[1].status_code, 302, tt)
            self.assertIsNone(self.lan_kham(lh), tt)

    def test_bac_si_khac_khong_ghi_duoc(self):   # BR-C02
        lh = lich_xac_nhan()
        c, u = bac_si_khac(lh["ma_bac_si"]), f"/benh-an/kham/{lh['ma_lh']}"
        self.assertEqual(c.get(u).status_code, 404)
        self.assertEqual(c.post(u, data={"tom_tat": "x", "ma_icd10": "J06.9"}).status_code, 404)
        self.assertIsNone(self.lan_kham(lh))

    def test_du_lieu_nhap_sai(self):   # BR-C04 và kiểm tra ở form
        lh = lich_xac_nhan()
        t = thuoc(lh["ma_bn"])
        mot = {"ma_thuoc": [t], "so_luong": ["1"], "lieu_dung": ["a"]}
        for sai in ({**mot, "so_luong": ["0"]}, {**mot, "so_luong": ["-1"]}, {**mot, "so_luong": ["abc"]},
                    {**mot, "so_luong": ["9" * 11]}, {**mot, "lieu_dung": [" "]},
                    {"ma_thuoc": [t, t], "so_luong": ["1", "1"], "lieu_dung": ["a", "b"]},
                    {"tom_tat": ""}, {"ma_icd10_phu": ["J06.9"]}, {"ma_icd10": "ZZZ"}):
            self.assertIn("Không lưu được", chu(self.ghi(lh, **sai)[1]), sai)
        self.assertIsNone(self.lan_kham(lh))

    # ----- Kê đơn, hủy (BR-C03, C05) -----
    def test_ke_don_huy_don_huy_chan_doan(self):
        lh = lich_xac_nhan()
        c, _ = self.ghi(lh)
        k = self.lan_kham(lh)
        u, don = f"/benh-an/lan-kham/{k}/ke-don", {"ma_thuoc": thuoc(lh["ma_bn"]), "so_luong": "3", "lieu_dung": "sáng 1"}
        self.assertIn("ít nhất một thuốc", chu(c.post(u, data={})))
        self.assertEqual(c.post(u, data=don).status_code, 302)
        d = gia_tri("SELECT ma_don FROM don_thuoc WHERE ma_lan_kham = %s", k)
        cd = gia_tri("SELECT ma_chan_doan FROM chan_doan WHERE ma_lan_kham = %s", k)
        huy_don, huy_cd = f"/benh-an/don/{d}/huy", f"/benh-an/chan-doan/{cd}/huy"

        self.assertIn("chẩn đoán hiệu lực cuối cùng", chu(c.post(huy_cd, follow_redirects=True)))
        khac, bn = bac_si_khac(lh["ma_bac_si"]), dang_nhap(lh["tk_bn"])
        self.assertEqual((khac.post(huy_don).status_code, khac.get(u).status_code), (404, 404))
        self.assertIn(f"Đơn {d}<", chu(bn.get("/benh-an/cua-toi")))

        c.post(huy_don)
        self.assertEqual(gia_tri("SELECT trang_thai FROM don_thuoc WHERE ma_don = %s", d), "DA_HUY")
        self.assertEqual(c.post(huy_don).status_code, 404)
        self.assertNotIn(f"Đơn {d}<", chu(bn.get("/benh-an/cua-toi")))   # bệnh nhân chỉ thấy đơn hiệu lực
        c.post(huy_cd)
        self.assertEqual(gia_tri("SELECT trang_thai FROM chan_doan WHERE ma_chan_doan = %s", cd), "DA_HUY")
        t = chu(c.get(f"/benh-an/{lh['ma_bn']}"))   # bác sĩ vẫn thấy lịch sử
        self.assertIn("Đã hủy", t)
        self.assertIn("sáng 1", t)
        self.assertIn("ít nhất một chẩn đoán hiệu lực", chu(c.post(u, data=don)))

    # ----- Dị ứng, hồ sơ, danh mục -----
    def test_ghi_nhan_di_ung(self):
        u, d = f"/benh-an/{benh_nhan(KHONG_DI_UNG)['ma_bn']}/di-ung", {"ma_hoat_chat": "1", "ghi_chu": "mẩn"}
        c = dang_nhap("bs01")
        self.assertIn("Đã ghi nhận dị ứng", chu(c.post(u, data=d, follow_redirects=True)))
        self.assertIn("đã được ghi nhận cho bệnh nhân", chu(c.post(u, data=d, follow_redirects=True)))

    def test_benh_nhan_chi_thay_ho_so_cua_minh(self):   # BR-C06
        t = chu(dang_nhap("bn0001").get("/benh-an/cua-toi?ma_bn=2"))
        cua_minh = adm.execute("SELECT ma_lan_kham FROM lan_kham JOIN lich_hen USING (ma_lh)"
                               " JOIN tai_khoan USING (ma_bn) WHERE ten_dang_nhap = 'bn0001'").fetchall()
        self.assertTrue(cua_minh)
        self.assertEqual({int(x) for x in re.findall(r'id="lk-(\d+)"', t)}, {r["ma_lan_kham"] for r in cua_minh})

    def test_vai_tro_khac_khong_ghi_duoc(self):   # BR-C06
        for u in ("lt21", "bn0001", "qt27"):
            c = dang_nhap(u)
            for p in ("1/di-ung", "don/1/huy", "chan-doan/1/huy", "kham/1"):
                self.assertEqual(c.post("/benh-an/" + p, data={"ma_hoat_chat": "1"}).status_code, 403, (u, p))

    def test_danh_muc(self):   # T05: mục đã dùng trong hồ sơ không sửa được
        c = dang_nhap("qt27")
        d = {"ten_thuoc": "Thuốc thử", "dang_bao_che": "viên", "ham_luong": "1 mg"}
        self.assertEqual(c.post("/danh-muc/thuoc/them", data={**d, "ma_hoat_chat": ["1"], "ham_luong_hc": ["1 mg"]})
                         .status_code, 302)
        moi = gia_tri("SELECT ma_thuoc FROM thuoc WHERE ten_thuoc = 'Thuốc thử'")
        da_ke = gia_tri("SELECT min(ma_thuoc) FROM chi_tiet_don_thuoc")
        self.assertEqual(c.post(f"/danh-muc/thuoc/{moi}", data={**d, "viec": "thuoc"}).status_code, 302)
        self.assertIn("đã xuất hiện trong đơn", chu(c.post(f"/danh-muc/thuoc/{da_ke}", data={**d, "viec": "thuoc"})))
        icd = {"ma": "z99.9", "ten": "Mã thử"}
        self.assertEqual(c.post("/danh-muc/icd10", data=icd).status_code, 302)
        self.assertIn("đã có trong danh mục", chu(c.post("/danh-muc/icd10", data=icd)))


if __name__ == "__main__":
    unittest.main()
