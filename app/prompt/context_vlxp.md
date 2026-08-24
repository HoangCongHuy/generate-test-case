# Bộ ngữ cảnh VLXP / VLMS

Trích và biên tập từ TL-01 và TL-05. Đây là phần bù cho việc hệ thống không đọc mã nguồn.

1. **Phân miền theo tổ chức.** Gần như mọi chức năng lọc dữ liệu theo cây tổ chức của người dùng.
   Quản trị hệ thống bỏ qua toàn bộ bộ lọc; người dùng thường chỉ thấy tổ chức mình được gán và
   các đơn vị con. → Mọi chức năng phải có ít nhất một case cho mỗi nhóm.
2. **Hai cột trạng thái dễ nhầm.** Bảng tổ chức có `status` (1 = hoạt động, 2 = ngừng — cột điều
   khiển giao diện) và `is_active` (cờ nội bộ, không liên quan). Nguồn sự thật cho trạng thái hiển
   thị là `status`. → Phải có case dữ liệu bẩn với `status = 2`.
3. **Hai tầng phân quyền độc lập.** Một chức năng có thể đi qua cả hệ phân quyền theo tổ chức của
   VLXP **và** hệ capability gốc của Moodle. Hai tầng lệch nhau gây lỗi kinh điển: *bản ghi hiện ở
   danh sách nhưng vào chi tiết báo không có quyền*. → Phải có case kiểm cả hai tầng.
4. **Ba trường hợp nghiệp vụ của bản ghi CTĐT.** TH1 chưa bị ràng buộc; TH2 đã có ràng buộc nhưng
   chưa có khoá học/ca thi; TH3 đã có khoá học/ca thi (nhiều trường bị khoá). → Chức năng liên quan
   CTĐT phải phủ đủ ba trường hợp.
5. **Ảnh hưởng chéo cần nhớ.** Ca thi bật cấu hình cấp chứng chỉ → hoàn thành ca thi tự phát hành
   chứng chỉ, phải kiểm chứng bản ghi chứng chỉ được sinh. Sửa điểm ca thi ảnh hưởng tới sổ điểm
   của hoạt động tương ứng.
6. **Bẫy môi trường — đưa vào phần tiền điều kiện, không tính là lỗi.** Sau khi xoá bộ nhớ đệm,
   lần tải trang đầu tiên thường hỏng: bảng chọn dạng cây không hiển thị. Xử lý: tải lại trang.
7. **Nguồn dữ liệu đồng bộ.** Tổ chức, chương trình, nhân sự do các tác vụ đồng bộ sinh ra. Dữ liệu
   chuẩn bị phải ở trạng thái đã đồng bộ, nếu không mọi case phân miền đều sai lệch.

---
