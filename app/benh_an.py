"""Mảng C: ghi lần khám, kê đơn và tra cứu bệnh án."""
import psycopg
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

import auth
import db
import phan_trang
from lich_hen import kham_duoc

bp = Blueprint("benh_an", __name__, url_prefix="/benh-an")


def _lich_cua_bac_si(conn, ma_lh, user):
    return conn.execute(
        "SELECT l.*, bn.ho_ten, bn.ngay_sinh, k.ma_lan_kham"
        " FROM lich_hen l JOIN benh_nhan bn USING (ma_bn)"
        " LEFT JOIN lan_kham k USING (ma_lh)"
        " WHERE l.ma_lh = %s AND l.ma_bac_si = %s",
        (ma_lh, user["ma_nv"])).fetchone()


def _di_ung(conn, ma_bn):
    return conn.execute(
        "SELECT d.*, h.ten_hoat_chat FROM di_ung d JOIN hoat_chat h USING (ma_hoat_chat)"
        " WHERE d.ma_bn = %s ORDER BY h.ten_hoat_chat", (ma_bn,)).fetchall()


def _danh_muc_ke_don(conn):
    return conn.execute(
        "SELECT t.*, array_remove(array_agg(h.ma_hoat_chat), NULL) AS hoat_chat"
        " FROM thuoc t LEFT JOIN thuoc_hoat_chat th USING (ma_thuoc)"
        " LEFT JOIN hoat_chat h USING (ma_hoat_chat) GROUP BY t.ma_thuoc ORDER BY t.ten_thuoc").fetchall()


def _doc_dong_thuoc(f):
    ma, so, lieu = f.getlist("ma_thuoc"), f.getlist("so_luong"), f.getlist("lieu_dung")
    if not (len(ma) == len(so) == len(lieu)):
        raise ValueError("Thông tin dòng thuốc không hợp lệ.")
    dong = [(int(t), int(n), l.strip()) for t, n, l in zip(ma, so, lieu)]
    if any(t <= 0 or n <= 0 or not l for t, n, l in dong):
        raise ValueError("Mỗi dòng cần thuốc, số lượng dương và liều dùng.")
    if len({t for t, _, _ in dong}) != len(dong):
        raise ValueError("Một thuốc chỉ xuất hiện một lần trong đơn.")
    return dong


@bp.route("/")
@auth.can_vai_tro("BAC_SI")
def danh_sach():
    user = session["user"]
    with db.phien_lam_viec(user) as conn:
        rows = conn.execute(
            "SELECT l.ma_lh, l.ma_bn, l.thoi_gian_bd, l.ly_do_kham, bn.ho_ten, k.ma_lan_kham, count(*) OVER() AS tong"
            " FROM lich_hen l JOIN benh_nhan bn USING (ma_bn) LEFT JOIN lan_kham k USING (ma_lh)"
            " WHERE l.ma_bac_si = %s AND l.trang_thai = 'HOAN_THANH'"
            " ORDER BY (k.ma_lan_kham IS NOT NULL), l.thoi_gian_bd DESC, l.ma_lh DESC"
            " LIMIT %s OFFSET %s", (user["ma_nv"], *phan_trang.gioi_han())).fetchall()
    return render_template("benh_an_ds.html", rows=rows, p=phan_trang.thong_tin(rows))


def _lich_su(conn, ma_bn):
    """Giữ cả bản ghi đã hủy; view tổng hợp chỉ chứa chẩn đoán và đơn hiệu lực."""
    lan = conn.execute(
        "SELECT k.*, l.ma_bac_si, nv.ho_ten AS ten_bac_si FROM lan_kham k"
        " JOIN lich_hen l USING (ma_lh) JOIN nhan_vien nv ON nv.ma_nv = l.ma_bac_si"
        " WHERE l.ma_bn = %s ORDER BY k.thoi_diem_kham DESC", (ma_bn,)).fetchall()
    for k in lan:
        k["chan_doan"] = conn.execute(
            "SELECT cd.*, i.mo_ta FROM chan_doan cd JOIN ma_icd10 i USING (ma_icd10)"
            " WHERE ma_lan_kham = %s ORDER BY la_chan_doan_chinh DESC, ma_chan_doan",
            (k["ma_lan_kham"],)).fetchall()
        k["don"] = conn.execute(
            "SELECT * FROM don_thuoc WHERE ma_lan_kham = %s ORDER BY thoi_diem_ke DESC",
            (k["ma_lan_kham"],)).fetchall()
        for d in k["don"]:
            d["thuoc"] = conn.execute(
                "SELECT t.ten_thuoc, t.ham_luong, c.so_luong, c.lieu_dung"
                " FROM chi_tiet_don_thuoc c JOIN thuoc t USING (ma_thuoc)"
                " WHERE c.ma_don = %s ORDER BY t.ten_thuoc", (d["ma_don"],)).fetchall()
    return lan


@bp.route("/<int:ma_bn>")
@auth.can_vai_tro("BAC_SI")
def chi_tiet(ma_bn):
    with db.phien_lam_viec(session["user"]) as conn:
        bn = conn.execute("SELECT * FROM benh_nhan WHERE ma_bn = %s", (ma_bn,)).fetchone()
        if bn is None:
            abort(404)
        lan, di_ung = _lich_su(conn, ma_bn), _di_ung(conn, ma_bn)
        hoat_chat = conn.execute("SELECT * FROM hoat_chat ORDER BY ten_hoat_chat").fetchall()
    return render_template("benh_an_ct.html", bn=bn, lan=lan, di_ung=di_ung, hoat_chat=hoat_chat)


@bp.route("/cua-toi")
@auth.can_vai_tro("BENH_NHAN")
def cua_toi():
    # Chỉ đọc view đã cấp cho bệnh nhân; ma_bn do backend đặt trong transaction.
    with db.phien_lam_viec(session["user"]) as conn:
        rows = conn.execute(
            "SELECT * FROM v_ho_so_cua_toi ORDER BY thoi_diem_kham DESC, ma_lan_kham DESC").fetchall()
        di_ung = conn.execute("SELECT * FROM v_di_ung_cua_toi ORDER BY ten_hoat_chat").fetchall()
    # dict giữ thứ tự lần xuất hiện theo thời gian khám.
    lan = {}
    for r in rows:
        lan.setdefault(r["ma_lan_kham"], {"grouper": r["ma_lan_kham"], "list": []})["list"].append(r)
    return render_template("benh_an_cua_toi.html", lan=lan.values(), di_ung=di_ung)


@bp.route("/kham/<int:ma_lh>", methods=["GET", "POST"])
@auth.can_vai_tro("BAC_SI")
def kham(ma_lh):
    user = session["user"]
    with db.phien_lam_viec(user) as conn:
        lich = _lich_cua_bac_si(conn, ma_lh, user)
        if lich is None:
            abort(404)
        if not kham_duoc(lich):
            flash(f"Lịch {ma_lh} chưa ghi được lần khám: lịch phải được xác nhận và đã đến ngày hẹn.")
            return redirect(url_for("lich_hen.danh_sach", ngay=lich["thoi_gian_bd"].date().isoformat()))
        di_ung = _di_ung(conn, lich["ma_bn"])
        icd = conn.execute("SELECT * FROM ma_icd10 ORDER BY ma_icd10").fetchall()
        thuoc = _danh_muc_ke_don(conn)
    f = request.form
    if request.method == "POST":
        try:
            tom_tat = f.get("tom_tat", "").strip()
            ma_icd = f.get("ma_icd10", "").strip()
            if not tom_tat or not ma_icd:
                raise ValueError("Cần tóm tắt và ít nhất một chẩn đoán.")
            ma_phu = [m for m in f.getlist("ma_icd10_phu") if m]
            if len(set([ma_icd, *ma_phu])) != 1 + len(ma_phu):
                raise ValueError("Mỗi mã chẩn đoán chỉ được chọn một lần.")
            dong = _doc_dong_thuoc(f)
            with db.phien_lam_viec(user) as conn:
                # Kiểm tra lại trong giao dịch; trigger vẫn là nơi kiểm soát cuối cùng.
                hien_tai = _lich_cua_bac_si(conn, ma_lh, user)
                if not hien_tai or not kham_duoc(hien_tai):
                    abort(403)
                # Bác sĩ lưu lần khám thì lịch chuyển hoàn thành, trong cùng giao dịch (BR-B08, BR-C02)
                if hien_tai["trang_thai"] == "DA_XAC_NHAN":
                    conn.execute("SELECT hoan_thanh_lich_hen(%s)", (ma_lh,))
                k = conn.execute(
                    "INSERT INTO lan_kham (ma_lh, thoi_diem_kham, tom_tat, created_by)"
                    " VALUES (%s, LOCALTIMESTAMP, %s, %s) RETURNING ma_lan_kham",
                    (ma_lh, tom_tat, user["ten_dang_nhap"])).fetchone()["ma_lan_kham"]
                conn.execute(
                    "INSERT INTO chan_doan (ma_lan_kham, ma_icd10, la_chan_doan_chinh)"
                    " VALUES (%s, %s, TRUE)", (k, ma_icd))
                for m in ma_phu:
                    conn.execute("INSERT INTO chan_doan (ma_lan_kham, ma_icd10, la_chan_doan_chinh)"
                                 " VALUES (%s, %s, FALSE)", (k, m))
                if dong:
                    _luu_don(conn, k, user, dong)
            flash("Đã lưu lần khám.", "ok")
            return redirect(url_for("benh_an.chi_tiet", ma_bn=lich["ma_bn"]))
        except (ValueError, psycopg.Error) as e:
            flash("Không lưu được: " + (db.loi_csdl(e) if isinstance(e, psycopg.Error) else str(e)))
    return render_template("benh_an_kham.html", lich=lich, di_ung=di_ung, icd=icd, thuoc=thuoc,
                           f=f, di_ung_ids=[d["ma_hoat_chat"] for d in di_ung])


def _luu_don(conn, k, user, dong):
    d = conn.execute(
        "INSERT INTO don_thuoc (ma_lan_kham, thoi_diem_ke, created_by)"
        " VALUES (%s, LOCALTIMESTAMP, %s) RETURNING ma_don",
        (k, user["ten_dang_nhap"])).fetchone()["ma_don"]
    for t, n, l in dong:
        conn.execute("INSERT INTO chi_tiet_don_thuoc (ma_don, ma_thuoc, so_luong, lieu_dung)"
                     " VALUES (%s, %s, %s, %s)", (d, t, n, l))


@bp.route("/lan-kham/<int:ma_lan_kham>/ke-don", methods=["GET", "POST"])
@auth.can_vai_tro("BAC_SI")
def ke_don(ma_lan_kham):
    user = session["user"]
    with db.phien_lam_viec(user) as conn:
        k = conn.execute(
            "SELECT k.*, l.ma_bn, bn.ho_ten FROM lan_kham k JOIN lich_hen l USING (ma_lh)"
            " JOIN benh_nhan bn USING (ma_bn)"
            " WHERE k.ma_lan_kham = %s AND l.ma_bac_si = %s",
            (ma_lan_kham, user["ma_nv"])).fetchone()
        if not k:
            abort(404)
        di_ung = _di_ung(conn, k["ma_bn"])
        thuoc = _danh_muc_ke_don(conn)
    f = request.form
    if request.method == "POST":
        try:
            dong = _doc_dong_thuoc(f)
            if not dong:
                raise ValueError("Đơn cần ít nhất một thuốc.")
            with db.phien_lam_viec(user) as conn:
                _luu_don(conn, ma_lan_kham, user, dong)
            flash("Đã lưu đơn thuốc.", "ok")
            return redirect(url_for("benh_an.chi_tiet", ma_bn=k["ma_bn"]))
        except (ValueError, psycopg.Error) as e:
            flash("Không lưu được đơn: " + (db.loi_csdl(e) if isinstance(e, psycopg.Error) else str(e)))
    return render_template("benh_an_ke_don.html", k=k, di_ung=di_ung, thuoc=thuoc, f=f,
                           di_ung_ids=[d["ma_hoat_chat"] for d in di_ung])


@bp.post("/don/<int:ma_don>/huy")
@auth.can_vai_tro("BAC_SI")
def huy_don(ma_don):
    user = session["user"]
    try:
        with db.phien_lam_viec(user) as conn:
            d = conn.execute(
                "SELECT d.ma_don, l.ma_bn FROM don_thuoc d JOIN lan_kham k USING (ma_lan_kham)"
                " JOIN lich_hen l USING (ma_lh) WHERE d.ma_don = %s AND l.ma_bac_si = %s"
                " AND d.trang_thai = 'HIEU_LUC'", (ma_don, user["ma_nv"])).fetchone()
            if not d:
                abort(404)
            conn.execute("UPDATE don_thuoc SET trang_thai = 'DA_HUY' WHERE ma_don = %s", (ma_don,))
        flash("Đã hủy đơn, lịch sử được giữ lại.", "ok")
        return redirect(url_for("benh_an.chi_tiet", ma_bn=d["ma_bn"]))
    except psycopg.Error as e:
        flash("Không hủy được đơn: " + db.loi_csdl(e))
        return redirect(url_for("benh_an.danh_sach"))


@bp.post("/chan-doan/<int:ma_chan_doan>/huy")
@auth.can_vai_tro("BAC_SI")
def huy_chan_doan(ma_chan_doan):
    user = session["user"]
    try:
        with db.phien_lam_viec(user) as conn:
            c = conn.execute(
                "SELECT cd.ma_chan_doan, l.ma_bn FROM chan_doan cd"
                " JOIN lan_kham k USING (ma_lan_kham) JOIN lich_hen l USING (ma_lh)"
                " WHERE cd.ma_chan_doan = %s AND l.ma_bac_si = %s AND cd.trang_thai = 'HIEU_LUC'",
                (ma_chan_doan, user["ma_nv"])).fetchone()
            if not c:
                abort(404)
            # Trigger BR-C03 chặn hủy chẩn đoán cuối nếu còn đơn hiệu lực.
            conn.execute("UPDATE chan_doan SET trang_thai = 'DA_HUY' WHERE ma_chan_doan = %s",
                         (ma_chan_doan,))
        flash("Đã hủy chẩn đoán, lịch sử được giữ lại.", "ok")
        return redirect(url_for("benh_an.chi_tiet", ma_bn=c["ma_bn"]))
    except psycopg.Error as e:
        flash("Không hủy được chẩn đoán: " + db.loi_csdl(e))
        return redirect(url_for("benh_an.danh_sach"))


@bp.post("/<int:ma_bn>/di-ung")
@auth.can_vai_tro("BAC_SI")
def them_di_ung(ma_bn):
    try:
        with db.phien_lam_viec(session["user"]) as conn:
            conn.execute("INSERT INTO di_ung (ma_bn, ma_hoat_chat, ghi_chu) VALUES (%s, %s, %s)",
                         (ma_bn, int(request.form["ma_hoat_chat"]), request.form.get("ghi_chu", "").strip()))
        flash("Đã ghi nhận dị ứng.", "ok")
    except (ValueError, psycopg.Error) as e:
        flash("Không ghi được dị ứng: " + (db.loi_csdl(e) if isinstance(e, psycopg.Error) else str(e)))
    return redirect(url_for("benh_an.chi_tiet", ma_bn=ma_bn))
