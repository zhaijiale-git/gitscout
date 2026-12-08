/* ============================================================
   工具函数 — toast、格式化等
   ============================================================ */
function toast(msg, ok = true) {
  const el = document.createElement('div');
  el.className = 'toast ' + (ok ? 'toast-ok' : 'toast-err');
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => { el.remove(); }, 3000);
}

function renderSkeleton() {
  return `<div class="animate-pulse space-y-4">
    ${'<div class="skeleton h-12 rounded-xl"></div>'.repeat(3)}
  </div>`;
}

function errBox(msg) {
  return `<div class="card border-red-800 bg-red-900/20 text-red-400 text-center py-12">
    <div class="text-3xl mb-3">⚠️</div><div>${msg}</div>
  </div>`;
}

function escHtml(s) {
  const d = document.createElement('div');
  d.textContent = s;
  return d.innerHTML;
}

function escAttr(s) {
  return s.replace(/"/g, '&quot;').replace(/</g, '&lt;');
}
