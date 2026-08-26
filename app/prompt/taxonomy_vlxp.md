<!-- Giá trị HẠT GIỐNG cho phong cách VLXP. Nguồn sự thật lúc chạy vẫn là bảng `taxonomy_version`
     nếu người dùng chọn một phiên bản; nếu không, dùng file này. -->

# Bộ luật liệt kê case theo cây thành phần (phong cách VLXP)

Duyệt màn hình theo cây thành phần giao diện, từ khái quát đến cụ thể. Mỗi lá là một case; đặt
`section` = đường dẫn nhánh (ngăn bằng ` > `). Cột `group` bên phải chỉ để giữ **độ phủ nội bộ**,
không hiển thị.

| Nhánh `section` | Liệt kê case | group |
|---|---|---|
| **Giao diện > Giao diện chung** | Bố cục, tiêu đề, cột bảng, phân trang, trạng thái rỗng đúng thiết kế; giá trị mặc định của từng control | A |
| **Giao diện > Chế độ màn hình** | Mở tạo mới / mở sửa / mở xem chi tiết: trường nào khoá, trường nào chỉ đọc theo điều kiện | A |
| **Kiểm tra validate > `<từng control>`** | Mỗi ô nhập/dropdown/nút một nhánh con. Text: bỏ trống trường bắt buộc, vượt độ dài 1 ký tự, sai định dạng, mã trùng. Dropdown: liệt kê đủ giá trị, chọn / bỏ chọn. Cặp ngày: ngày kết thúc ≤ ngày bắt đầu | B |
| **Liên động > `<cặp trường>`** | Mỗi cặp phụ thuộc: đổi trường A thì trường B nạp lại / bị xoá | C |
| **Nghiệp vụ > `<nhánh điều kiện>`** | Mỗi nhánh trong tài liệu một case. Với CTĐT: đủ TH1/TH2/TH3 | D |
| **Lưu thành công > `<nhánh>`** | Mỗi nhánh nghiệp vụ ≥ 1 case lưu được, kèm bước kiểm chứng dữ liệu **sau khi lưu** | **E** |
| **Phân quyền & phân miền** | ≥ 3 case: quản trị hệ thống thấy toàn bộ; người dùng thường bị lọc theo tổ chức; vào thẳng URL bản ghi ngoài phạm vi quản lý. Nhớ hai tầng phân quyền (tổ chức VLXP + capability Moodle) | **F** |
| **Chặn phía server** | Gửi thẳng giá trị mà giao diện không cho chọn: bản ghi ngừng hoạt động (`status = 2`), ngoài phạm vi quản lý, chọn chính nó/con làm cha | **G** |
| **Ảnh hưởng chéo > `<cặp màn>`** | Từ Bộ ngữ cảnh: thao tác ở màn này làm đổi dữ liệu ở màn khác (vd hoàn thành ca thi → phát hành chứng chỉ) | H |

## Ma trận biến thể

Trong một nhánh, nếu một mục đích có nhiều điều kiện (đồng bộ / chưa đồng bộ, hợp lệ / thiếu / sai),
trải thành **nhiều case liên tiếp cùng `section`**: case đầu ghi đủ `title`, các case sau để `title`
rỗng và chỉ đổi tiền điều kiện/dữ liệu.

## Sheet API

Nếu tài liệu mô tả API: bước là thao tác gọi API (thiếu/sai/hết hạn `sesskey`, từng parameter với
biến thể hợp lệ/thiếu/sai/rỗng/khoảng trắng/ký tự đặc biệt); kỳ vọng là mã HTTP + nội dung body,
vẫn đánh số mirror bước.

---
