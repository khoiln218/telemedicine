"""Quản trị danh mục: thuốc, hoạt chất, thành phần thuốc, mã ICD-10.

r_quan_tri_danh_muc được xem, thêm, sửa; không xóa. Mục đã dùng trong hồ sơ bị trigger T05 chặn sửa.
"""
import psycopg
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

import auth
import db

bp = Blueprint("danh_muc", __name__, url_prefix="/danh-muc")
CHI_QUAN_TRI = auth.can_vai_tro("QUAN_TRI_DANH_MUC")


def _truy_van(sql, tham_so=None):
    with db.phien_lam_viec(session["user"]) as conn:
        return conn.execute(sql, tham_so).fetchall()


def _ghi(cac_lenh, thanh_cong):
    """Chạy các lệnh (sql, tham số) trong một giao dịch; True nếu thành công."""
    try:
        with db.phien_lam_viec(session["user"]) as conn:
            for sql, tham_so in cac_lenh:
                conn.execute(sql, tham_so)
    except psycopg.Error as e:
        flash("Không lưu được: " + db.loi_csdl(e))
        return False
    flash(thanh_cong, "ok")
    return True


def _nhap(*ten):
    gia_tri = [request.form.get(t, "").strip() for t in ten]
    if not all(gia_tri):
        flash("Không lưu được: cần điền đủ các ô.")
        return None
    return gia_tri


@bp.get("/thuoc")
@CHI_QUAN_TRI
def thuoc():
    q = request.args.get("q", "").strip()
    rows = _truy_van(
        "SELECT t.*, string_agg(h.ten_hoat_chat || ' ' || th.ham_luong, ', ' ORDER BY h.ten_hoat_chat) AS thanh_phan"
        " FROM thuoc t LEFT JOIN thuoc_hoat_chat th USING (ma_thuoc) LEFT JOIN hoat_chat h USING (ma_hoat_chat)"
        " WHERE t.ten_thuoc ILIKE '%%' || %s || '%%' GROUP BY t.ma_thuoc ORDER BY t.ma_thuoc", (q,))
    return render_template("danh_muc_thuoc.html", rows=rows, q=q)


@bp.route("/thuoc/them", methods=["GET", "POST"])
@CHI_QUAN_TRI
def them_thuoc():
    f = request.form
    # Mỗi dòng thành phần gồm (hoạt chất, hàm lượng)
    dong = [(hc.strip(), hl.strip()) for hc, hl in zip(f.getlist("ma_hoat_chat"), f.getlist("ham_luong_hc"))]
    if request.method == "POST":
        v = _nhap("ten_thuoc", "dang_bao_che", "ham_luong")
        if v and (not dong or not all(hc and hl for hc, hl in dong)):
            flash("Không lưu được: cần ít nhất một thành phần, mỗi dòng đủ hoạt chất và hàm lượng.")
            v = None
        # Thuốc và thành phần cùng giao dịch: không để thuốc thiếu thành phần (kiểm tra dị ứng dựa vào đó)
        if v and _ghi([("WITH t AS (INSERT INTO thuoc (ten_thuoc, dang_bao_che, ham_luong) VALUES (%s, %s, %s)"
                        " RETURNING ma_thuoc) INSERT INTO thuoc_hoat_chat (ma_thuoc, ma_hoat_chat, ham_luong)"
                        " SELECT t.ma_thuoc, x.ma, x.ham_luong FROM t, unnest(%s::int[], %s::text[]) AS x(ma, ham_luong)",
                        (*v, [hc for hc, _ in dong], [hl for _, hl in dong]))], f"Đã thêm thuốc {v[0]}."):
            return redirect(url_for("danh_muc.thuoc"))
    return render_template("danh_muc_thuoc_them.html", f=f, dong=dong or [("", "")],
                           hoat_chat=_truy_van("SELECT * FROM hoat_chat ORDER BY ten_hoat_chat"))


@bp.route("/thuoc/<int:ma_thuoc>", methods=["GET", "POST"])
@CHI_QUAN_TRI
def thuoc_ct(ma_thuoc):
    t = _truy_van("SELECT * FROM thuoc WHERE ma_thuoc = %s", (ma_thuoc,))
    if not t:
        abort(404)
    if request.method == "POST":
        viec, lenh = request.form.get("viec"), None
        if viec == "thuoc" and (v := _nhap("ten_thuoc", "dang_bao_che", "ham_luong")):
            lenh = ("UPDATE thuoc SET ten_thuoc = %s, dang_bao_che = %s, ham_luong = %s WHERE ma_thuoc = %s",
                    (*v, ma_thuoc))
        elif viec == "them_hc" and (v := _nhap("ma_hoat_chat", "ham_luong_hc")):
            lenh = ("INSERT INTO thuoc_hoat_chat (ma_thuoc, ma_hoat_chat, ham_luong) VALUES (%s, %s, %s)",
                    (ma_thuoc, *v))
        elif viec == "sua_hc" and (v := _nhap("ham_luong_hc", "ma_hoat_chat")):
            lenh = ("UPDATE thuoc_hoat_chat SET ham_luong = %s WHERE ma_hoat_chat = %s AND ma_thuoc = %s",
                    (*v, ma_thuoc))
        if lenh and _ghi([lenh], "Đã lưu."):
            return redirect(url_for("danh_muc.thuoc_ct", ma_thuoc=ma_thuoc))
    thanh_phan = _truy_van(
        "SELECT th.*, h.ten_hoat_chat FROM thuoc_hoat_chat th JOIN hoat_chat h USING (ma_hoat_chat)"
        " WHERE th.ma_thuoc = %s ORDER BY h.ten_hoat_chat", (ma_thuoc,))
    return render_template("danh_muc_thuoc_ct.html", t=t[0], thanh_phan=thanh_phan,
                           hoat_chat=_truy_van("SELECT * FROM hoat_chat ORDER BY ten_hoat_chat"))


@bp.route("/hoat-chat", methods=["GET", "POST"])
@CHI_QUAN_TRI
def hoat_chat():
    sua = request.args.get("sua", type=int)
    if request.method == "POST" and (v := _nhap("ten")):
        lenh = (("UPDATE hoat_chat SET ten_hoat_chat = %s WHERE ma_hoat_chat = %s", (v[0], sua)) if sua
                else ("INSERT INTO hoat_chat (ten_hoat_chat) VALUES (%s)", v))
        if _ghi([lenh], f"Đã lưu hoạt chất {v[0]}."):
            return redirect(url_for("danh_muc.hoat_chat"))
    q = request.args.get("q", "").strip()
    rows = _truy_van(
        "SELECT h.ma_hoat_chat AS ma, h.ten_hoat_chat AS ten, count(th.ma_thuoc) AS so"
        " FROM hoat_chat h LEFT JOIN thuoc_hoat_chat th USING (ma_hoat_chat)"
        " WHERE h.ten_hoat_chat ILIKE '%%' || %s || '%%' GROUP BY h.ma_hoat_chat ORDER BY h.ma_hoat_chat", (q,))
    dang = sua and _truy_van("SELECT ten_hoat_chat AS ten FROM hoat_chat WHERE ma_hoat_chat = %s", (sua,))
    return render_template("danh_muc_don.html", loai="hoat_chat", rows=rows, q=q, dang=dang and dang[0],
                           f=request.form)


@bp.route("/icd10", methods=["GET", "POST"])
@CHI_QUAN_TRI
def icd10():
    sua = request.args.get("sua", "")
    if request.method == "POST":
        if sua:   # mã là khóa chính: chỉ sửa mô tả
            v = _nhap("ten")
            lenh = v and ("UPDATE ma_icd10 SET mo_ta = %s WHERE ma_icd10 = %s", (v[0], sua))
        else:
            v = _nhap("ma", "ten")
            lenh = v and ("INSERT INTO ma_icd10 (ma_icd10, mo_ta) VALUES (upper(%s), %s)", v)
        if lenh and _ghi([lenh], "Đã lưu mã ICD-10."):
            return redirect(url_for("danh_muc.icd10"))
    q = request.args.get("q", "").strip()
    rows = _truy_van("SELECT ma_icd10 AS ma, mo_ta AS ten FROM ma_icd10"
                     " WHERE ma_icd10 ILIKE %(q)s || '%%' OR mo_ta ILIKE '%%' || %(q)s || '%%' ORDER BY ma_icd10",
                     {"q": q})
    dang = sua and _truy_van("SELECT ma_icd10 AS ma, mo_ta AS ten FROM ma_icd10 WHERE ma_icd10 = %s", (sua,))
    return render_template("danh_muc_don.html", loai="icd10", rows=rows, q=q, dang=dang and dang[0],
                           f=request.form)
