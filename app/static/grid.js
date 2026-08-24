/* Lưới sửa case — Alpine chỉ giữ trạng thái tạm; mọi thay đổi ghi thẳng về máy chủ.
   Kéo thả viết tay bằng HTML5 drag-and-drop, không kéo thêm thư viện. */

function csrfToken() {
  const el = document.querySelector('meta[name="csrf-token"]');
  return el ? el.content : '';
}

/* Đổi nhóm làm thay đổi độ phủ; sửa mô tả thì không. Chỉ làm mới dải cảnh báo khi cần,
   tránh một request thừa sau mỗi lần rời ô. */
const FIELDS_AFFECTING_COVERAGE = new Set(['group_code']);

/* Gửi giá trị một ô ngay khi rời khỏi ô (SRS FR-6.7 — không dựa vào localStorage) */
async function saveCell(el) {
  const caseId = el.dataset.caseId;
  const field = el.dataset.field;
  const value = el.innerText.trim();
  if (el.dataset.original === value) return;

  el.dataset.dirty = '1';
  try {
    const response = await fetch(`/cases/${caseId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken() },
      body: JSON.stringify({ field, value }),
    });
    if (!response.ok) throw new Error(await response.text());
    el.dataset.original = value;
    delete el.dataset.dirty;
    flashToast('Đã lưu', 'success');
    if (FIELDS_AFFECTING_COVERAGE.has(field)) {
      htmx.trigger('#coverage-warning', 'refresh');
    }
  } catch (err) {
    /* Giữ nguyên nội dung ô đang sửa, không nuốt lỗi (SRS NFR-U4) */
    el.dataset.dirty = '1';
    flashToast('Chưa lưu được — kiểm tra kết nối rồi thử lại', 'danger');
  }
}

function flashToast(message, kind) {
  const host = document.getElementById('toast-host');
  if (!host) return;
  const el = document.createElement('div');
  el.className = `toast align-items-center text-bg-${kind} border-0 show mb-2`;
  el.innerHTML = `<div class="d-flex"><div class="toast-body">${message}</div>
    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>`;
  host.appendChild(el);
  if (kind === 'success') setTimeout(() => el.remove(), 5000);
}

/* --- Kéo thả đổi thứ tự (SRS FR-6.5) ------------------------------------- */

let draggedRow = null;

function bindRow(row) {
  row.setAttribute('draggable', 'true');
  row.addEventListener('dragstart', (e) => {
    draggedRow = row;
    row.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
  });
  row.addEventListener('dragend', () => {
    row.classList.remove('dragging');
    document.querySelectorAll('tr.drop-target').forEach((r) => r.classList.remove('drop-target'));
    draggedRow = null;
  });
  row.addEventListener('dragover', (e) => {
    e.preventDefault();
    if (row !== draggedRow) row.classList.add('drop-target');
  });
  row.addEventListener('dragleave', () => row.classList.remove('drop-target'));
  row.addEventListener('drop', (e) => {
    e.preventDefault();
    row.classList.remove('drop-target');
    if (!draggedRow || row === draggedRow) return;
    const body = row.parentNode;
    const rows = Array.from(body.querySelectorAll('tr.case-row'));
    const from = rows.indexOf(draggedRow);
    const to = rows.indexOf(row);
    body.insertBefore(draggedRow, from < to ? row.nextSibling : row);
    persistOrder();
  });
}

async function persistOrder() {
  const ids = Array.from(document.querySelectorAll('tr.case-row')).map((r) => Number(r.dataset.caseId));
  const generationId = document.getElementById('case-grid').dataset.generationId;
  const response = await fetch(`/generations/${generationId}/reorder`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken() },
    body: JSON.stringify({ ids }),
  });
  if (response.ok) {
    htmx.ajax('GET', `/generations/${generationId}/grid`, { target: '#case-grid', swap: 'outerHTML' });
  } else {
    flashToast('Chưa đổi được thứ tự', 'danger');
  }
}

/* Ô sửa: Enter lưu và xuống dòng dưới, Esc huỷ */
function bindCell(el) {
  el.dataset.original = el.innerText.trim();
  el.addEventListener('blur', () => saveCell(el));
  el.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      el.innerText = el.dataset.original;
      el.blur();
    } else if (e.key === 'Enter' && !e.shiftKey && el.dataset.multiline !== '1') {
      e.preventDefault();
      el.blur();
    }
  });
}

/* Gắn sự kiện đúng MỘT lần cho mỗi phần tử.

   HTMX thay từng mảnh, và một mảnh nhỏ bị thay (ví dụ dải cảnh báo) không làm mới các
   ô xung quanh. Không có cờ này thì mỗi lần thay mảnh lại chồng thêm một listener nữa
   lên cùng một ô — sửa một dòng sẽ gọi API 2, 3, 4… lần. */
function bindOnce(selector, bind) {
  document.querySelectorAll(selector).forEach((el) => {
    if (el.dataset.bound === '1') return;
    el.dataset.bound = '1';
    bind(el);
  });
}

function initGrid() {
  bindOnce('.cell-edit', bindCell);
  bindOnce('tr.case-row', bindRow);
}

document.addEventListener('DOMContentLoaded', initGrid);
/* Quét lại cả trang sau mỗi lần HTMX thay mảnh: với hx-swap="outerHTML" thì phần tử
   trong evt.detail.target đã bị tách khỏi DOM, thu hẹp phạm vi theo nó sẽ bỏ sót hết
   phần tử mới. Cờ data-bound lo việc không gắn trùng. */
document.body.addEventListener('htmx:afterSwap', initGrid);
