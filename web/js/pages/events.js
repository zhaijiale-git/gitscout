/* 事件日志页 */
register('events', async (api, el) => {
  let filter = { level: '', category: '', onlyFailed: false };
  el.innerHTML = eventsShell();
  const render = async () => {
    const c = document.getElementById('events-container');
    if (!c) return;
    c.innerHTML = '<div class="skeleton h-64 rounded-xl"></div>';
    try {
      const rows = await api.events({ level: filter.level || undefined, category: filter.category || undefined, only_failed: filter.onlyFailed || undefined, limit: 200 });
      if (!rows.length) { c.innerHTML = '<div class="text-center text-faint" style="padding:3rem;">暂无事件记录</div>'; return; }
      c.innerHTML = `<div class="table-wrap"><table class="data-table">
        <thead><tr><th style="width:10rem;">时间</th><th>级别</th><th>分类</th><th>事件</th><th>消息</th><th style="width:5rem;">耗时</th><th style="width:5rem;">状态</th></tr></thead>
        <tbody>${rows.map(r => `<tr class="cursor-pointer" onclick="this.nextElementSibling.classList.toggle('hidden')">
          <td class="text-faint">${r.ts || ''}</td><td>${levelBadge(r.level)}</td>
          <td><span class="badge badge-info">${r.category}</span></td>
          <td class="truncate max-w-200">${r.event}</td>
          <td class="truncate max-w-300 text-dim">${r.message || '—'}</td>
          <td class="text-faint">${r.duration_ms ? r.duration_ms + 'ms' : '—'}</td>
          <td>${r.ok ? '<span class="badge badge-ok">成功</span>' : '<span class="badge badge-err">失败</span>'}</td>
        </tr><tr class="hidden details-row"><td colspan="7"><details open><summary style="font-size:0.65rem;color:var(--text-faint);cursor:pointer;text-transform:uppercase;letter-spacing:0.08em;">详情</summary><pre>${r.payload ? JSON.stringify(JSON.parse(r.payload), null, 2) : '—'}</pre></details></td></tr>`).join('')}</tbody></table></div>`;
    } catch (e) { c.innerHTML = errBox('加载失败: ' + e.message); }
  };
  setTimeout(() => {
    ['filter-level','filter-category'].forEach(id => document.getElementById(id)?.addEventListener('change', e => { filter[e.target.dataset.key] = e.target.value; render(); }));
    document.getElementById('filter-failed')?.addEventListener('change', e => { filter.onlyFailed = e.target.checked; render(); });
    document.getElementById('btn-refresh')?.addEventListener('click', render);
    render(); setInterval(render, 30000);
  }, 100);
});
function levelBadge(lvl) { const m = { ERROR: 'badge-err', WARNING: 'badge-warn', TOOL_CALL: 'badge-tool' }; return `<span class="badge ${m[lvl] || 'badge-ok'}">${lvl}</span>`; }
function eventsShell() {
  return `<div class="mb-6 flex items-center justify-between"><div><h1>事件日志</h1><p class="page-subtitle">工具调用 · 错误 · 关键动作（30秒自动刷新）</p></div><button id="btn-refresh" class="btn btn-ghost btn-sm">刷新</button></div>
  <div class="filter-bar">
    <div class="filter-item"><span class="label">级别</span><select id="filter-level" class="input" data-key="level"><option value="">全部</option><option>INFO</option><option>WARNING</option><option>ERROR</option><option>TOOL_CALL</option></select></div>
    <div class="filter-item"><span class="label">分类</span><select id="filter-category" class="input" data-key="category"><option value="">全部</option><option>tool</option><option>agent</option><option>report</option><option>feishu</option><option>scheduler</option><option>system</option></select></div>
    <div class="filter-item" style="justify-content:flex-end;"><label class="flex items-center gap-2 cursor-pointer"><input type="checkbox" id="filter-failed"><span class="label" style="margin-bottom:0;">只看失败</span></label></div></div>
  <div id="events-container"></div>`;
}
