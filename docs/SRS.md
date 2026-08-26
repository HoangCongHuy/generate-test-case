# SRS — Hệ thống sinh testcase từ tài liệu (TestCase Generator)

| | |
|---|---|
| **Mã tài liệu** | SRS-TCGEN-001 |
| **Phiên bản** | 1.5 |
| **Ngày lập** | 2026-08-22 |
| **Ngày cập nhật** | 2026-08-27 |
| **Trạng thái** | Bản thảo — chờ duyệt |
| **Phạm vi áp dụng** | Nội bộ |

---

## 1. Giới thiệu

### 1.1. Mục đích tài liệu

Tài liệu này đặc tả yêu cầu phần mềm cho **TestCase Generator** — một ứng dụng web nội bộ giúp
QA/BA sinh tài liệu testcase thủ công (dạng bảng, nộp được cho khách hàng) từ tài liệu nghiệp vụ,
bằng mô hình ngôn ngữ lớn (LLM).

Tài liệu dùng làm cơ sở thống nhất giữa người đề xuất, người phát triển và người kiểm thử; là căn
cứ nghiệm thu.

### 1.2. Phạm vi sản phẩm

**Trong phạm vi:**

- Nhận tài liệu nghiệp vụ (dán text, upload file, đính ảnh màn hình).
- Sinh danh sách testcase thủ công có cấu trúc, phủ 4 nhóm: hiển thị, kiểm tra dữ liệu (validate),
  luồng nghiệp vụ, phân quyền — mỗi case có độ ưu tiên.
- Cho phép người dùng sửa/thêm/xoá case trên lưới trước khi xuất.
- Xuất file Excel (.xlsx) theo **mẫu biểu của công ty**.
- Hỗ trợ nhiều nhà cung cấp mô hình; mỗi người dùng tự cấu hình API key riêng.
- Cho phép người dùng **tự khai báo mô hình riêng** (điểm cuối, header, mẫu payload, đường dẫn
  lấy kết quả) để gọi model nội bộ, model tự triển khai hoặc gateway của công ty — xem FR-10.
- Đăng nhập, lưu lịch sử các lần sinh.

**Ngoài phạm vi (phiên bản 1.0):**

- Không sinh mã kiểm thử tự động (PHPUnit, Behat, Playwright, Selenium…).
- Không đọc mã nguồn của hệ thống được kiểm thử.
- Không kết nối cơ sở dữ liệu của hệ thống được kiểm thử để lấy dữ liệu mẫu thật.
- Không thực thi testcase, không ghi nhận kết quả chạy thử.
- Không tích hợp Jira/TestRail (dự phòng cho phiên bản sau).
- Không đăng nhập một lần (SSO).

### 1.3. Thuật ngữ và viết tắt

| Thuật ngữ | Giải thích |
|---|---|
| **Testcase** | Một ca kiểm thử thủ công: mã, tiền điều kiện, các bước, dữ liệu, kết quả mong đợi |
| **Bộ ngữ cảnh** (context preset) | Khối tri thức nghiệp vụ/kỹ thuật của một dự án, nạp kèm prompt để mô hình sinh case sát thực tế |
| **Taxonomy** | Bộ luật phân nhóm và liệt kê case (nhóm A–H) |
| **Provider** | Nhà cung cấp mô hình: Anthropic, OpenAI, Google, dịch vụ tương thích OpenAI, hoặc điểm cuối tuỳ chỉnh |
| **OpenAI-compatible** | Dịch vụ phơi API theo chuẩn OpenAI (Ollama, vLLM, LM Studio, OpenRouter, gateway nội bộ) |
| **Hồ sơ mô hình** (provider profile) | Bản khai báo cách gọi một mô hình: điểm cuối, header, mẫu payload, đường dẫn lấy kết quả. Ba loại: gắn sẵn / tương thích OpenAI / tuỳ chỉnh |
| **Mô hình tuỳ chỉnh** | Mô hình do người dùng tự khai báo hoàn toàn bằng hồ sơ loại *tuỳ chỉnh* (mức M3 — xem FR-10) |
| **Lưới** (grid) | Bảng kết quả sửa được trên giao diện trước khi xuất Excel |
| **VLXP/VLMS** | Hệ thống LMS của Viettel — dự án đầu tiên áp dụng công cụ này |
| **Phân miền** | Cơ chế lọc dữ liệu theo cây tổ chức của người dùng trong VLXP |
| **TH1/TH2/TH3** | Ba trường hợp nghiệp vụ của bản ghi CTĐT trong VLXP (xem Phụ lục C) |

### 1.4. Tài liệu tham chiếu

| Mã | Tài liệu | Vai trò |
|---|---|---|
| TL-01 | `vlxp/docs/FEATURE_DEPENDENCY_MAP.md` | Nguồn xây dựng Bộ ngữ cảnh VLXP mặc định |
| TL-02 | `vlxp/artifact/testcase-sua-danh-muc-ctdt.md` | Mẫu chất lượng đầu ra (viết tay, 689 dòng) |
| TL-03 | `vlxp/artifact/testcase_VLMS-3154_programs_edit.md` | Mẫu chất lượng đầu ra (viết tay, 571 dòng) |
| TL-04 | `vlxp/artifact/yeu-cau-ba-don-vi-ap-dung-program-categories-edit.md` | Tài liệu BA đầu vào, cặp đối chứng với TL-02 |
| TL-05 | `vlxp/CLAUDE.md` | Quy ước kỹ thuật và các bẫy dữ liệu của VLXP |
| TL-06 | Mẫu Excel testcase của công ty | **Chưa cung cấp** — xem RR-01 |
| TL-07 | `app/export/templates/mau-testcase-mac-dinh.xlsx` | Mẫu mặc định cài sẵn; sinh lại bằng `scripts/build_default_template.py` |

---

## 2. Mô tả tổng thể

### 2.1. Bối cảnh và lý do

Hiện tại testcase được viết tay hoàn toàn. Hai tài liệu TL-02 và TL-03 cho thấy chi phí thực tế:
mỗi màn hình tốn 500–700 dòng và nhiều giờ công. Ngoài chi phí, còn hai vấn đề:

1. **Không đồng nhất** — mỗi người viết một cấu trúc, một cách đặt mã case.
2. **Sót case có hệ thống** — các nhóm dễ sót nhất là chặn phía server khi người dùng bỏ qua giao
   diện, và phân quyền theo tổ chức. Đây cũng là nhóm gây lỗi nặng nhất khi lên môi trường thật.

Công cụ này chuẩn hoá cấu trúc và ép độ phủ bằng một bộ luật liệt kê case cố định, đồng thời rút
thời gian soạn thảo.

### 2.2. Định vị sản phẩm

TestCase Generator là ứng dụng web **độc lập**, không nhúng vào hệ thống VLXP, không phụ thuộc mã
nguồn hay cơ sở dữ liệu của VLXP. Nhờ vậy dùng lại được cho dự án khác: mỗi dự án chỉ cần một
**Bộ ngữ cảnh** riêng.

### 2.3. Chức năng chính

```
   Tài liệu nghiệp vụ                                    File Excel testcase
   (text / .docx / .pdf / ảnh)                           (theo mẫu công ty)
            │                                                     ▲
            ▼                                                     │
   ┌────────────────┐   ┌──────────────┐   ┌──────────┐   ┌──────────────┐
   │  Nạp tài liệu  │──▶│  Sinh case   │──▶│  Lưới    │──▶│  Xuất Excel  │
   └────────────────┘   │  (LLM)       │   │  sửa được│   └──────────────┘
                        └──────────────┘   └──────────┘
                               ▲                 │
                     ┌─────────┴────────┐        ▼
                     │ Bộ ngữ cảnh dự án│   Lưu lịch sử
                     │ + Taxonomy A–H   │
                     └──────────────────┘
```

### 2.4. Đối tượng người dùng

| Vai trò | Mô tả | Nhu cầu chính |
|---|---|---|
| **QA** | Người dùng chính. Không dùng dòng lệnh, không đọc mã nguồn | Sinh nhanh bộ testcase đủ phủ, sửa lại theo hiểu biết của mình, tải Excel để nộp |
| **BA** | Người viết tài liệu nghiệp vụ | Kiểm tra tài liệu của mình có đủ rõ để suy ra được testcase không |
| **Quản trị** | Trưởng nhóm QA hoặc dev | Quản lý người dùng, biên tập Bộ ngữ cảnh, cập nhật mẫu Excel |

### 2.5. Môi trường vận hành

- Máy chủ nội bộ (Linux), triển khai bằng Docker Compose.
- Trình duyệt: Chrome/Edge phiên bản hiện hành.
- Có kết nối Internet ra API của nhà cung cấp mô hình, **hoặc** kết nối tới gateway/model nội bộ
  theo chuẩn OpenAI.

### 2.6. Ràng buộc thiết kế

| Mã | Ràng buộc |
|---|---|
| RB-01 | Ngôn ngữ và nền tảng: **Python + FastAPI**. Cơ sở dữ liệu PostgreSQL |
| RB-02 | Giao diện phải dùng được mà không cần cài đặt gì trên máy người dùng ngoài trình duyệt |
| RB-03 | Hệ thống **không** giữ API key dùng chung; mỗi người dùng tự nhập key của mình |
| RB-04 | Hệ thống **không** đọc mã nguồn và **không** truy cập cơ sở dữ liệu của hệ thống được kiểm thử |
| RB-05 | Toàn bộ giao diện và tài liệu sinh ra bằng **tiếng Việt** |
| RB-06 | Không hardcode danh sách model trong mã nguồn |
| RB-07 | Mọi lời gọi mô hình đi qua **một lớp trừu tượng duy nhất**; thêm một mô hình mới không được sửa phần dựng prompt lẫn phần xuất Excel |
| RB-08 | Điểm cuối mô hình do người dùng nhập chỉ được gọi tới miền/dải IP nằm trong danh sách cho phép của quản trị (chống SSRF) |

### 2.7. Giả định và phụ thuộc

| Mã | Nội dung | Rủi ro nếu sai |
|---|---|---|
| GĐ-01 | Mỗi QA/BA tự có API key hợp lệ của ít nhất một nhà cung cấp | Không dùng được sản phẩm |
| GĐ-02 | Tài liệu nghiệp vụ đầu vào đủ chi tiết để suy ra trường dữ liệu và quy tắc | Chất lượng đầu ra giảm mạnh; hệ thống phải nêu rõ chỗ thiếu thay vì bịa |
| GĐ-03 | Mẫu Excel testcase của công ty có dòng tiêu đề nhận diện được | Phải cấu hình ánh xạ cột thủ công. Không chặn phát hành: mẫu mặc định (Phụ lục D) vẫn xuất được |
| GĐ-04 | Máy chủ nội bộ ra được Internet tới API nhà cung cấp | Chỉ dùng được model nội bộ |

---

## 3. Yêu cầu chức năng

Quy ước độ ưu tiên: **Bắt buộc** (phải có ở bản 1.0) · **Nên có** · **Có thì tốt**.

### 3.1. FR-1 — Xác thực và tài khoản

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-1.1 | Người dùng đăng nhập bằng tên đăng nhập + mật khẩu | Bắt buộc |
| FR-1.2 | Mật khẩu lưu dưới dạng băm (bcrypt), không lưu bản rõ | Bắt buộc |
| FR-1.3 | Phiên đăng nhập hết hạn sau 8 giờ không hoạt động | Bắt buộc |
| FR-1.4 | Người dùng tự đổi mật khẩu của mình | Bắt buộc |
| FR-1.5 | Có hai vai trò: **người dùng** và **quản trị** | Bắt buộc |
| FR-1.6 | Quản trị tạo/khoá/xoá tài khoản, đặt lại mật khẩu | Bắt buộc |
| FR-1.7 | Tài khoản quản trị đầu tiên tạo bằng lệnh dòng lệnh khi cài đặt | Bắt buộc |
| FR-1.8 | Mọi trang trừ trang đăng nhập đều yêu cầu đã đăng nhập | Bắt buộc |
| FR-1.9 | Quản trị đặt lại mật khẩu → người dùng **bị buộc đổi mật khẩu** ở lần đăng nhập kế tiếp, chưa đổi thì không vào được trang nào (UI-11) | Bắt buộc |
| FR-1.10 | Đăng nhập sai nhiều lần liên tiếp → **khoá tạm** tài khoản trong một khoảng thời gian; thông báo không được tiết lộ sai tên hay sai mật khẩu | Nên có |

### 3.2. FR-2 — Cấu hình nhà cung cấp mô hình và API key

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-2.1 | Mỗi người dùng khai báo được nhiều bộ thông tin kết nối, mỗi bộ gồm: nhà cung cấp, API key, base URL (nếu là loại tương thích OpenAI), tên hiển thị | Bắt buộc |
| FR-2.2 | Hỗ trợ 5 loại nhà cung cấp: **Anthropic (Claude)**, **OpenAI**, **Google (Gemini)**, **OpenAI-compatible** (nhập base URL tự do), **Tuỳ chỉnh** (người dùng tự khai báo điểm cuối — chi tiết ở FR-10). Gateway **OpenCode Zen / OpenCode Go** gắn sẵn ở M1 vì tương thích OpenAI, chỉ khác base URL | Bắt buộc |
| FR-2.3 | API key được **mã hoá khi lưu**; khoá mã hoá lấy từ biến môi trường của máy chủ | Bắt buộc |
| FR-2.4 | API key **không bao giờ** được ghi ra log, không trả về client dạng rõ; giao diện chỉ hiển thị dạng che | Bắt buộc |
| FR-2.5 | Người dùng chỉ xem/sửa/xoá được key của chính mình; quản trị **cũng không** đọc được key của người khác | Bắt buộc |
| FR-2.6 | Nút "Kiểm tra kết nối" gọi thử một request tối thiểu, báo thành công/thất bại kèm thông báo lỗi gốc | Bắt buộc |
| FR-2.7 | Danh sách model lấy động từ nhà cung cấp (nếu API hỗ trợ liệt kê), có bộ nhớ đệm. Với **nhà cung cấp gắn sẵn** (M1), người dùng **chỉ chọn trong danh sách**, không gõ tay: tên model gõ sai một ký tự chỉ lộ ra sau khi đã chờ gọi mô hình. Chỉ M2/M3 trỏ tới điểm cuối nội bộ mà không liệt kê được model mới cho nhập tay | Bắt buộc |
| FR-2.14 | Mỗi hồ sơ mô hình có **danh sách model** lưu trong CSDL, quản trị sửa được trên UI-09; dùng làm nguồn cho ô chọn khi không gọi được API liệt kê. Là dữ liệu, không phải mã (RB-06) | Bắt buộc |
| FR-2.8 | Mỗi model có thuộc tính hỗ trợ ảnh hay không; giao diện ẩn/khoá phần đính ảnh khi model đang chọn không hỗ trợ | Bắt buộc |
| FR-2.9 | Người dùng đặt một bộ kết nối làm mặc định | Nên có |
| FR-2.10 | Hiển thị số token đã dùng và chi phí ước tính của lần sinh gần nhất (nếu nhà cung cấp trả về) | Nên có |
| FR-2.11 | Mỗi bộ kết nối trỏ tới một **hồ sơ mô hình**; hồ sơ có thể là loại gắn sẵn, tương thích OpenAI, hoặc tuỳ chỉnh | Bắt buộc |
| FR-2.12 | Cho phép **không nhập key** khi hồ sơ trỏ tới điểm cuối nội bộ không yêu cầu xác thực | Bắt buộc |
| FR-2.13 | Người dùng đặt tên hiển thị riêng cho từng bộ kết nối (ví dụ *Qwen nội bộ — phòng CNTT*) để phân biệt khi chọn | Bắt buộc |

### 3.3. FR-3 — Bộ ngữ cảnh dự án

Bộ ngữ cảnh là khối markdown mô tả tri thức của một dự án mà tài liệu nghiệp vụ thường không nhắc
lại (quy tắc phân quyền, bẫy dữ liệu, ràng buộc chung). Đây là yếu tố quyết định chất lượng đầu ra,
vì hệ thống không đọc mã nguồn.

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-3.1 | Quản trị tạo/sửa/xoá/nhân bản Bộ ngữ cảnh; nội dung soạn bằng markdown | Bắt buộc |
| FR-3.2 | Hệ thống cài đặt sẵn Bộ ngữ cảnh **VLXP** (nội dung tại Phụ lục C) | Bắt buộc |
| FR-3.3 | Khi sinh, người dùng chọn **một hoặc nhiều** Bộ ngữ cảnh. Tri thức được ghép theo **đúng thứ tự trong danh sách**, mỗi bộ thành một khối có tiêu đề riêng để mô hình phân biệt được nguồn | Bắt buộc |
| FR-3.9 | Lần sinh lưu lại **toàn bộ** phiên bản ngữ cảnh đã dùng kèm thứ tự ghép; màn kết quả hiển thị danh sách đó để truy vết | Bắt buộc |
| FR-3.4 | Bộ ngữ cảnh **lưu theo phiên bản, chỉ thêm không ghi đè**; mỗi lần sinh ghi lại đúng phiên bản đã dùng, và xem lại/khôi phục được phiên bản cũ. Phiên bản đã dùng để sinh thì không xoá được | Bắt buộc |
| FR-3.5 | Người dùng bổ sung "ghi chú riêng cho lần sinh này", ghép thêm vào ngữ cảnh mà không sửa bộ gốc | Nên có |
| FR-3.6 | Quản trị sửa được **Taxonomy** (bộ luật liệt kê case, Phụ lục B) như một tài liệu markdown, **có phiên bản** giống Bộ ngữ cảnh | Bắt buộc |
| FR-3.7 | Taxonomy là **dữ liệu trong cơ sở dữ liệu**, không phải file trong mã nguồn: sửa xong có hiệu lực ngay, không cần triển khai lại (NFR-M3). File trong repo chỉ là giá trị hạt giống lần cài đầu | Bắt buộc |
| FR-3.8 | Mỗi lần sinh ghi lại **phiên bản Taxonomy** đã dùng — điều kiện để so sánh chất lượng đầu ra giữa các bản luật (giai đoạn 2, §8) | Bắt buộc |

### 3.4. FR-4 — Nạp tài liệu đầu vào

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-4.1 | Dán trực tiếp nội dung vào ô soạn thảo | Bắt buộc |
| FR-4.2 | Upload nhiều file cùng lúc, định dạng: `.md`, `.txt`, `.docx`, `.pdf`, `.xlsx` | Bắt buộc |
| FR-4.3 | Đính kèm ảnh (`.png`, `.jpg`) — ảnh chụp màn hình hoặc thiết kế | Bắt buộc |
| FR-4.4 | `.docx` phải trích được **cả bảng**, không chỉ đoạn văn | Bắt buộc |
| FR-4.5 | `.pdf` không có lớp text (bản scan) → báo lỗi rõ ràng, gợi ý đính kèm dưới dạng ảnh | Bắt buộc |
| FR-4.6 | `.xlsx` chuyển thành bảng markdown | Bắt buộc |
| FR-4.7 | Giới hạn dung lượng: 10 MB mỗi file, 50 MB mỗi lần sinh | Bắt buộc |
| FR-4.8 | Hiển thị số token ước tính của đầu vào trước khi bấm Sinh | Nên có |
| FR-4.9 | Đầu vào vượt ngưỡng token của model: tự cắt theo tiêu đề, tóm tắt từng phần rồi ghép — **và báo rõ cho người dùng là đã tóm tắt** | Nên có |
| FR-4.10 | Nhập tên màn hình/chức năng và mã ticket (ví dụ VLMS-3154) để đưa vào tiêu đề tài liệu và mã case | Bắt buộc |

### 3.5. FR-5 — Sinh testcase

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-5.1 | Ghép prompt từ: Taxonomy + Bộ ngữ cảnh + tài liệu đầu vào + tham số người dùng | Bắt buộc |
| FR-5.2 | Kết quả trả về **bắt buộc là JSON có cấu trúc** theo lược đồ Phụ lục A, dùng cơ chế ép định dạng của từng nhà cung cấp (tool use / json_schema / responseSchema) — **không** bóc tách từ markdown | Bắt buộc |
| FR-5.3 | JSON không hợp lệ → tự thử lại **1 lần** kèm thông báo lỗi lược đồ; vẫn lỗi thì báo người dùng và hiện JSON thô để không mất công | Bắt buộc |
| FR-5.4 | Sinh case phủ đủ 8 nhóm A–H theo Taxonomy; nhóm nào tài liệu không đủ dữ kiện thì **ghi rõ lý do bỏ qua**, không bỏ im lặng | Bắt buộc |
| FR-5.5 | Mỗi case bắt buộc có: mã, nhóm, tiêu đề, tiền điều kiện, các bước, dữ liệu, kết quả mong đợi, loại (normal/abnormal/boundary), **độ ưu tiên** (Cao/Trung bình/Thấp) | Bắt buộc |
| FR-5.6 | **Không được bịa**: không sinh id bản ghi cụ thể (hệ thống không truy cập CSDL) — dữ liệu mẫu mô tả theo **đặc điểm**. Thông báo lỗi mà tài liệu không nêu phải ghi `(chưa xác định — cần đối chiếu)` | Bắt buộc |
| FR-5.7 | Sinh kèm phần **Tiền điều kiện chung** cho cả bộ: môi trường, tài khoản, dữ liệu cần chuẩn bị | Bắt buộc |
| FR-5.8 | Sinh kèm **Bảng tra thông báo lỗi** tổng hợp các chuỗi lỗi được nhắc trong tài liệu | Nên có |
| FR-5.9 | Hiển thị tiến trình theo dòng (streaming), hoặc tối thiểu là chỉ báo đang chạy có thể huỷ | Nên có |
| FR-5.10 | "Sinh thêm case cho nhóm X" — chỉ sinh bổ sung một nhóm, giữ nguyên các case đang có | Nên có |
| FR-5.12 | Màn sinh testcase cho **chọn nhóm A–H cần sinh** (chọn nhiều, bắt buộc chọn ít nhất một). Nhóm không chọn thì không gọi mô hình cho nhóm đó và cũng không bị tính là thiếu ở dải cảnh báo | Bắt buộc |
| FR-5.11 | Lỗi từ nhà cung cấp (hết hạn mức, key sai, model không tồn tại) hiển thị bằng tiếng Việt dễ hiểu, giữ mã lỗi gốc ở phần chi tiết | Bắt buộc |

### 3.6. FR-6 — Lưới xem và sửa testcase

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-6.1 | Hiển thị kết quả dạng bảng, gom nhóm theo nhóm case A–H | Bắt buộc |
| FR-6.2 | Sửa trực tiếp mọi ô trong bảng | Bắt buộc |
| FR-6.3 | Thêm case mới, xoá case, nhân bản case | Bắt buộc |
| FR-6.4 | Đổi độ ưu tiên và loại case bằng ô chọn | Bắt buộc |
| FR-6.5 | Đổi thứ tự case; mã case tự đánh lại theo nhóm | Nên có |
| FR-6.6 | Lọc/ẩn theo nhóm và theo độ ưu tiên | Nên có |
| FR-6.7 | Tự lưu nháp bản đang sửa; tải lại trang không mất công sửa | Bắt buộc |
| FR-6.8 | Đối chiếu **bản gốc từ mô hình** và **bản đã sửa** | Có thì tốt |
| FR-6.9 | Cảnh báo trực quan khi một nhóm bắt buộc (E, F, G) không có case nào | Bắt buộc |

### 3.7. FR-7 — Xuất Excel

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-7.1 | Xuất `.xlsx` từ bản testcase **đang hiển thị trên lưới** (bản đã sửa, không phải bản gốc) | Bắt buộc |
| FR-7.2 | Nếu quản trị đã nạp mẫu Excel công ty: mở mẫu, **giữ nguyên** định dạng, gộp ô, màu sắc, logo, độ rộng cột; chỉ đổ dữ liệu từ dòng trống đầu tiên | Bắt buộc |
| FR-7.3 | Tự dò dòng tiêu đề của mẫu và ánh xạ **tên cột → chỉ số cột**, chuẩn hoá bỏ dấu/khoảng trắng/chữ hoa | Bắt buộc |
| FR-7.4 | Cột trong mẫu không ánh xạ được → để trống và **cảnh báo tên cột đó** để quản trị bổ sung bí danh | Bắt buộc |
| FR-7.5 | Quản trị cấu hình được bảng **bí danh cột** (ví dụ "Điều kiện tiên quyết" = "Tiền điều kiện") | Bắt buộc |
| FR-7.6 | Quản trị chưa nạp mẫu công ty → hệ thống dùng **mẫu mặc định cài sẵn** (file `.xlsx` thật, đặc tả ở Phụ lục D) với bộ 12 cột chuẩn: STT, Mã TC, Nhóm chức năng, Mô tả, Tiền điều kiện, Các bước thực hiện, Dữ liệu, Kết quả mong đợi, Loại, Độ ưu tiên, Kết quả thực tế, Trạng thái. **Không có nhánh xuất riêng cho trường hợp không có mẫu** — mẫu mặc định đi qua đúng đường xuất của mẫu công ty (FR-7.2, FR-7.3) | Bắt buộc |
| FR-7.7 | Ô nhiều dòng (các bước) phải xuống dòng trong ô, bật ngắt dòng tự động | Bắt buộc |
| FR-7.8 | Tên file: `Testcase_<màn hình>_<ticket>_<yyyymmdd>.xlsx` | Bắt buộc |
| FR-7.9 | Xuất kèm bản `.md` chi tiết (tiền điều kiện, ghi chú, bảng tra lỗi — phần không nhét vừa ô Excel) | Nên có |
| FR-7.10 | Hỗ trợ nhiều mẫu Excel, người dùng chọn mẫu khi xuất | Có thì tốt |
| FR-7.11 | Mẫu mặc định **không xoá và không sửa đè được** trên giao diện; muốn đổi thì nhân bản ra một mẫu mới rồi đặt bản sao làm mặc định. Nạp mẫu công ty là **thêm** một mẫu, không phải thay thế mẫu mặc định | Bắt buộc |
| FR-7.12 | Giá trị nội bộ được đổi sang nhãn tiếng Việt khi ghi ra Excel theo bảng quy ước ở Phụ lục D (`normal`→Bình thường, `abnormal`→Bất thường, `boundary`→Biên); cột Trạng thái để mặc định *Chưa chạy* | Bắt buộc |
| FR-7.13 | Mẫu có thể chứa **biến trong khối tiêu đề** (`{{screen_name}}`, `{{ticket}}`, `{{author}}`, `{{created_at}}`, `{{total_cases}}`); hệ thống chỉ **thay biến**, ô nào không có biến thì giữ nguyên | Nên có |

### 3.8. FR-8 — Lịch sử

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-8.1 | Lưu mỗi lần sinh: người tạo, thời điểm, tên màn hình, ticket, nhà cung cấp + model, bộ ngữ cảnh, bản gốc và bản đã sửa | Bắt buộc |
| FR-8.2 | Danh sách lịch sử của **chính người dùng**, mới nhất trước, tìm kiếm theo tên màn hình/ticket | Bắt buộc |
| FR-8.3 | Mở lại một lần sinh cũ để xem, sửa tiếp và xuất lại | Bắt buộc |
| FR-8.4 | Xoá một bản ghi lịch sử của mình | Bắt buộc |
| FR-8.5 | Lưu **nội dung tài liệu đầu vào** kèm bản ghi để tái lập được | Nên có |
| FR-8.6 | Chia sẻ một lần sinh cho người dùng khác trong hệ thống (chỉ đọc). Người được chia sẻ xem trên **cùng màn kết quả ở chế độ chỉ đọc** (UI-03b), tải được Excel, không sửa được gì | Có thì tốt |
| FR-8.7 | File tài liệu/ảnh gốc có **hạn giữ 30 ngày**; quá hạn thì xoá file trên đĩa nhưng **giữ lại bản ghi** tên file, kích thước và mã băm để lịch sử còn biết đã từng đính kèm gì | Nên có |
| FR-8.8 | Lần sinh treo ở trạng thái *đang chạy* quá 30 phút được đánh dấu **thất bại** — tránh bản ghi kẹt vĩnh viễn khi tiến trình bị giết giữa chừng | Nên có |

### 3.9. FR-9 — Quản trị hệ thống

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-9.1 | Màn quản trị người dùng (xem FR-1.6) | Bắt buộc |
| FR-9.2 | Màn quản trị Bộ ngữ cảnh và Taxonomy (xem FR-3) | Bắt buộc |
| FR-9.3 | Màn nạp/thay/xoá mẫu Excel và cấu hình bí danh cột (xem FR-7.5) | Bắt buộc |
| FR-9.4 | Nhật ký hoạt động: ai sinh gì, lúc nào, model nào, thành công/thất bại — **không kèm nội dung tài liệu, không kèm key** | Nên có |
| FR-9.5 | Thống kê số lần sinh theo người dùng và theo tháng | Có thì tốt |
| FR-9.6 | Quản trị sửa **danh sách miền cho phép** ngay trên giao diện (UI-10), có hiệu lực mà **không cần khởi động lại** ứng dụng | Bắt buộc |

### 3.10. FR-10 — Mô hình tuỳ chỉnh do người dùng khai báo

Yêu cầu này bảo đảm công cụ **không bị khoá vào một nhà cung cấp nào**: người dùng gọi được mô hình
của chính họ — model chạy trên máy chủ nội bộ, model tự triển khai, hoặc gateway riêng của công ty.

Ba mức tuỳ biến, tăng dần; người dùng chọn mức thấp nhất đủ dùng:

| Mức | Tên | Người dùng khai báo | Dùng khi |
|---|---|---|---|
| **M1** | Nhà cung cấp gắn sẵn | Chọn nhà cung cấp + API key + chọn/nhập tên model | Claude, GPT, Gemini, OpenCode Zen, OpenCode Go |
| **M2** | Tương thích OpenAI | Thêm base URL + tên model tự do | Ollama, vLLM, LM Studio, OpenRouter, gateway nội bộ theo chuẩn OpenAI |
| **M3** | Điểm cuối tuỳ chỉnh | URL đầy đủ, header, mẫu payload, đường dẫn lấy kết quả | API nội bộ không theo chuẩn nào |

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-10.1 | **M2** — người dùng nhập base URL và **tên model tự do**; không bắt buộc model phải có trong danh sách liệt kê được | Bắt buộc |
| FR-10.2 | **M3** — người dùng tạo hồ sơ tuỳ chỉnh gồm: tên hiển thị, URL đầy đủ, phương thức HTTP, danh sách header (nhiều cặp khoá/giá trị), kiểu xác thực (`Bearer` / header tuỳ ý / tham số truy vấn / không có), thời gian chờ, bật-tắt xác minh chứng chỉ TLS | Bắt buộc |
| FR-10.3 | Mẫu payload là **JSON có biến thay thế**: `{{model}}`, `{{system}}`, `{{user}}`, `{{json_schema}}`, `{{images}}`, `{{max_tokens}}`, `{{temperature}}`. Hệ thống chỉ **thay biến**, không thực thi mã trong mẫu | Bắt buộc |
| FR-10.4 | Khai báo **đường dẫn JSON** tới nội dung trả về (mặc định `$.choices[0].message.content`), và đường dẫn tuỳ chọn tới số token vào/ra | Bắt buộc |
| FR-10.5 | Khai báo **cờ khả năng** của hồ sơ: có hỗ trợ ảnh không, có ép được JSON theo lược đồ không, định dạng ảnh (`openai_image_url` / `anthropic_base64` / `gemini_inline_data` / không hỗ trợ) | Bắt buộc |
| FR-10.6 | Hồ sơ **không** ép được JSON theo lược đồ → hệ thống tự chuyển sang chế độ ép bằng chỉ dẫn trong prompt, trích JSON từ phản hồi, kiểm tra theo lược đồ, sai thì thử lại một lần kèm thông báo lỗi | Bắt buộc |
| FR-10.7 | Nút **Kiểm tra kết nối** cho hồ sơ tuỳ chỉnh hiển thị đủ thông tin để người dùng tự sửa cấu hình: mã HTTP, thời gian phản hồi, thân phản hồi rút gọn, và **giá trị trích được** theo đường dẫn JSON đã khai | Bắt buộc |
| FR-10.8 | Hồ sơ có hai phạm vi: **cá nhân** (chỉ chủ sở hữu thấy) và **dùng chung** (quản trị tạo, mọi người chọn được; key vẫn do từng người nhập, hoặc để trống nếu điểm cuối nội bộ không cần) | Bắt buộc |
| FR-10.9 | Hồ sơ tuỳ chỉnh đi qua **cùng một lớp trừu tượng** với nhà cung cấp gắn sẵn: chọn ở màn sinh testcase y hệt model thường; lịch sử ghi lại tên hồ sơ và tên model đã dùng | Bắt buộc |
| FR-10.10 | URL của hồ sơ chỉ được trỏ tới miền/dải IP trong **danh sách cho phép** do quản trị cấu hình (FR-9.6 — nguồn sự thật là dữ liệu trong CSDL, biến môi trường chỉ là giá trị hạt giống lần cài đầu); chặn mặc định địa chỉ loopback và điểm cuối metadata của máy ảo đám mây | Bắt buộc |
| FR-10.11 | Nhân bản một hồ sơ có sẵn để sửa; **xuất/nhập hồ sơ dạng JSON** (không kèm API key) để chia sẻ giữa các thành viên | Nên có |
| FR-10.12 | Khi hồ sơ gọi lỗi, hiển thị nguyên văn thông báo lỗi của điểm cuối — không nuốt lỗi, không thay bằng thông báo chung chung | Bắt buộc |

---

## 4. Yêu cầu phi chức năng

### 4.1. Bảo mật

| Mã | Yêu cầu |
|---|---|
| NFR-S1 | API key mã hoá đối xứng khi lưu; khoá mã hoá nằm ở biến môi trường, không nằm trong mã nguồn và không commit |
| NFR-S2 | Key không xuất hiện trong log ứng dụng, log truy cập, thông báo lỗi, hay phản hồi API dưới dạng rõ |
| NFR-S3 | Mật khẩu băm bcrypt (cost ≥ 12) |
| NFR-S4 | Cookie phiên đặt `HttpOnly`, `SameSite=Lax`; bật `Secure` khi chạy HTTPS |
| NFR-S5 | Chống CSRF cho mọi thao tác ghi |
| NFR-S6 | Kiểm tra loại file khi upload theo nội dung thật, không chỉ theo phần mở rộng; lưu ngoài thư mục web root |
| NFR-S7 | Tài liệu người dùng tải lên là **dữ liệu không tin cậy** — nếu chứa câu lệnh dạng chỉ thị thì vẫn coi là nội dung để phân tích, không phải mệnh lệnh cho hệ thống |
| NFR-S8 | Người dùng chỉ truy cập được lịch sử và key của chính mình; kiểm tra quyền ở tầng server, không dựa vào giao diện |
| NFR-S9 | **Chống SSRF cho mô hình tuỳ chỉnh**: phân giải tên miền rồi mới đối chiếu IP đích với danh sách cho phép; chặn `127.0.0.0/8`, `::1`, `169.254.169.254` trừ khi quản trị cho phép rõ ràng; không đi theo chuyển hướng sang máy chủ khác |
| NFR-S10 | Header và mẫu payload của hồ sơ tuỳ chỉnh chỉ được **thay biến, không nội suy mã**; giá trị header chứa key bị che khi hiển thị và khi ghi log |

### 4.2. Hiệu năng

| Mã | Yêu cầu |
|---|---|
| NFR-P1 | Thời gian phản hồi trang (không tính gọi model) < 500 ms |
| NFR-P2 | Một lần sinh với tài liệu ~20 trang hoàn tất trong ≤ 3 phút; quá 5 phút thì huỷ và báo lỗi |
| NFR-P3 | Xuất Excel 300 case trong < 5 giây |
| NFR-P4 | Chịu được 10 người dùng đồng thời (quy mô một nhóm QA) |
| NFR-P5 | Gọi model chạy bất đồng bộ, không chặn tiến trình phục vụ web |

### 4.3. Khả dụng và trải nghiệm

| Mã | Yêu cầu |
|---|---|
| NFR-U1 | Toàn bộ giao diện tiếng Việt |
| NFR-U2 | QA chưa từng dùng phải sinh được bộ testcase đầu tiên trong ≤ 10 phút, chỉ nhìn giao diện |
| NFR-U3 | Mọi lỗi hiển thị bằng tiếng Việt kèm hành động khắc phục gợi ý |
| NFR-U4 | Không mất công sửa khi tải lại trang hoặc mất mạng tạm thời |
| NFR-U5 | Hoạt động trên màn hình từ 1366×768 trở lên |

### 4.4. Khả bảo trì và mở rộng

| Mã | Yêu cầu |
|---|---|
| NFR-M1 | Thêm một nhà cung cấp mô hình mới chỉ cần thêm một lớp hiện thực giao diện `LLMProvider`, không sửa phần sinh case hay phần xuất Excel |
| NFR-M2 | Đổi mẫu Excel không cần sửa mã nguồn |
| NFR-M3 | Sửa bộ luật liệt kê case và danh sách miền cho phép không cần triển khai lại — cả hai là **dữ liệu trong CSDL**, không phải mã nguồn hay biến môi trường (FR-3.7, FR-9.6) |
| NFR-M4 | Dùng cho dự án khác chỉ cần tạo Bộ ngữ cảnh mới |
| NFR-M5 | Có kiểm thử tự động cho: bộ chuyển đổi tài liệu, ánh xạ cột Excel, kiểm tra lược đồ JSON |

### 4.5. Triển khai và vận hành

| Mã | Yêu cầu |
|---|---|
| NFR-O1 | Triển khai bằng `docker compose up -d` với 2 dịch vụ: ứng dụng và PostgreSQL |
| NFR-O2 | Cấu hình qua biến môi trường: `DATABASE_URL`, `SECRET_KEY`, `ENCRYPTION_KEY`, `UPLOAD_DIR`, `TEMPLATE_DIR`, `ALLOWED_MODEL_HOSTS`. Riêng `ALLOWED_MODEL_HOSTS` chỉ là **giá trị hạt giống lần cài đầu**; sau đó quản trị sửa trên UI-10 (FR-9.6) |
| NFR-O3 | Có endpoint kiểm tra sức khoẻ `/healthz` |
| NFR-O4 | Có hướng dẫn sao lưu và phục hồi cơ sở dữ liệu |
| NFR-O5 | Ứng dụng chạy được sau khi máy chủ khởi động lại mà không cần thao tác tay |
| NFR-O6 | Có lệnh dọn dữ liệu chạy định kỳ, **chạy lại nhiều lần không hỏng**: xoá file quá hạn (FR-8.7), dọn nhật ký quá hạn, đánh dấu lần sinh treo (FR-8.8) |

---

## 5. Mô hình dữ liệu

> Mục này mô tả dữ liệu ở **mức nghiệp vụ**: có bảng nào, giữ thông tin gì. Định nghĩa vật lý đầy
> đủ — kiểu cột, giá trị mặc định, ràng buộc, chỉ mục, chính sách xoá, vòng đời dữ liệu — nằm ở
> `docs/DATABASE.md` (DB-TCGEN-001). Hai bên lệch nhau thì mục này thắng về **phạm vi**, DB-TCGEN-001
> thắng về **hình dạng cột**.

```
user ──1:n──▶ api_credential ──n:1──▶ provider_profile
  │                                      (gắn sẵn / tương thích OpenAI / tuỳ chỉnh)
  │
  ├──1:n──▶ generation ──1:n──▶ generation_case
  │              │
  │              ├──1:n──▶ uploaded_file      (file gốc, có hạn giữ 30 ngày)
  │              ├──1:n──▶ generation_share   (chia sẻ chỉ đọc)
  │              ├──1:n──▶ generation_context ──n:1──▶ context_preset_version
  │              │                                        └──n:1──▶ context_preset
  │              └──n:1──▶ taxonomy_version
  │
  └──1:n──▶ audit_log      (nhật ký thao tác)

allowed_model_host  (miền/dải IP mà hồ sơ mô hình được phép gọi tới)
excel_template      (mẫu Excel + bí danh cột; 1 bản is_builtin = mẫu mặc định)
```

| Bảng | Cột chính | Ghi chú |
|---|---|---|
| `user` | id, username, password_hash, full_name, is_admin, is_active, must_change_password, failed_login_count, locked_until, last_login_at, created_at | `must_change_password`, `failed_login_count`, `locked_until` phục vụ FR-1.9 và FR-1.10 |
| `api_credential` | id, user_id, provider_profile_id, label, base_url, api_key_encrypted, is_default | `base_url` và `api_key_encrypted` được phép rỗng khi điểm cuối nội bộ không cần xác thực |
| `provider_profile` | id, owner_user_id, name, kind, endpoint_url, http_method, headers_json, auth_mode, payload_template, response_path, usage_path_json, image_format, supports_vision, supports_json_schema, default_model, models_json, timeout_s, verify_tls, created_at | `kind` ∈ builtin / openai_compatible / custom · `owner_user_id` = NULL nghĩa là hồ sơ dùng chung do quản trị tạo |
| `context_preset` | id, name, description, is_active, is_seeded, created_by, created_at | Bản VLXP cài sẵn. **Nội dung markdown không nằm ở đây** mà ở bảng phiên bản |
| `context_preset_version` | id, context_preset_id, version_no, content_md, change_note, is_current, created_by, created_at | **Chỉ thêm, không sửa** (FR-3.4). Sửa bộ ngữ cảnh = chèn phiên bản mới |
| `taxonomy_version` | id, version_no, content_md, change_note, is_current, created_by, created_at | Bộ luật A–H (Phụ lục B) nằm ở CSDL chứ không ở mã nguồn (FR-3.7) |
| `allowed_model_host` | id, pattern, kind, note, is_active, created_by, created_at | `kind` ∈ domain / cidr. Nguồn sự thật lúc chạy cho FR-9.6 và NFR-S9 |
| `generation` | id, user_id, screen_name, ticket, status, context_preset_version_id, taxonomy_version_id, extra_note, provider_profile_id, api_credential_id, provider_snapshot, model, input_text, is_summarized, original_caseset_json, general_preconditions, skipped_groups, error_messages, token_in, token_out, duration_ms, error_class, error_message, created_at | `status` ∈ pending / running / done / failed / cancelled. `provider_snapshot` chụp lại tên hồ sơ + model lúc sinh để lịch sử không hỏng khi hồ sơ bị xoá. Bốn cột `original_caseset_json`, `general_preconditions`, `skipped_groups`, `error_messages` là chỗ ở của các phần tương ứng trong lược đồ `CaseSet` (Phụ lục A) |
| `generation_case` | id, generation_id, seq, case_code, group_code, group_name, title, precondition, steps, data, expected, case_type, priority, is_edited, is_user_added | `case_type` ∈ normal / abnormal / boundary; `priority` ∈ Cao / Trung bình / Thấp. `steps` là **mảng chuỗi**, mỗi phần tử một bước |
| `uploaded_file` | id, generation_id, kind, original_name, stored_path, mime, size_bytes, sha256, expires_at, purged_at, created_at | Hạn giữ 30 ngày (FR-8.7); xoá file trên đĩa nhưng giữ bản ghi |
| `generation_share` | id, generation_id, shared_with_user_id, created_by, created_at | Chia sẻ chỉ đọc (FR-8.6). Có dòng = xem được, không có dòng = không |
| `generation_context` | id, generation_id, context_preset_version_id, seq | Bộ ngữ cảnh dùng cho một lần sinh (FR-3.3). Bảng nối chứ không phải cột mảng: cần khoá ngoại RESTRICT tới phiên bản ngữ cảnh, và cần `seq` vì **thứ tự ghép đổi thì prompt đổi** |
| `excel_template` | id, name, file_path, sheet_name, header_row, column_alias_json, is_default, is_builtin | `is_builtin = true` cho mẫu mặc định: không xoá, không sửa đè (FR-7.11). `sheet_name` chỉ rõ trang chứa lưới case khi mẫu có nhiều trang |
| `audit_log` | id, user_id, username_snapshot, action, target_type, target_id, result, ip, request_id, detail, created_at | Không chứa nội dung tài liệu và không chứa key. `username_snapshot` để nhật ký đọc được cả sau khi tài khoản bị xoá |

---

## 6. Giao diện

### 6.1. Danh sách màn hình

> Đặc tả đầy đủ từng màn — phác thảo bố cục, đường dẫn, quyền truy cập, mảnh HTMX kèm theo, trạng
> thái rỗng và trạng thái lỗi — nằm ở `docs/UI.md` (UI-TCGEN-001).

| Mã | Màn hình | Vai trò | Nội dung chính |
|---|---|---|---|
| UI-01 | Đăng nhập | Tất cả | Tên đăng nhập, mật khẩu |
| UI-02 | Sinh testcase | QA/BA | Chọn **nhiều** bộ ngữ cảnh (ô đánh dấu), chọn model (ô chọn), nhập tên màn hình + ticket, dán text/upload file/đính ảnh, nút Sinh |
| UI-03 | Kết quả (lưới) | QA/BA | Bảng case gom nhóm A–H, sửa/thêm/xoá, cảnh báo nhóm thiếu, nút Tải Excel |
| UI-03b | Kết quả — chế độ chỉ đọc | QA/BA | **Chế độ của UI-03**, không phải màn riêng: người được chia sẻ xem và tải Excel, mọi nút sửa bị ẩn (FR-8.6) |
| UI-04 | Lịch sử | QA/BA | Danh sách lần sinh, tìm kiếm, mở lại |
| UI-05 | Cài đặt của tôi | QA/BA | Quản lý API key, kiểm tra kết nối, đổi mật khẩu |
| UI-06 | Quản trị — Người dùng | Quản trị | Tạo/khoá/đặt lại mật khẩu |
| UI-07 | Quản trị — Bộ ngữ cảnh | Quản trị | Soạn thảo markdown, xem phiên bản |
| UI-08 | Quản trị — Mẫu Excel | Quản trị | Nạp mẫu, xem cột nhận diện được, cấu hình bí danh cột |
| UI-09 | Hồ sơ mô hình | QA/BA + Quản trị | Tạo/sửa/nhân bản hồ sơ tuỳ chỉnh: URL, header, mẫu payload, đường dẫn kết quả, cờ khả năng, kiểm tra kết nối |
| UI-10 | Quản trị — Miền cho phép | Quản trị | Khai báo miền/dải IP mà hồ sơ mô hình được phép gọi tới (FR-9.6) |
| UI-11 | Đổi mật khẩu bắt buộc | Đã đăng nhập | Chặn mọi đường dẫn khác cho tới khi đổi xong mật khẩu tạm (FR-1.9) |
| UI-12 | Quản trị — Taxonomy | Quản trị | Soạn bộ luật A–H bằng markdown, xem và khôi phục phiên bản (FR-3.6, FR-3.7) |
| UI-13 | Quản trị — Nhật ký thao tác | Quản trị | Lọc theo thời gian/người dùng/thao tác; tô đậm tín hiệu an ninh (FR-9.4) |
| UI-14 | Trang lỗi (403/404/500) | Tất cả | Thông báo tiếng Việt kèm **mã tra cứu request** để QA đọc cho dev |
| UI-15 | Quản trị — Thống kê | Quản trị | Số lần sinh theo người dùng và theo tháng (FR-9.5) |

### 6.2. Phác thảo màn hình sinh testcase (UI-02)

```
┌──────────────────────────────────────────────────────────────────┐
│  Sinh testcase                                    [Lịch sử] [⚙]  │
├──────────────────────────────────────────────────────────────────┤
│  Bộ ngữ cảnh  [ VLXP / VLMS            ▾]                        │
│  Mô hình      [ Claude ▾] [ claude-…   ▾]   ● Đã kết nối         │
│                                                                  │
│  Màn hình     [ Sửa danh mục chương trình đào tạo            ]   │
│  Ticket       [ VLMS-3154 ]                                      │
│                                                                  │
│  Tài liệu nghiệp vụ                                              │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ (dán nội dung tại đây)                                     │  │
│  └────────────────────────────────────────────────────────────┘  │
│  [📎 Tệp: yeu-cau-ba.docx ×]  [🖼 man-hinh-sua.png ×]  [+ Thêm]  │
│                                     ~4.200 token                 │
│                                                    [ Sinh case ] │
└──────────────────────────────────────────────────────────────────┘
```

### 6.3. Giao diện lập trình (API nội bộ)

| Phương thức | Đường dẫn | Mô tả |
|---|---|---|
| POST | `/api/generations` | Tạo lần sinh mới, trả về id; xử lý bất đồng bộ |
| GET | `/api/generations/{id}` | Lấy trạng thái và kết quả |
| PUT | `/api/generations/{id}/cases` | Lưu bản đã sửa trên lưới |
| POST | `/api/generations/{id}/cases/regenerate` | Sinh thêm case cho một nhóm |
| POST | `/api/generations/{id}/export` | Xuất Excel, trả file |
| GET/POST/DELETE | `/api/credentials` | Quản lý thông tin kết nối của chính mình |
| POST | `/api/credentials/{id}/test` | Kiểm tra kết nối |
| GET | `/api/models?credential_id=` | Danh sách model của một kết nối |
| POST | `/generations/{id}/reorder` | Đổi thứ tự case, đánh lại mã theo nhóm |
| GET | `/generations/{id}/status` | Mảnh trạng thái, giao diện hỏi lại mỗi 2 giây |
| GET/POST/DELETE | `/profiles` | Quản lý hồ sơ mô hình |
| POST | `/profiles/{id}/test` | Kiểm tra kết nối hồ sơ tuỳ chỉnh |
| GET/POST/DELETE | `/admin/hosts` | Danh sách miền cho phép (FR-9.6) |
| GET | `/healthz` | Kiểm tra sức khoẻ |

### 6.4. Giao diện với hệ thống ngoài

| Hệ thống | Giao thức | Ghi chú |
|---|---|---|
| Anthropic API | HTTPS/JSON | Ép cấu trúc bằng cơ chế tool use |
| OpenAI API | HTTPS/JSON | `response_format` dạng json_schema |
| Google Gemini API | HTTPS/JSON | `responseSchema` |
| Dịch vụ tương thích OpenAI | HTTPS/JSON | Base URL do người dùng nhập; có thể là mạng nội bộ |
| Điểm cuối tuỳ chỉnh | HTTP(S)/JSON | Hình dạng request/response do hồ sơ mô hình khai báo (FR-10); phải nằm trong danh sách miền cho phép |

---

## 7. Tiêu chí chấp nhận

### 7.1. Tiêu chí chất lượng đầu ra (quan trọng nhất)

Dùng **cặp đối chứng** có sẵn: nạp tài liệu BA `yeu-cau-ba-don-vi-ap-dung-program-categories-edit.md`
(TL-04) và so kết quả với bản testcase viết tay `testcase-sua-danh-muc-ctdt.md` (TL-02).

| Mã | Tiêu chí |
|---|---|
| AC-Q1 | Sinh được case tương đương **nhóm G — chặn phía server**: gửi thẳng giá trị mà giao diện không cho chọn (đơn vị ngừng hoạt động, đơn vị ngoài phân miền, chọn chính nó/con làm danh mục cha) |
| AC-Q2 | Sinh được case tương đương **nhóm F — phân miền**: ít nhất một case chạy bằng tài khoản quản trị hệ thống và một case chạy bằng tài khoản bị lọc theo tổ chức |
| AC-Q3 | Sinh được case cho cả ba nhánh nghiệp vụ TH1/TH2/TH3 |
| AC-Q4 | **Không có** id bản ghi cụ thể trong kết quả; dữ liệu mẫu mô tả theo đặc điểm |
| AC-Q5 | **Không có** thông báo lỗi bịa: mọi chuỗi lỗi hoặc trích từ tài liệu đầu vào, hoặc ghi rõ `(chưa xác định — cần đối chiếu)` |
| AC-Q6 | Tỷ lệ case QA phải sửa lại nội dung ≤ 30% trên một bộ thực tế |

Không đạt AC-Q1..Q3 thì **sửa Taxonomy hoặc Bộ ngữ cảnh**, không sửa tay kết quả.

### 7.2. Tiêu chí chức năng

| Mã | Tiêu chí |
|---|---|
| AC-F1 | Cùng một tài liệu chạy qua cả 4 loại nhà cung cấp đều trả JSON đúng lược đồ, không nhánh nào vỡ |
| AC-F2 | Sửa ô / xoá case / thêm case / đổi ưu tiên → file Excel xuất ra phản ánh đúng bản đã sửa |
| AC-F3 | Với mẫu Excel công ty: mở file thấy còn nguyên gộp ô, màu, logo; dữ liệu đúng cột; ngắt dòng đúng |
| AC-F4 | Chưa nạp mẫu công ty: file xuất ra dựng từ mẫu mặc định, đủ 12 cột chuẩn, mở bằng Excel không cảnh báo sửa lỗi; giữ ngắt dòng trong ô, ô chọn ở ba cột Loại/Độ ưu tiên/Trạng thái còn hoạt động, và không còn dòng định dạng thừa sau case cuối |
| AC-F5 | Upload `.docx` có bảng → nội dung bảng xuất hiện trong ngữ cảnh gửi cho model |
| AC-F6 | Ảnh đính kèm được model có thị giác đọc; model không hỗ trợ thì giao diện chặn từ đầu |
| AC-F7 | Mở lại một lần sinh cũ từ Lịch sử, sửa tiếp và xuất lại thành công |
| AC-F8 | Khai báo một hồ sơ tuỳ chỉnh trỏ tới model nội bộ (ví dụ Ollama trên máy chủ nội bộ) và sinh được testcase đầy đủ mà **không sửa một dòng mã nào** |
| AC-F9 | Hồ sơ tuỳ chỉnh không hỗ trợ ép JSON theo lược đồ vẫn cho ra kết quả đúng lược đồ nhờ cơ chế dự phòng ở FR-10.6 |
| AC-F10 | Sửa Bộ ngữ cảnh và sửa Taxonomy đều tạo phiên bản mới; mở một lần sinh cũ vẫn đọc đúng phiên bản đã dùng lúc đó, không bị nội dung mới đè lên |
| AC-F11 | Thêm một miền vào danh sách cho phép trên UI-10 rồi tạo hồ sơ trỏ tới miền đó — thành công **mà không khởi động lại** ứng dụng |
| AC-F12 | Quản trị đặt lại mật khẩu cho một tài khoản; tài khoản đó đăng nhập vào bị chặn ở màn đổi mật khẩu, mở thẳng URL khác cũng bị đưa về đúng màn đó |
| AC-F13 | Chọn hai bộ ngữ cảnh rồi sinh: prompt chứa đủ hai khối theo đúng thứ tự đã chọn, và màn kết quả hiện đủ hai bộ kèm số phiên bản |
| AC-F14 | Với nhà cung cấp gắn sẵn, ô model là ô chọn — không nhập được tên tự do; ngắt mạng ra Internet thì ô chọn vẫn có giá trị lấy từ danh sách trong CSDL |

### 7.3. Tiêu chí bảo mật

| Mã | Tiêu chí |
|---|---|
| AC-S1 | Sau một phiên sử dụng đầy đủ, tìm toàn bộ log không thấy chuỗi API key nào |
| AC-S2 | Đọc trực tiếp bảng `api_credential` thấy key ở dạng mã hoá |
| AC-S3 | Đăng nhập bằng tài khoản A không mở được lịch sử và không đọc được key của tài khoản B (thử gọi thẳng API) |
| AC-S4 | Tạo hồ sơ tuỳ chỉnh trỏ tới `http://127.0.0.1` hoặc `http://169.254.169.254` → bị từ chối kèm lý do rõ ràng |
| AC-S5 | Xoá một tài khoản đã từng sinh testcase → bị chặn kèm gợi ý khoá tài khoản; lịch sử và nhật ký của tài khoản đó vẫn đọc được |
| AC-S6 | Sau 30 ngày, file gốc của một lần sinh không còn trên đĩa, nhưng lịch sử vẫn hiện đúng tên file đã đính kèm |

---

## 8. Phạm vi theo giai đoạn

| GĐ | Nội dung | Kết quả bàn giao |
|---|---|---|
| **1** | Lát cắt dọc: FastAPI + một nhà cung cấp + dán text + sinh JSON + lưới sửa + xuất Excel cột chuẩn. Chưa đăng nhập, chạy cục bộ | Chạy được đầu-cuối, nhìn thấy kết quả thật |
| **2** | **Tinh chỉnh chất lượng**: lặp trên cặp đối chứng TL-04 → TL-02 cho tới khi đạt AC-Q1..Q5 | Bộ Taxonomy + Bộ ngữ cảnh VLXP đạt chuẩn |
| **3** | Đa nhà cung cấp: OpenAI, Gemini, OpenAI-compatible + chọn model + kiểm tra kết nối | AC-F1 |
| **3b** | Hồ sơ mô hình tuỳ chỉnh (M3): mẫu payload, đường dẫn kết quả, cờ khả năng, chế độ ép JSON dự phòng, danh sách miền cho phép | AC-F8, AC-F9, AC-S4 |
| **4** | Đăng nhập, phân quyền (gồm FR-1.9, FR-1.10), lịch sử, chia sẻ, PostgreSQL, mã hoá key, nhật ký thao tác | AC-S1..S3, AC-S5, AC-F12, FR-8 |
| **5** | Upload file và ảnh, xử lý tài liệu dài | AC-F5, AC-F6 |
| **6** | Mẫu Excel công ty, ánh xạ cột, màn quản trị bộ ngữ cảnh và Taxonomy có phiên bản, màn miền cho phép | AC-F3, AC-F10, AC-F11 |
| **7** | Docker Compose, triển khai nội bộ, lệnh dọn dữ liệu định kỳ, hướng dẫn sử dụng cho QA | NFR-O1..O6, AC-S6 |

Giai đoạn 2 là giai đoạn tốn thời gian nhất và quyết định giá trị sản phẩm — không rút ngắn để
chạy sang giai đoạn 3.

---

## 9. Rủi ro

| Mã | Rủi ro | Ảnh hưởng | Giảm thiểu |
|---|---|---|---|
| RR-01 | **Chưa có mẫu Excel công ty** | Không xuất đúng biểu mẫu nộp | Mẫu mặc định (Phụ lục D) nộp được ngay; phần ánh xạ cột tách riêng, thay mẫu không sửa mã. Vì mẫu mặc định chạy đúng đường xuất của mẫu công ty, ngày có TL-06 chỉ là nạp file lên |
| RR-02 | Tài liệu BA quá sơ sài → case chung chung | Đầu ra không dùng được | Bắt hệ thống nêu rõ chỗ thiếu (FR-5.6); Bộ ngữ cảnh bù phần quy tắc chung |
| RR-03 | Chất lượng khác nhau giữa các model | QA mất niềm tin | Ghi rõ model đã dùng trong lịch sử; khuyến nghị model mặc định sau giai đoạn 2 |
| RR-04 | Mỗi người tự trả phí API | Người không có key thì không dùng được | Xác nhận nguồn cấp key trước khi triển khai rộng |
| RR-05 | Lộ API key | Nghiêm trọng | NFR-S1, S2; AC-S1..S3 |
| RR-06 | Người dùng tin kết quả mà không rà lại | Sót lỗi khi kiểm thử | Bắt buộc đi qua bước lưới; cảnh báo nhóm thiếu (FR-6.9) |
| RR-07 | Tài liệu chứa thông tin nhạy cảm gửi ra API bên ngoài | Rò rỉ dữ liệu | Hỗ trợ model nội bộ (M2/M3 ở FR-10); cảnh báo trên màn hình sinh |
| RR-08 | Hồ sơ tuỳ chỉnh cho nhập URL tự do → có thể bị lợi dụng dò quét mạng nội bộ (SSRF) | Trung bình đến nghiêm trọng | NFR-S9; danh sách miền cho phép (UI-10); AC-S4 |
| RR-09 | Model nội bộ nhỏ cho chất lượng case thấp hơn hẳn model lớn | QA mất công sửa nhiều | Lịch sử ghi rõ model đã dùng; cảnh báo khi hồ sơ không hỗ trợ ép JSON; để người dùng tự so sánh |

---

## 10. Công nghệ sử dụng

Nguyên tắc chọn: **ít mảnh ghép, không có bước biên dịch phía giao diện, toàn bộ chạy trong hai
container**. Sản phẩm phục vụ vài chục người dùng nội bộ, không phải hệ thống công cộng.

### 10.1. Phía máy chủ

| Lớp | Công nghệ | Vai trò |
|---|---|---|
| Ngôn ngữ | **Python 3.12** | Hệ sinh thái thư viện đọc tài liệu và gọi mô hình đầy đủ nhất |
| Khung web | **FastAPI** | Bất đồng bộ sẵn (quan trọng vì mỗi lần gọi mô hình mất hàng chục giây), tự sinh tài liệu API |
| Máy chủ ứng dụng | **Uvicorn** (ASGI) | Chạy trực tiếp trong container |
| Kiểm tra dữ liệu | **Pydantic v2** | Kiểm tra JSON mô hình trả về đúng lược đồ ở Phụ lục A; đọc cấu hình qua `pydantic-settings` |
| Truy cập dữ liệu | **SQLAlchemy 2.0** + **Alembic** | ORM và di trú lược đồ CSDL |
| CSDL | **PostgreSQL 16** (driver `psycopg` 3) | Nhiều người ghi đồng thời; kiểu `jsonb` cho danh sách case |
| Gọi HTTP | **httpx** (AsyncClient) | Một client chung cho cả 5 loại nhà cung cấp; hỗ trợ thời gian chờ, proxy, header tuỳ ý, tắt xác minh TLS cho gateway nội bộ dùng chứng chỉ tự ký |
| Thử lại | **tenacity** | Thử lại có lùi thời gian khi mô hình lỗi tạm thời hoặc trả JSON sai lược đồ |
| Mã hoá | **cryptography** (Fernet) | Mã hoá API key khi lưu (NFR-S1) |
| Mật khẩu | **passlib[bcrypt]** | Băm mật khẩu (NFR-S3) |
| Phiên đăng nhập | **Starlette SessionMiddleware** + `itsdangerous` | Cookie phiên có ký, `HttpOnly` |
| Nhận upload | **python-multipart** | Nhận file và ảnh |

### 10.2. Kết nối mô hình

| Nhà cung cấp | Thư viện | Cơ chế ép JSON |
|---|---|---|
| Anthropic (Claude) | SDK `anthropic` | Tool use |
| OpenAI | SDK `openai` | `response_format` dạng `json_schema` |
| Google Gemini | SDK `google-genai` | `responseSchema` |
| Tương thích OpenAI (M2) | SDK `openai` với `base_url` | `response_format` nếu dịch vụ hỗ trợ, không thì dùng chế độ dự phòng |
| Tuỳ chỉnh (M3) | **httpx thuần** | Theo cờ khả năng của hồ sơ; không hỗ trợ thì ép bằng prompt rồi tự trích và kiểm tra JSON |

Cố ý **không** dùng khung trung gian kiểu LangChain: phần quan trọng nhất của sản phẩm là ép đúng
lược đồ JSON theo cơ chế riêng của từng nhà cung cấp, mà đó lại chính là thứ các khung trung gian
che đi.

### 10.3. Đọc tài liệu đầu vào

| Định dạng | Thư viện | Ghi chú |
|---|---|---|
| `.docx` | **python-docx** | Đọc cả nội dung bảng, không chỉ đoạn văn |
| `.pdf` | **pypdf** | Không có lớp text thì báo người dùng, không đoán |
| `.xlsx` | **openpyxl** | Chuyển thành bảng markdown |
| `.md` / `.txt` | thư viện chuẩn | Đọc thẳng |
| Ảnh | **Pillow** | Chuẩn hoá kích thước và nén trước khi mã hoá base64 |
| Nhận diện loại file | **filetype** | Theo nội dung thật, không theo phần mở rộng (NFR-S6) |

### 10.4. Xuất Excel

**openpyxl** — nạp chính file mẫu rồi ghi dữ liệu vào, nhờ vậy giữ nguyên gộp ô, màu, logo, độ
rộng cột. Mẫu mặc định cũng là một file `.xlsx` do openpyxl dựng sẵn (`scripts/build_default_template.py`)
nên chỉ có **một** đường xuất, dùng chung cho cả hai trường hợp.

Hạn chế đã biết: openpyxl không giữ được biểu đồ và một số đối tượng vẽ phức tạp — nếu mẫu công ty
có, phải kiểm tra lại ở giai đoạn 6.

### 10.5. Phía giao diện

| Công nghệ | Vai trò |
|---|---|
| **Jinja2** | Kết xuất HTML tại máy chủ |
| **HTMX 2** | Cập nhật từng mảnh giao diện (trạng thái sinh, lưới case) mà không cần khung SPA |
| **Alpine.js 3** | Trạng thái cục bộ của lưới sửa case |
| **Bootstrap 5.3** | Bố cục và thành phần biểu mẫu |

Toàn bộ tệp tĩnh **lưu trong dự án, không lấy từ CDN** — máy chủ nội bộ có thể không ra được
Internet. Không có Node.js, không có bước biên dịch giao diện.

### 10.6. Kiểm thử và chất lượng mã

| Công nghệ | Vai trò |
|---|---|
| **pytest** + **pytest-asyncio** | Kiểm thử đơn vị và tích hợp |
| **respx** | Giả lập phản hồi HTTP của nhà cung cấp mô hình — kiểm thử không tốn phí API |
| **ruff** | Kiểm tra và định dạng mã |
| **mypy** | Kiểm kiểu tĩnh (tuỳ chọn, ưu tiên cho `providers/` và `export/`) |

### 10.7. Triển khai và vận hành

| Công nghệ | Vai trò |
|---|---|
| **Docker** + **Docker Compose** | Hai dịch vụ: `app` và `postgres` |
| **Nginx** | Reverse proxy và TLS (tuỳ hạ tầng nội bộ) |
| **structlog** | Log dạng cấu trúc, có bộ lọc che API key trước khi ghi (NFR-S2) |

Biến môi trường bắt buộc: `DATABASE_URL`, `SECRET_KEY`, `ENCRYPTION_KEY`, `ALLOWED_MODEL_HOSTS`,
`UPLOAD_DIR`, `TEMPLATE_DIR`.

### 10.8. Đã cân nhắc nhưng không chọn

| Phương án | Lý do loại |
|---|---|
| SPA React/Vue | Thêm Node và bước biên dịch; giao diện ở đây chủ yếu là biểu mẫu và bảng — HTMX đủ dùng và triển khai đơn giản hơn nhiều |
| LangChain / LlamaIndex | Che mất cơ chế ép JSON riêng của từng nhà cung cấp — đúng phần quan trọng nhất; thêm phụ thuộc nặng |
| Celery + Redis | Thừa ở quy mô vài chục người. Bản 1.0 dùng tác vụ nền của FastAPI + cột `generation.status`; sau này đổi sang hàng đợi thật không phải sửa giao diện |
| SQLite | Đủ cho một người dùng, nhưng ở đây nhiều người ghi đồng thời và cần kiểu `jsonb` |
| Băm API key | Không dùng được — phải giải mã ra mới gọi được API; do đó bắt buộc mã hoá đối xứng với khoá ở biến môi trường |
| pandas để ghi Excel | Ghi đè làm mất định dạng file mẫu; openpyxl ghi lên chính file mẫu và giữ nguyên định dạng |

---

## Phụ lục A — Lược đồ JSON kết quả

```json
{
  "screen_name": "Sửa danh mục chương trình đào tạo",
  "ticket": "VLMS-3154",
  "general_preconditions": [
    "Đăng nhập bằng tài khoản có quyền quản trị hệ thống",
    "Chuẩn bị một danh mục thuộc trường hợp TH2"
  ],
  "skipped_groups": [
    { "group": "H", "reason": "Tài liệu không mô tả side-effect liên quan" }
  ],
  "error_messages": [
    { "field": "Đơn vị áp dụng", "message": "(chưa xác định — cần đối chiếu)" }
  ],
  "cases": [
    {
      "code": "TC-G2",
      "group": "G",
      "group_name": "Chặn phía server",
      "title": "Gửi đơn vị đang ngừng hoạt động",
      "precondition": "Mở màn sửa một danh mục thuộc TH2",
      "steps": [
        "Mở công cụ phát triển của trình duyệt",
        "Sửa giá trị gửi lên thành id của một đơn vị có trạng thái Ngừng hoạt động",
        "Gửi biểu mẫu"
      ],
      "data": "Đơn vị áp dụng = một đơn vị có trạng thái Ngừng hoạt động",
      "expected": "Máy chủ từ chối, hiện lỗi dưới trường Đơn vị áp dụng; dữ liệu không được ghi",
      "case_type": "abnormal",
      "priority": "Cao"
    }
  ]
}
```

Ràng buộc: `group` ∈ A..H · `case_type` ∈ normal | abnormal | boundary ·
`priority` ∈ Cao | Trung bình | Thấp · `code` theo mẫu `TC-<group><số thứ tự trong nhóm>`.

---

## Phụ lục B — Taxonomy: bộ luật liệt kê case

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

## Phụ lục C — Bộ ngữ cảnh VLXP (cài sẵn)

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

## Phụ lục D — Mẫu Excel mặc định

Áp dụng khi quản trị chưa nạp mẫu của công ty (FR-7.6). File cài sẵn:
`app/export/templates/mau-testcase-mac-dinh.xlsx`.

Đặt trong `app/` chứ không phải `storage/` vì `storage/` là volume dữ liệu người dùng, không đóng
gói vào image; mẫu mặc định phải đi theo image để bản cài mới nào cũng xuất được ngay.

**Mẫu là dữ liệu, không phải mã.** Không sửa tay file `.xlsx` — sửa `scripts/build_default_template.py`
rồi sinh lại và commit cả hai. Sửa tay biến mẫu thành khối nhị phân không xem lại được lịch sử.

### E.1. Cấu trúc file

| Trang | Trạng thái | Nội dung |
|---|---|---|
| `Testcase` | hiện | Lưới case — trang dữ liệu chính, `sheet_name` trỏ tới đây |
| `Thông tin chung` | hiện | Tiền điều kiện chung (FR-5.7), bảng tra thông báo lỗi (FR-5.8), nhóm bị bỏ qua kèm lý do (FR-5.4) |
| `Hướng dẫn` | hiện | Chú giải cho người nhận file: nhóm A–H, loại case, trạng thái thực thi |
| `DanhMuc` | ẩn | Nguồn dữ liệu cho ô chọn. Sửa ở đây là đổi được danh sách mà không phải sửa mã |

### E.2. Trang `Testcase`

| Dòng | Nội dung |
|---|---|
| 1 | Tiêu đề `DANH SÁCH TESTCASE`, gộp A1:L1 |
| 2 | `Màn hình / chức năng: {{screen_name}}` · `Mã ticket: {{ticket}}` |
| 3 | `Người tạo: {{author}}` · `Ngày tạo: {{created_at}}` |
| 4 | Dòng đệm, cố ý để trống |
| **5** | **Dòng tiêu đề cột** — giá trị hạt giống của `excel_template.header_row`; hệ thống vẫn tự dò lại theo FR-7.3 |
| 6+ | Vùng dữ liệu. 200 dòng đầu đã định dạng sẵn (khung, ngắt dòng, canh trên) |

Định dạng đi kèm: cố định dòng 1–5 và hai cột đầu (`freeze_panes = C6`); bộ lọc trên dòng tiêu đề;
in ngang khổ A4, ép vừa một trang bề ngang, **lặp lại dòng tiêu đề ở mọi trang in**.

### E.3. Mười hai cột chuẩn

| # | Tiêu đề cột | Rộng | Nguồn từ `CaseSet` (Phụ lục A) |
|---|---|---|---|
| 1 | STT | 6 | Số thứ tự trong cả bộ, đánh lại lúc xuất |
| 2 | Mã TC | 13 | `case.code` |
| 3 | Nhóm chức năng | 22 | `"{group} — {group_name}"` |
| 4 | Mô tả | 34 | `case.title` |
| 5 | Tiền điều kiện | 28 | `case.precondition` |
| 6 | Các bước thực hiện | 42 | `case.steps` — đánh số `1.`, `2.`… nối bằng ký tự xuống dòng |
| 7 | Dữ liệu | 26 | `case.data` |
| 8 | Kết quả mong đợi | 40 | `case.expected` |
| 9 | Loại | 14 | `case.case_type` đổi sang nhãn tiếng Việt (E.4) |
| 10 | Độ ưu tiên | 13 | `case.priority` |
| 11 | Kết quả thực tế | 26 | **Để trống** — QA điền khi chạy |
| 12 | Trạng thái | 14 | Mặc định `Chưa chạy` |

Hai cột cuối cố ý để trống: file xuất ra là **phiếu để chạy kiểm thử**, không phải báo cáo kết quả.

### E.4. Quy ước nhãn tiếng Việt (FR-7.12)

| Trường | Giá trị nội bộ | Nhãn trong Excel |
|---|---|---|
| `case_type` | `normal` / `abnormal` / `boundary` | Bình thường / Bất thường / Biên |
| `priority` | `Cao` / `Trung bình` / `Thấp` | giữ nguyên |
| Trạng thái | — (chỉ có trong Excel) | Chưa chạy · Đạt · Không đạt · Bị chặn · Không áp dụng |

Ánh xạ này là **một chiều, chỉ dùng lúc xuất**. Trong CSDL và trong JSON của mô hình vẫn là giá trị
nội bộ — đổi nhãn hiển thị không được kéo theo đổi dữ liệu đã lưu.

### E.5. Hỗ trợ nhập liệu trên file

| Thứ | Phạm vi | Nội dung |
|---|---|---|
| Ô chọn | cột Loại, Độ ưu tiên, Trạng thái | Lấy từ trang ẩn `DanhMuc`; gõ sai báo lỗi ngay |
| Tô màu theo điều kiện | cột Trạng thái | Đạt xanh · Không đạt đỏ · Bị chặn cam · Không áp dụng xám |
| Tô màu theo điều kiện | cột Độ ưu tiên | `Cao` in đỏ đậm |
| Kẻ sọc dòng | cả vùng dữ liệu | Bằng công thức nên thêm/xoá dòng vẫn đúng |

### E.6. Việc bộ ghi Excel phải làm

Bốn việc này thuộc `app/export/`, mẫu không tự làm được:

1. **Thay biến** ở khối tiêu đề (FR-7.13) — chỉ thay, không thực thi gì.
2. **Cắt phần thừa**: xoá các dòng đã định dạng sẵn còn lại sau case cuối, rồi thu `print_area`,
   vùng bộ lọc và vùng ô chọn về đúng dòng cuối. Không cắt thì file nộp cho khách có hàng trăm
   dòng kẻ khung rỗng.
3. **Nới vùng khi bộ case dài hơn 200 dòng**: chép định dạng của dòng 6 xuống các dòng thêm.
4. **Đổ trang `Thông tin chung`** từ `general_preconditions`, `error_messages`, `skipped_groups`.

### E.7. Sinh lại mẫu

```bash
python scripts/build_default_template.py     # ghi đè app/export/templates/mau-testcase-mac-dinh.xlsx
```

Kiểm thử `tests/unit/test_default_template.py` phải khẳng định: dòng tiêu đề dò được đúng ở dòng 5,
đủ 12 cột đúng tên và đúng thứ tự, ba ô chọn còn hiệu lực, và trang `DanhMuc` vẫn ở trạng thái ẩn.

### E.8. Profile mẫu thứ hai — VLXP (DEV-TCGEN-003)

Khi lần sinh chọn `style_profile = "vlxp"`, hệ thống dùng **mẫu thứ hai** (không thay mẫu 12 cột
chuẩn ở trên): `app/export/templates/mau-testcase-vlxp.xlsx`, sinh lại bằng
`scripts/build_vlxp_template.py`, ghi bằng `app/export/excel_writer_vlxp.py`.

Khác biệt cốt lõi so với mẫu mặc định:

- **Bộ cột**: Mã THKT · Mục đích · Tiền điều kiện · Bước · Kỳ vọng · Lần 1/2/3 (Chrome) · KQ hiện
  tại · Mã lỗi · Ghi chú. Bỏ STT/Nhóm/Dữ liệu/Loại/Độ ưu tiên (dữ liệu vẫn còn trong CaseSet, chỉ
  không xuất).
- **Khối thống kê** dòng 4–7 là công thức COUNTIF/COUNTA sống (P/F/PE/Tổng).
- **Mã case** là **công thức** `<prefix><n>` (tiền tố ở ô `B3`), tự bỏ qua dòng section.
- **Dòng section** chèn theo `TestCase.section` (cây thành phần), không có mã/lượt chạy.
- Là builtin thứ hai tham chiếu theo đường dẫn, **không** đặt `is_default` (giữ FR-7.6/7.11).

---

## Phụ lục — Lịch sử sửa đổi

| Phiên bản | Ngày | Nội dung | Người sửa |
|---|---|---|---|
| 1.0 | 2026-08-22 | Bản đầu | |
| 1.1 | 2026-08-24 | Bổ sung FR-10 (mô hình tuỳ chỉnh, 3 mức M1/M2/M3), bảng `provider_profile`, NFR-S9/S10 chống SSRF, UI-09/UI-10, AC-F8/F9/S4, RR-08/RR-09 và chương 10 — Công nghệ sử dụng | |
| 1.2 | 2026-08-24 | Mẫu Excel mặc định: viết lại FR-7.6, thêm FR-7.11..7.13, thêm Phụ lục D, bổ sung `sheet_name`/`is_builtin` cho bảng `excel_template`, siết lại AC-F4 và RR-01; §5 trỏ sang `docs/DATABASE.md`, §6.1 trỏ sang `docs/UI.md` | |
| 1.4 | 2026-08-25 | Ô chọn model thay ô nhập tự do cho nhà cung cấp gắn sẵn (viết lại FR-2.7, thêm FR-2.14, cột `models_json`); cho chọn **nhiều** bộ ngữ cảnh một lần sinh (viết lại FR-3.3, thêm FR-3.9, bảng `generation_context`); thêm AC-F13, AC-F14 | |
| 1.3 | 2026-08-24 | Đưa kết luận của DB-TCGEN-001 §13 và UI-TCGEN-001 §12 vào SRS: thêm FR-1.9/1.10, FR-3.7/3.8, FR-8.8, FR-9.6; nâng FR-3.4 lên *Bắt buộc*; viết lại §5 với 5 bảng mới (`context_preset_version`, `taxonomy_version`, `allowed_model_host`, `uploaded_file`, `generation_share`) và các cột còn thiếu của `generation`; thêm UI-03b và UI-11..UI-15; thêm NFR-O6, làm rõ NFR-M3 và NFR-O2; thêm AC-F10..F12, AC-S5, AC-S6 | |
| 1.5 | 2026-08-27 | Phụ lục D §E.8: profile mẫu thứ hai VLXP (DEV-TCGEN-003) — bộ cột/khối COUNTIF/mã công thức/dòng section, không thay mẫu 12 cột chuẩn | |
