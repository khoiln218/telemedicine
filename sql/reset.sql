-- Tạo lại CSDL với dữ liệu demo mới. XÓA toàn bộ dữ liệu hiện có của CSDL đích.
-- Chạy từ thư mục gốc repo, sau khi đã dừng ứng dụng:
--   psql -d postgres -f sql/reset.sql                      (CSDL telemedicine, 91 ngày dữ liệu)
--   psql -d postgres -v so_ngay=365 -f sql/reset.sql       (1 năm dữ liệu)
--   psql -d postgres -v db=telemedicine_thu -f sql/reset.sql   (CSDL khác, giữ nguyên telemedicine)
\set ON_ERROR_STOP on
\if :{?db}
\else
\set db telemedicine
\endif

DROP DATABASE IF EXISTS :"db";
CREATE DATABASE :"db" ENCODING 'UTF8' TEMPLATE template0;
\c :"db"
\encoding UTF8

\ir schema.sql
\ir A_trigger_view.sql
\ir B_trigger_view.sql
\ir C_trigger_view.sql
\ir seed.sql
\ir rbac.sql
\echo Xong: CSDL :db đã có dữ liệu demo mới.
