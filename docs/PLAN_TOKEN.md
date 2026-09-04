# Kế hoạch giảm độ dài phản hồi và mức tiêu token khi sinh đủ 8 nhóm

| | |
|---|---|
| **Mã tài liệu** | DEV-TCGEN-004 |
| **Phiên bản** | 1.2 — sửa lại LỖI-2; thêm LỖI-3, LỖI-4; kết quả verify §4bis |
| **Ngày lập** | 2026-08-27 |
| **Bối cảnh** | Sinh với cả 8 nhóm A–H, phản hồi mô hình quá dài → chạm trần token / treo lượt sinh |
| **Đi kèm** | `docs/PLAN_VLXP.md` (DEV-TCGEN-003), `docs/STYLE_REPORT.md` (DEV-TCGEN-002) |
| **Trạng thái** | Đề xuất — **chưa sửa dòng code nào** |

---

## 1. Đo được gì

Đo trên chính lần sinh 116 (`style_profile = vlxp`, hồ sơ **OpenCode Go / deepseek-v4-flash**,
`groups_per_call = 2`, `max_tokens = 32000`, `timeout_s = 300`, tài liệu 1.331 ký tự).

### 1.1. Đầu vào bị gửi lại nguyên vẹn ở mỗi lô

| Thành phần | Ký tự | ~Token |
|---|---:|---:|
| `system` (seed phong cách + taxonomy) | 5.292 | 2.035 |
| `user` (màn hình + tri thức dự án + tài liệu + việc cần làm) | 3.870 | 1.488 |
| **Nền mỗi lượt** | **9.162** | **3.523** |
| Lược đồ JSON gửi kèm `response_format` | 2.172 | 835 |

`groups_per_call = 2` ⇒ 4 lô. Mỗi lô gửi lại **toàn bộ** phần nền:

```
lô AB: ~3.579 tok
lô CD: ~3.625 tok   (kèm 12 mã case đã có)
lô EF: ~3.656 tok   (kèm 24 mã)
lô GH: ~3.686 tok   (kèm 36 mã)
──────────────────────────────
tổng : ~14.546 tok đầu vào — gấp 4,13× so với gọi một lượt
```

Cộng lược đồ JSON 835 tok × 4 lô nữa. Danh sách `existing_codes` (`prompt/builder.py:139`) phình
tuyến tính theo số case đã sinh.

### 1.2. Đầu ra chở 11 trường, khuôn VLXP chỉ đọc 5

`caseset_json_schema()` bắt mô hình sinh đủ `code, group, group_name, title, precondition, steps,
data, expected, case_type, priority, section`. Nhưng `export/default_columns_vlxp.py:29-35` chỉ
dùng **`title`, `precondition`, `steps`, `expected`** — còn `code` thì cột A là **công thức Excel**,
giá trị mô hình trả về bị `renumber()` ghi đè (`schemas/case.py:113-121`).

Đo trên một case VLXP tiêu biểu:

| | Ký tự | ~Token |
|---|---:|---:|
| 1 case đủ 11 trường | 514 | 197 |
| 1 case chỉ 6 trường thật sự dùng | 391 | 150 |

⇒ **lãng phí 24% đầu ra**. Ở quy mô 80 case: ~15.760 tok so với ~12.000 tok, chênh ~3.760 tok.

### 1.3. Không có trần cho tổng đầu ra

`max_tokens = 32000` áp **cho từng lô**, không có ngân sách chung. 4 lô ⇒ trần lý thuyết
**128.000 token đầu ra** cho một lần sinh. Không chỗ nào trong `system_vlxp.md` hay
`taxonomy_vlxp.md` giới hạn số case; ngược lại `taxonomy_vlxp.md` yêu cầu duyệt **cây thành phần**
nhân với **ma trận biến thể** — tổ hợp không có biên trên.

### 1.4. Bốn lỗi phát hiện khi verify VLXP

**LỖI-1 — bản taxonomy trong CSDL ghi đè seed VLXP.**

`generation_service.build_prompt()` chọn `SEED_TAXONOMY_VLXP` theo `style_profile`, rồi ngay sau đó:

```python
if generation.taxonomy_version_id:
    version = await session.get(TaxonomyVersion, generation.taxonomy_version_id)
    if version:
        taxonomy_md = version.content_md      # ghi đè vô điều kiện
```

CSDL đang có `taxonomy_version` id=1, nội dung **trùng khớp từng ký tự với `prompt/taxonomy.md`**
(1.548 ký tự, đã đối chiếu). Lần sinh 116 mang `taxonomy_version_id = 1`.

⇒ Lần sinh VLXP **thực tế nhận taxonomy A–H mặc định**, không phải `taxonomy_vlxp.md`.
`taxonomy_vlxp.md` là code chết chừng nào bảng `taxonomy_version` còn một dòng.
Hệ quả kép: sai phong cách, và mô hình nhận **hai bộ luật xung đột** (system nói "cây section",
taxonomy nói "liệt kê theo nhóm A–H") — đây là một nguyên nhân trực tiếp làm phản hồi phình ra.

**LỖI-2 — không có trần cho **tổng** thời gian một lần sinh.**

> Bản 1.0 của tài liệu này ghi rằng `timeout_s` "không chặn được lượt gọi dài". **Sai.** Đo lại
> thấy timeout đọc có kích hoạt: lô 2 nhóm ném đúng `httpx.ReadTimeout` ở 300 giây, và lần sinh
> 118 kết thúc `failed` sau 604.605 ms ≈ 2 × 300 s. Cơ chế thật khác, và tệ hơn về mặt tổng thời gian.

Hai chuyện chồng lên nhau:

1. **Mỗi timeout bị nhân đôi rồi nhân tiếp theo số lô.** `TRANSIENT_TRIES = 2` coi timeout là lỗi
   đường truyền nên thử lại một lần nữa. Cận trên của một lần sinh là
   `số_lô × TRANSIENT_TRIES × timeout_s` — với 8 nhóm, `groups_per_call = 2`, `timeout_s = 300`
   thì bằng **40 phút**, và không chỗ nào chặn con số đó.
2. **Bản ghi mồ côi khi tiến trình khởi động lại.** Lần sinh 115 và 116 kẹt `running` không phải
   vì timeout hỏng, mà vì `uvicorn --reload` nạp lại worker giữa lúc tác vụ nền đang chạy. Khối
   `except` trong `run()` không bao giờ chạy, nên trạng thái không bao giờ chuyển sang `failed`.

⇒ Phản hồi càng dài thì lần sinh càng lâu theo cấp số nhân, và mỗi lần nạp lại code trong lúc
đang sinh để lại một bản ghi kẹt `running` — người dùng không thấy lỗi, chỉ thấy spinner.

**LỖI-3 — `expected` khai kiểu `str`, nhưng prompt VLXP mô tả nó như một danh sách.**

`system_vlxp.md` dạy: *"Kết quả mong đợi phải mirror bước… Viết `expected` thành nhiều dòng, mỗi
dòng một kỳ vọng"*, kèm ví dụ `2.1.` / `2.2.`. Ngay bên cạnh, `steps` là `list[str]`. Mô hình nào
đọc kỹ chỉ dẫn cũng suy ra `expected` cũng phải là danh sách — nhưng lược đồ khai `expected: str`.

Tái hiện được, trên hai model độc lập:

```
glm-5.3-flash  → cases.0..4.expected: Input should be a valid string
kimi-k2.5      → cases.0..4.expected: Input should be a valid string
```

Nguyên văn thứ mô hình trả về: `expected: ['1. Hiển thị tiêu đề màn hình "Danh sách Chứng nhận
mẫu"', '2.1. Ô tìm kiếm hiển thị placeholder…']` — đúng nội dung, sai kiểu.

⇒ `ValidationError` ⇒ `_call_with_retry` gọi lại **toàn bộ lô** với chỉ dẫn sửa lỗi. Một lỗi kiểu
duy nhất nhân đôi chi phí token của cả lô, và nếu lần hai vẫn sai thì mất trắng cả lô.
Đây vừa là lỗi chất lượng, vừa là **nguồn tốn token thứ bảy** không có trong bảng §2.

**LỖI-4 — sinh bổ sung một nhóm làm vỡ hệ mã VLXP.**

`_do_generate` gọi `case_service.renumber()` cho phong cách vlxp sau khi sinh xong. `regenerate_group`
(`generation_service.py:657-696`) **không** gọi. Mà `append_cases` khi gặp mã trùng thì đặt lại
mã bằng một chuỗi cứng:

```python
code = f"TC-{case.group}{in_group + suffix}"   # case_service.py:110 — luôn là khuôn default
```

Đo trên lần sinh 122 (nhóm A sinh chính, rồi bổ sung B, F, G):

```
15 case, prefix='DSCN_'
11 mã lạc: TC-B2, TC-B3, TC-B4, TC-B5, TC-F2, TC-F3, …
```

⇒ Bổ sung nhóm nào thì nhóm đó mang mã khuôn mặc định. Excel không lộ ra vì cột A là công thức,
nhưng **lưới UI-03 hiển thị mã sai**, và mọi thứ đọc `case_code` đều thấy hai hệ mã lẫn lộn.
Sửa: `regenerate_group` gọi `case_service.renumber()` như `_do_generate`, và nhánh đặt lại mã
trong `append_cases` phải theo `style_profile`.

---

## 2. Bảy nguồn tốn token, xếp theo mức độ

| # | Nguồn | Cỡ lãng phí ước tính | Sửa bằng |
|---|---|---:|---|
| 1 | Không có trần số case; taxonomy yêu cầu tổ hợp không có biên | lớn nhất, không đo được cận trên | T0-1, T0-3, C6 |
| 2 | Đầu vào lặp lại 4 lô | ~11.000 tok/lần sinh | C4 (cache), T0-6 |
| 3 | 5 trường thừa trên mỗi case ở khuôn VLXP | ~24% đầu ra | C2 |
| 4 | Token suy luận (`reasoning_content`) của mô hình flash | thay đổi theo model | T0-7 |
| 5 | Lược đồ JSON 835 tok × 4 lô | ~2.500 tok | C2 (lược đồ gọn theo phong cách) |
| 6 | `existing_codes` phình dần, vô dụng ở VLXP | ~300–800 tok | C3 |
| 7 | `expected` sai kiểu ⇒ gọi lại nguyên lô (LỖI-3) | **×2 chi phí lô đó** | C9 |

---

## 3. Tầng T0 — làm được ngay, **không sửa code**

Tất cả đều là chỉnh cấu hình qua giao diện hoặc dữ liệu, không đụng mã nguồn.

### T0-1. Đặt trần số case ngay trong taxonomy (Quản trị → `/admin/taxonomy`)

Thêm vào cuối bản taxonomy đang dùng một khối ngân sách, ví dụ:

```markdown
## Ngân sách đầu ra (bắt buộc)

- Mỗi nhóm tối đa 8 case. Toàn bộ lần sinh tối đa 55 case.
- Ưu tiên phủ rộng trước, đào sâu sau: mỗi nhánh lấy case tiêu biểu nhất, không trải hết biến thể.
- `steps` tối đa 5 bước; `expected` tối đa 4 dòng; không lặp lại nội dung bước trong kỳ vọng.
- Vượt ngân sách thì bỏ case ít giá trị nhất, không rút ngắn bằng cách viết tắt.
```

Đây là đòn bẩy mạnh nhất và rẻ nhất. **Lưu ý:** bảng `taxonomy_version` dùng chung cho cả hai
phong cách (LỖI-1) nên thay đổi này ảnh hưởng luôn khuôn mặc định — chấp nhận được vì trần case
có lợi cho cả hai, nhưng phải biết mà lường.

### T0-2. `Nhóm mỗi lượt`: 2 → 1 (Hồ sơ mô hình → OpenCode Go)

| | 4 lô (hiện tại) | 8 lô |
|---|---:|---:|
| Đầu vào | ~14.546 tok | ~29.500 tok |
| Đầu ra mỗi lô | ~2 nhóm case | ~1 nhóm case |
| Nguy cơ chạm `max_tokens` | có | gần như không |
| Nguy cơ treo cả lượt | 1 lô hỏng mất 2 nhóm | 1 lô hỏng mất 1 nhóm |

Đổi lại đầu vào tăng ~15.000 tok. Đây là **đánh đổi có chủ đích**: đầu vào rẻ hơn đầu ra ở hầu hết
biểu giá, và nó chấm dứt tình trạng một lô dài vô tận kéo sập cả lần sinh. Nếu ưu tiên tiết kiệm
tuyệt đối thì giữ 2 và dựa vào T0-1 + T0-3.

### T0-3. `Hạn mức token`: 32000 → 8000 (Hồ sơ mô hình)

Trần cứng cho mỗi lô. Với `groups_per_call = 1`, 8.000 token thừa sức cho 8 case một nhóm.
Trần thấp biến "phản hồi dài vô hạn" thành "phản hồi bị cắt" — hỏng thấy được, không phải treo.

> Bắt buộc đi kèm T0-2. Giữ `groups_per_call = 2` mà hạ trần xuống 8.000 thì JSON dễ bị cắt giữa
> chừng → `not_json` → tiêu lượt thử lại.

### T0-4. `Chờ (giây)`: 300 → 180 (Hồ sơ mô hình)

Không chữa được LỖI-2 nhưng thu hẹp cửa sổ treo ở những lượt mà timeout đọc có kích hoạt.

### T0-5. Đừng chọn cả 8 nhóm trong một lần sinh

Màn Sinh testcase cho chọn nhóm. Cách dùng rẻ hơn hẳn:

1. Lần sinh chính: **A–D** (khung màn hình + validate + liên động + nghiệp vụ).
2. Xem lưới, xoá case rác.
3. Dùng **sinh bổ sung từng nhóm** (FR-5.10) cho **E, F, G, H** — mỗi lần một nhóm.

Vẫn tốn đầu vào mỗi lượt, nhưng người dùng kiểm soát được điểm dừng và không bao giờ có một
phản hồi khổng lồ.

### T0-6. Cắt gọn bộ ngữ cảnh đang chọn (Cài đặt → Bộ ngữ cảnh)

Bộ `VLXP / VLMS` là 1.768 ký tự (~680 tok) và bị gửi lại **ở mọi lô**. Ở `groups_per_call = 2`
đó là ~2.720 tok mỗi lần sinh; ở 8 lô là ~5.440. Rà lại, giữ đúng phần mô hình không suy ra được
từ tài liệu. Chỉ chọn bộ ngữ cảnh thật sự liên quan tới màn hình đang sinh.

### T0-7. Thử mô hình không suy luận dài

`openai_provider._empty_content_message` cho thấy gateway có trả `reasoning_content` — phần suy
luận **tính vào token đầu ra**. Hồ sơ OpenCode Go có sẵn 30 model; nên đo thử 3–4 model trên cùng
một tài liệu và so `token_out` / `duration_ms` trước khi chốt mặc định.

### Ước tính gộp cho T0

| Cấu hình | Đầu vào | Đầu ra (≈80 case → ≈50 case) | Tổng |
|---|---:|---:|---:|
| Hiện tại (4 lô, không trần) | ~14.500 | ~15.800 + suy luận | ~30.000+ |
| T0-1 + T0-3, giữ 4 lô | ~14.500 | ~9.900 | ~24.400 |
| T0-1 + T0-2 + T0-3 (8 lô) | ~29.500 | ~9.900 | ~39.400 nhưng **không treo** |
| T0-1 + T0-5 (A–D trước, bổ sung sau) | theo nhu cầu | theo nhu cầu | thấp nhất, người dùng lái |

Kết luận T0: **T0-1 là thứ phải làm đầu tiên**. T0-2/T0-3 mua sự ổn định bằng token đầu vào —
đáng nếu ưu tiên hết treo; nếu ưu tiên tiết kiệm thuần thì T0-1 + T0-5.

---

## 4. Tầng T1 — đề xuất sửa code (đợt sau)

Xếp theo tỉ lệ lợi ích / rủi ro.

| Mã | Việc | File | Lợi ích | Ghi chú |
|---|---|---|---|---|
| **C1** | Sửa thứ tự ưu tiên taxonomy: bản trong CSDL chỉ ghi đè seed **cùng phong cách** | `services/generation_service.py` (`build_prompt`) | Chữa LỖI-1; hết xung đột hai bộ luật | Cần cột phong cách cho `taxonomy_version`, hoặc hai dòng riêng |
| **C2** | `caseset_json_schema(style)` — khuôn vlxp bỏ `data`, `case_type`, `priority`, `group_name`, `code` | `schemas/case.py`, `generation_service._build_request` | −24% đầu ra, −~30% lược đồ × mỗi lô | Giữ trường trong model Python, chỉ ẩn khỏi lược đồ gửi đi |
| **C3** | Không gửi `existing_codes` ở phong cách vlxp | `prompt/builder.build_group_batch` | −300…800 tok | Mã bị `renumber()` ghi đè, cột A là công thức — gửi đi là vô nghĩa |
| **C4** | Bật prompt caching cho phần nền lặp lại giữa các lô | `providers/*` | −60…75% token đầu vào lô 2..N | Anthropic `cache_control`; OpenAI/gateway tự cache tiền tố |
| **C5** | Ngân sách token + hạn chót **toàn lần sinh**, không chỉ từng lô | `generation_service._generate_by_batches` | Chặn trần tuyệt đối | Hết ngân sách thì dừng, ghi các nhóm còn lại vào `skipped_groups` |
| **C6** | Nói trần số case ngay trong `build_group_batch` ("lô này tối đa N case") | `prompt/builder.py` | Cùng tác dụng T0-1 nhưng theo lô, không đụng dữ liệu chung | Thay được T0-1 khi đã có |
| **C7** | Hạn chót cho **cả lần sinh**, và đừng thử lại timeout như lỗi đường truyền | `_generate_by_batches`, `_generate_once` | Chữa LỖI-2 (1); cận trên 40 phút biến mất | Timeout đọc **có** chạy; vấn đề là nó bị nhân đôi rồi nhân theo số lô |
| **C8** | Dọn bản ghi mồ côi `running` lúc khởi động | `main.py` / lệnh CLI | Chữa LỖI-2 (2) | `--reload` giết tác vụ nền giữa chừng; đánh `failed` kèm lý do |
| **C9** | `expected: str \| list[str]`, validator ghép list thành chuỗi nhiều dòng | `schemas/case.py` | Chữa LỖI-3; bỏ hẳn một vòng thử lại tốn token | Rẻ và không phá `default`: chuỗi vào vẫn ra chuỗi |
| **C10** | `regenerate_group` gọi `renumber()`; nhánh đặt lại mã trong `append_cases` theo `style_profile` | `generation_service.py:657`, `case_service.py:110` | Chữa LỖI-4; lưới hết hai hệ mã lẫn lộn | Không đụng khuôn `default` |

**Thứ tự phụ thuộc:** C9, C1, C7, C8 là sửa lỗi — làm trước, và C9 trước hết vì rẻ nhất mà chặn
được một vòng gọi lại nguyên lô. C2 + C3 độc lập, làm song song. C4 cần biết gateway có hỗ trợ
cache tiền tố không — đo trước khi làm. C5 + C6 làm sau cùng vì cần số liệu từ C2 để đặt ngân
sách cho đúng.

---

## 4bis. Kết quả verify khuôn VLXP (2026-08-27)

Chạy bằng chính mô hình đã cài — **OpenCode Go / deepseek-v4-flash**, credential 12 — trên tài
liệu VLMS-4102 "Danh sách Chứng nhận mẫu".

**Nửa sinh — đạt.** Mô hình trả đúng phong cách VLXP: `case_prefix` tự đặt theo tên chức năng
(`DSCN_`), `section` là đường dẫn cây (`Giao diện > Bảng kết quả`), `expected` đánh số mirror bước
với mức con `x.y`, `data` để trống vì dữ liệu đã nhúng vào tiền điều kiện.

**Nửa xuất — đạt 23/23** điều khoản của `PLAN_VLXP` §5, kiểm bằng cách mở lại workbook với openpyxl:

| Điều khoản | Kết quả |
|---|---|
| Ô prefix `B3` = `case_prefix` | `'DSCN_'` |
| Khối thống kê là công thức sống | `=COUNTIF($I$11:$I$310,"P")` — 4 ô |
| Header 2 tầng | dòng 9 `Chrome`, dòng 10 `Mã THKT … Kỳ vọng` + `Lần 1/2/3` |
| Dòng section tự chèn khi đổi nhánh | 3 dòng cho 3 nút cây, merge `A:K`, thụt lề theo cấp |
| Dòng section không có Kỳ vọng | công thức mã bỏ qua đúng như thiết kế |
| Cột mã là công thức, không phải giá trị chết | `=IF($E13="","",$B$3&(ROW()-10-COUNTBLANK($E$11:$E13)))` |
| `renumber('vlxp')` tuần tự | `DSCN_1 … DSCN_5` |
| Sheet `Thông tin chung` | có |

**Nhiều nhóm, mỗi lượt một nhóm — lần sinh 122.** Sinh chính nhóm A rồi bổ sung B, F, G:
15 case, 6 nút cây section, `token_in = 12.920`, `token_out = 5.702`. Từng lượt về trong
**7–11 giây** sau khi gateway ấm — so với 200 giây timeout ở lượt đầu. Workbook lại đạt toàn bộ
6 điều khoản kiểm ở quy mô này, cây section dựng đúng thứ bậc:

```
11  'Giao diện'
12  '    Giao diện chung'
14  '    Bảng kết quả'
16  '    Phân trang'
18  'Phân quyền'
19  '    Truy cập trực tiếp URL'
```

**Hai hỏng lộ ra ở quy mô nhiều nhóm** — cả hai là hệ quả của lỗi đã nêu, không phải lỗi mới của writer:

| Hỏng | Số liệu | Truy về |
|---|---|---|
| Mã case lẫn hai hệ sau khi bổ sung | 11/15 mã là `TC-B2`, `TC-F2`… thay vì `DSCN_n` | LỖI-4 |
| Case mất `section` | 11/15 case có `section` rỗng | LỖI-1 — mô hình không hề nhận `taxonomy_vlxp.md`, nơi định nghĩa cây section |

*(Ghi chú trung thực: bài kiểm còn báo "thiếu nhóm E". Đó là do phạm vi kiểm chỉ xin A/B/F/G —
lỗi của bài kiểm, không phải của sản phẩm.)*

**Chặn đường:** không hoàn tất được một lần sinh đủ 8 nhóm với cấu hình hiện tại. Lô 2 nhóm ném
`ReadTimeout` ở 300 giây; lần sinh 118 (một nhóm) cũng hỏng sau 604 giây khi gateway chậm. Mô hình
đốt ~20.000 token đầu ra cho 5 case — phần lớn là suy luận. Verify hoàn tất được là nhờ **thu hẹp
còn một nhóm mỗi lượt**, đúng như T0-2 đề xuất.

⇒ Bản thân khuôn VLXP — schema, writer, template — **chạy đúng, cả ở một nhóm lẫn nhiều nhóm**.
Bốn thứ chặn nó ra tới người dùng là LỖI-1 → LỖI-4, cộng với cấu hình `groups_per_call = 2`
quá nặng cho model này.

---

## 5. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Trần case (T0-1) làm tụt độ phủ E/F/G — ba nhóm QA hay sót | Viết trần theo **hạn mức mỗi nhóm**, không phải hạn mức tổng; nêu rõ E/F/G không được cắt |
| `max_tokens = 8000` cắt JSON giữa chừng | Chỉ hạ trần cùng lúc với `groups_per_call = 1`; theo dõi `error_class = not_json` vài lần đầu |
| Sửa taxonomy ở `/admin/taxonomy` ảnh hưởng luôn khuôn mặc định | Chấp nhận có ý thức cho tới khi có C1; bản cũ vẫn khôi phục được từ lịch sử phiên bản |
| C2 đổi lược đồ — lược đồ là trục xoay của 4 chỗ | Chỉ đổi **lược đồ gửi đi**, giữ nguyên model Pydantic; chạy `tests/integration/test_providers.py` |
| Đổi model (T0-7) làm đổi chất lượng, không chỉ độ dài | Đo trên cùng một tài liệu, so cả `token_out` lẫn số case dùng được sau khi soát |

---

## 6. Việc cần làm ngay, theo thứ tự

1. Thêm khối "Ngân sách đầu ra" vào `/admin/taxonomy` **(T0-1)**.
2. Hồ sơ OpenCode Go: `Nhóm mỗi lượt = 1`, `Hạn mức token = 8000`, `Chờ = 180` **(T0-2/3/4)**.
3. Sinh lại cùng tài liệu, ghi lại `token_in`, `token_out`, `duration_ms`, số case — làm mốc so sánh.
4. Nếu vẫn dài: cắt bộ ngữ cảnh **(T0-6)**, rồi thử 2–3 model khác **(T0-7)**.
5. Mở việc cho **C9, C10, C1, C7, C8** — năm lỗi thật, không phải tối ưu. C9 và C10 làm trước:
   một validator nhỏ và một lời gọi `renumber()` bị quên, cả hai đều rẻ.
