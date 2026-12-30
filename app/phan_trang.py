"""Phân trang dùng chung. Câu truy vấn thêm cột count(*) OVER() AS tong và LIMIT %s OFFSET %s."""
from flask import request, url_for

SO_MOI_TRANG = 20


def trang_hien_tai():
    return max(1, min(request.args.get("trang", 1, type=int), 100_000))


def gioi_han():
    """(LIMIT, OFFSET) của trang đang xem."""
    return SO_MOI_TRANG, (trang_hien_tai() - 1) * SO_MOI_TRANG


def thong_tin(rows):
    trang, tong = trang_hien_tai(), rows[0]["tong"] if rows else 0
    so_trang = -(-tong // SO_MOI_TRANG)
    # Số trang cần hiện: đầu, cuối, quanh trang đang xem; None là dấu "…"
    hien = sorted({n for n in (1, so_trang, trang - 1, trang, trang + 1) if 1 <= n <= so_trang})
    day = []
    for n in hien:
        if day and n - day[-1] > 1:
            day.append(None)
        day.append(n)
    tu = (trang - 1) * SO_MOI_TRANG + 1
    return {"trang": trang, "so_trang": so_trang, "tong": tong, "day": day, "tu": tu, "den": tu + len(rows) - 1}


def url_trang(n):
    """URL của trang n, giữ nguyên các bộ lọc đang chọn."""
    return url_for(request.endpoint, **request.view_args, **{**request.args.to_dict(), "trang": n})
