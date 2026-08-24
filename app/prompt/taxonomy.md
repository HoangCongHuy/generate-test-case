<!-- Giá trị HẠT GIỐNG. Nguồn sự thật lúc chạy là bảng `taxonomy_version` trong CSDL
     (SRS FR-3.7). Sửa ở màn UI-12, không sửa file này. -->

# Taxonomy — bộ luật liệt kê case

| Nhóm | Nội dung | Cách liệt kê | Ưu tiên |
|---|---|---|---|
| **A** | Hiển thị và chế độ màn hình | Mở tạo mới; mở sửa; mở xem chi tiết (trường bị khoá); giá trị mặc định; trường chỉ đọc khi điều kiện chưa thoả | Thấp |
| **B** | Kiểm tra dữ liệu từng trường | Mỗi trường bắt buộc → 1 case bỏ trống; có giới hạn độ dài → 1 case vượt 1 ký tự; kiểu số/định dạng → 1 case sai định dạng; trường mã → 1 case trùng; cặp ngày → 1 case ngày kết thúc ≤ ngày bắt đầu | Trung bình |
| **C** | Liên động giữa các trường | Mỗi cặp trường phụ thuộc nhau → case đổi trường A thì trường B có nạp lại/bị xoá không | Trung bình |
| **D** | Nhánh nghiệp vụ | Mỗi nhánh điều kiện trong tài liệu → 1 case. Với VLXP: bắt buộc đủ TH1/TH2/TH3 | Trung bình |
| **E** | Lưu thành công | Mỗi nhánh nghiệp vụ ít nhất 1 case lưu được, kèm bước kiểm chứng dữ liệu sau khi lưu | **Cao** |
| **F** | Phân quyền và phân miền | Bắt buộc ≥ 3 case: quản trị hệ thống thấy toàn bộ; người dùng thường bị lọc theo tổ chức; vào thẳng URL của bản ghi ngoài phạm vi quản lý | **Cao** |
| **G** | Chặn phía server khi bỏ qua giao diện | Gửi thẳng giá trị mà giao diện không cho chọn: bản ghi ngừng hoạt động, ngoài phạm vi quản lý, chọn chính nó/con làm cha | **Cao** |
| **H** | Ảnh hưởng chéo | Từ các cặp phụ thuộc nêu trong Bộ ngữ cảnh: thao tác ở màn này làm đổi dữ liệu ở màn khác | Trung bình |

---
