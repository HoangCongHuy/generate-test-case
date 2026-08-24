# SRS — Hệ thống sinh testcase từ tài liệu (TestCase Generator)

| | |
|---|---|
| **Mã tài liệu** | SRS-TCGEN-001 |
| **Phiên bản** | 1.1 |
| **Ngày lập** | 2026-08-22 |
| **Ngày cập nhật** | 2026-08-24 |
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
| GĐ-03 | Mẫu Excel testcase của công ty có dòng tiêu đề nhận diện được | Phải cấu hình ánh xạ cột thủ công |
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

### 3.2. FR-2 — Cấu hình nhà cung cấp mô hình và API key

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-2.1 | Mỗi người dùng khai báo được nhiều bộ thông tin kết nối, mỗi bộ gồm: nhà cung cấp, API key, base URL (nếu là loại tương thích OpenAI), tên hiển thị | Bắt buộc |
| FR-2.2 | Hỗ trợ 5 loại nhà cung cấp: **Anthropic (Claude)**, **OpenAI**, **Google (Gemini)**, **OpenAI-compatible** (nhập base URL tự do), **Tuỳ chỉnh** (người dùng tự khai báo điểm cuối — chi tiết ở FR-10) | Bắt buộc |
| FR-2.3 | API key được **mã hoá khi lưu**; khoá mã hoá lấy từ biến môi trường của máy chủ | Bắt buộc |
| FR-2.4 | API key **không bao giờ** được ghi ra log, không trả về client dạng rõ; giao diện chỉ hiển thị dạng che | Bắt buộc |
| FR-2.5 | Người dùng chỉ xem/sửa/xoá được key của chính mình; quản trị **cũng không** đọc được key của người khác | Bắt buộc |
| FR-2.6 | Nút "Kiểm tra kết nối" gọi thử một request tối thiểu, báo thành công/thất bại kèm thông báo lỗi gốc | Bắt buộc |
| FR-2.7 | Danh sách model lấy động từ nhà cung cấp (nếu API hỗ trợ liệt kê), có bộ nhớ đệm; luôn cho phép **nhập tay** tên model | Bắt buộc |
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
| FR-3.3 | Khi sinh, người dùng chọn một Bộ ngữ cảnh từ danh sách | Bắt buộc |
| FR-3.4 | Bộ ngữ cảnh có phiên bản; lần sinh lưu lại phiên bản đã dùng để truy vết | Nên có |
| FR-3.5 | Người dùng bổ sung "ghi chú riêng cho lần sinh này", ghép thêm vào ngữ cảnh mà không sửa bộ gốc | Nên có |
| FR-3.6 | Quản trị sửa được **Taxonomy** (bộ luật liệt kê case, Phụ lục B) như một tài liệu markdown | Bắt buộc |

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
| FR-7.6 | Chưa có mẫu → dùng bộ cột chuẩn: STT, Mã TC, Nhóm chức năng, Mô tả, Tiền điều kiện, Các bước thực hiện, Dữ liệu, Kết quả mong đợi, Loại, Độ ưu tiên, Kết quả thực tế, Trạng thái | Bắt buộc |
| FR-7.7 | Ô nhiều dòng (các bước) phải xuống dòng trong ô, bật ngắt dòng tự động | Bắt buộc |
| FR-7.8 | Tên file: `Testcase_<màn hình>_<ticket>_<yyyymmdd>.xlsx` | Bắt buộc |
| FR-7.9 | Xuất kèm bản `.md` chi tiết (tiền điều kiện, ghi chú, bảng tra lỗi — phần không nhét vừa ô Excel) | Nên có |
| FR-7.10 | Hỗ trợ nhiều mẫu Excel, người dùng chọn mẫu khi xuất | Có thì tốt |

### 3.8. FR-8 — Lịch sử

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-8.1 | Lưu mỗi lần sinh: người tạo, thời điểm, tên màn hình, ticket, nhà cung cấp + model, bộ ngữ cảnh, bản gốc và bản đã sửa | Bắt buộc |
| FR-8.2 | Danh sách lịch sử của **chính người dùng**, mới nhất trước, tìm kiếm theo tên màn hình/ticket | Bắt buộc |
| FR-8.3 | Mở lại một lần sinh cũ để xem, sửa tiếp và xuất lại | Bắt buộc |
| FR-8.4 | Xoá một bản ghi lịch sử của mình | Bắt buộc |
| FR-8.5 | Lưu **nội dung tài liệu đầu vào** kèm bản ghi để tái lập được | Nên có |
| FR-8.6 | Chia sẻ một lần sinh cho người dùng khác trong hệ thống (chỉ đọc) | Có thì tốt |
| FR-8.7 | Không lưu file tài liệu/ảnh gốc quá 30 ngày | Nên có |

### 3.9. FR-9 — Quản trị hệ thống

| Mã | Yêu cầu | Ưu tiên |
|---|---|---|
| FR-9.1 | Màn quản trị người dùng (xem FR-1.6) | Bắt buộc |
| FR-9.2 | Màn quản trị Bộ ngữ cảnh và Taxonomy (xem FR-3) | Bắt buộc |
| FR-9.3 | Màn nạp/thay/xoá mẫu Excel và cấu hình bí danh cột (xem FR-7.5) | Bắt buộc |
| FR-9.4 | Nhật ký hoạt động: ai sinh gì, lúc nào, model nào, thành công/thất bại — **không kèm nội dung tài liệu, không kèm key** | Nên có |
| FR-9.5 | Thống kê số lần sinh theo người dùng và theo tháng | Có thì tốt |

### 3.10. FR-10 — Mô hình tuỳ chỉnh do người dùng khai báo

Yêu cầu này bảo đảm công cụ **không bị khoá vào một nhà cung cấp nào**: người dùng gọi được mô hình
của chính họ — model chạy trên máy chủ nội bộ, model tự triển khai, hoặc gateway riêng của công ty.

Ba mức tuỳ biến, tăng dần; người dùng chọn mức thấp nhất đủ dùng:

| Mức | Tên | Người dùng khai báo | Dùng khi |
|---|---|---|---|
| **M1** | Nhà cung cấp gắn sẵn | Chọn nhà cung cấp + API key + chọn/nhập tên model | Claude, GPT, Gemini |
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
| FR-10.10 | URL của hồ sơ chỉ được trỏ tới miền/dải IP trong **danh sách cho phép** do quản trị cấu hình; chặn mặc định địa chỉ loopback và điểm cuối metadata của máy ảo đám mây | Bắt buộc |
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
| NFR-M3 | Sửa bộ luật liệt kê case không cần triển khai lại (là dữ liệu, không phải mã) |
| NFR-M4 | Dùng cho dự án khác chỉ cần tạo Bộ ngữ cảnh mới |
| NFR-M5 | Có kiểm thử tự động cho: bộ chuyển đổi tài liệu, ánh xạ cột Excel, kiểm tra lược đồ JSON |

### 4.5. Triển khai và vận hành

| Mã | Yêu cầu |
|---|---|
| NFR-O1 | Triển khai bằng `docker compose up -d` với 2 dịch vụ: ứng dụng và PostgreSQL |
| NFR-O2 | Cấu hình qua biến môi trường: `DATABASE_URL`, `SECRET_KEY`, `ENCRYPTION_KEY`, `STORAGE_PATH` |
| NFR-O3 | Có endpoint kiểm tra sức khoẻ `/healthz` |
| NFR-O4 | Có hướng dẫn sao lưu và phục hồi cơ sở dữ liệu |
| NFR-O5 | Ứng dụng chạy được sau khi máy chủ khởi động lại mà không cần thao tác tay |

---

## 5. Mô hình dữ liệu

```
user ──1:n──▶ api_credential          (thông tin kết nối model, key mã hoá)
  │
  └──1:n──▶ generation ──1:n──▶ generation_case
                  │
                  └──n:1──▶ context_preset (bản ngữ cảnh đã dùng)

provider_profile (hồ sơ mô hình: gắn sẵn / tương thích OpenAI / tuỳ chỉnh)
     ▲
     └── api_credential.provider_profile_id

excel_template   (mẫu Excel + bảng bí danh cột)
audit_log        (nhật ký thao tác)
```

| Bảng | Cột chính | Ghi chú |
|---|---|---|
| `user` | id, username, password_hash, full_name, is_admin, is_active, created_at | |
| `api_credential` | id, user_id, provider_profile_id, label, base_url, api_key_encrypted, is_default | `base_url` và `api_key_encrypted` được phép rỗng khi điểm cuối nội bộ không cần xác thực |
| `provider_profile` | id, owner_user_id, name, kind, endpoint_url, http_method, headers_json, auth_mode, payload_template, response_path, usage_path_json, image_format, supports_vision, supports_json_schema, timeout_s, verify_tls, created_at | `kind` ∈ builtin / openai_compatible / custom · `owner_user_id` = NULL nghĩa là hồ sơ dùng chung do quản trị tạo |
| `context_preset` | id, name, description, content_md, version, updated_by, updated_at | Bản VLXP cài sẵn |
| `generation` | id, user_id, screen_name, ticket, provider, model, context_preset_id, status, input_text, input_files_json, token_in, token_out, created_at | `status` ∈ pending / running / done / failed |
| `generation_case` | id, generation_id, seq, case_code, group_code, title, precondition, steps, data, expected, case_type, priority, is_edited | `case_type` ∈ normal / abnormal / boundary; `priority` ∈ Cao / Trung bình / Thấp |
| `excel_template` | id, name, file_path, header_row, column_alias_json, is_default | |
| `audit_log` | id, user_id, action, target, result, created_at | Không chứa nội dung tài liệu và không chứa key |

---

## 6. Giao diện

### 6.1. Danh sách màn hình

| Mã | Màn hình | Vai trò | Nội dung chính |
|---|---|---|---|
| UI-01 | Đăng nhập | Tất cả | Tên đăng nhập, mật khẩu |
| UI-02 | Sinh testcase | QA/BA | Chọn bộ ngữ cảnh, chọn model, nhập tên màn hình + ticket, dán text/upload file/đính ảnh, nút Sinh |
| UI-03 | Kết quả (lưới) | QA/BA | Bảng case gom nhóm A–H, sửa/thêm/xoá, cảnh báo nhóm thiếu, nút Tải Excel |
| UI-04 | Lịch sử | QA/BA | Danh sách lần sinh, tìm kiếm, mở lại |
| UI-05 | Cài đặt của tôi | QA/BA | Quản lý API key, kiểm tra kết nối, đổi mật khẩu |
| UI-06 | Quản trị — Người dùng | Quản trị | Tạo/khoá/đặt lại mật khẩu |
| UI-07 | Quản trị — Bộ ngữ cảnh | Quản trị | Soạn thảo markdown, xem phiên bản |
| UI-08 | Quản trị — Mẫu Excel | Quản trị | Nạp mẫu, xem cột nhận diện được, cấu hình bí danh cột |
| UI-09 | Hồ sơ mô hình | QA/BA + Quản trị | Tạo/sửa/nhân bản hồ sơ tuỳ chỉnh: URL, header, mẫu payload, đường dẫn kết quả, cờ khả năng, kiểm tra kết nối |
| UI-10 | Quản trị — Miền cho phép | Quản trị | Khai báo miền/dải IP mà hồ sơ mô hình được phép gọi tới |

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
| AC-F4 | Không có mẫu: xuất đủ 12 cột chuẩn |
| AC-F5 | Upload `.docx` có bảng → nội dung bảng xuất hiện trong ngữ cảnh gửi cho model |
| AC-F6 | Ảnh đính kèm được model có thị giác đọc; model không hỗ trợ thì giao diện chặn từ đầu |
| AC-F7 | Mở lại một lần sinh cũ từ Lịch sử, sửa tiếp và xuất lại thành công |
| AC-F8 | Khai báo một hồ sơ tuỳ chỉnh trỏ tới model nội bộ (ví dụ Ollama trên máy chủ nội bộ) và sinh được testcase đầy đủ mà **không sửa một dòng mã nào** |
| AC-F9 | Hồ sơ tuỳ chỉnh không hỗ trợ ép JSON theo lược đồ vẫn cho ra kết quả đúng lược đồ nhờ cơ chế dự phòng ở FR-10.6 |

### 7.3. Tiêu chí bảo mật

| Mã | Tiêu chí |
|---|---|
| AC-S1 | Sau một phiên sử dụng đầy đủ, tìm toàn bộ log không thấy chuỗi API key nào |
| AC-S2 | Đọc trực tiếp bảng `api_credential` thấy key ở dạng mã hoá |
| AC-S3 | Đăng nhập bằng tài khoản A không mở được lịch sử và không đọc được key của tài khoản B (thử gọi thẳng API) |
| AC-S4 | Tạo hồ sơ tuỳ chỉnh trỏ tới `http://127.0.0.1` hoặc `http://169.254.169.254` → bị từ chối kèm lý do rõ ràng |

---

## 8. Phạm vi theo giai đoạn

| GĐ | Nội dung | Kết quả bàn giao |
|---|---|---|
| **1** | Lát cắt dọc: FastAPI + một nhà cung cấp + dán text + sinh JSON + lưới sửa + xuất Excel cột chuẩn. Chưa đăng nhập, chạy cục bộ | Chạy được đầu-cuối, nhìn thấy kết quả thật |
| **2** | **Tinh chỉnh chất lượng**: lặp trên cặp đối chứng TL-04 → TL-02 cho tới khi đạt AC-Q1..Q5 | Bộ Taxonomy + Bộ ngữ cảnh VLXP đạt chuẩn |
| **3** | Đa nhà cung cấp: OpenAI, Gemini, OpenAI-compatible + chọn model + kiểm tra kết nối | AC-F1 |
| **3b** | Hồ sơ mô hình tuỳ chỉnh (M3): mẫu payload, đường dẫn kết quả, cờ khả năng, chế độ ép JSON dự phòng, danh sách miền cho phép | AC-F8, AC-F9, AC-S4 |
| **4** | Đăng nhập, phân quyền, lịch sử, PostgreSQL, mã hoá key | AC-S1..S3, FR-8 |
| **5** | Upload file và ảnh, xử lý tài liệu dài | AC-F5, AC-F6 |
| **6** | Mẫu Excel công ty, ánh xạ cột, màn quản trị bộ ngữ cảnh | AC-F3 |
| **7** | Docker Compose, triển khai nội bộ, hướng dẫn sử dụng cho QA | NFR-O1..O5 |

Giai đoạn 2 là giai đoạn tốn thời gian nhất và quyết định giá trị sản phẩm — không rút ngắn để
chạy sang giai đoạn 3.

---

## 9. Rủi ro

| Mã | Rủi ro | Ảnh hưởng | Giảm thiểu |
|---|---|---|---|
| RR-01 | **Chưa có mẫu Excel công ty** | Không xuất đúng biểu mẫu nộp | Làm bộ cột chuẩn trước; phần ánh xạ cột tách riêng, thay mẫu không sửa mã |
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

**openpyxl** — nạp chính file mẫu của công ty rồi ghi dữ liệu vào, nhờ vậy giữ nguyên gộp ô, màu,
logo, độ rộng cột. Hạn chế đã biết: openpyxl không giữ được biểu đồ và một số đối tượng vẽ phức
tạp — nếu mẫu có, phải kiểm tra lại ở giai đoạn 6.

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

## Phụ lục D — Lịch sử sửa đổi

| Phiên bản | Ngày | Nội dung | Người sửa |
|---|---|---|---|
| 1.0 | 2026-08-22 | Bản đầu | |
| 1.1 | 2026-08-24 | Bổ sung FR-10 (mô hình tuỳ chỉnh, 3 mức M1/M2/M3), bảng `provider_profile`, NFR-S9/S10 chống SSRF, UI-09/UI-10, AC-F8/F9/S4, RR-08/RR-09 và chương 10 — Công nghệ sử dụng | |
