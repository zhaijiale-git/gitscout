/* 推荐历史页 */
register('recommendations', async (api, el) => {
  el.innerHTML = `<div class="mb-6"><h1>推荐历史</h1><p class="page-subtitle">所有已推送的仓库记录</p></div><div id="recs-container"><div class="skeleton h-64 rounded-xl"></div></div>`;
  try {
    const rows = await api.recommendations(200);
    const c = document.getElementById('recs-container');
    if (!c) return;
    if (!rows.length) { c.innerHTML = '<div class="text-center text-faint" style="padding:3rem;">尚无推荐记录（日报在每天09:00自动触发）</div>'; return; }
    c.innerHTML = `<div class="table-wrap"><table class="data-table">
      <thead><tr><th>日期</th><th>仓库</th><th>分数</th><th>理由</th><th>记录时间</th></tr></thead>
      <tbody>${rows.map(r => `<tr><td>${r.push_date}</td><td><a href="https://github.com/${r.repo}" target="_blank" class="font-medium">${r.repo}</a></td><td>${scoreBar(r.score)}</td><td class="truncate max-w-300 text-dim">${r.reason || '—'}</td><td class="text-faint text-xs">${r.created_at}</td></tr>`).join('')}</tbody></table></div>`;
  } catch (e) { document.getElementById('recs-container').innerHTML = errBox(e.message); }
});
function scoreBar(s) {
  const pct = Math.round(s * 100);
  const cls = pct >= 80 ? 'high' : pct >= 50 ? 'mid' : 'low';
  return `<div class="flex items-center gap-2"><div class="progress-bar"><div class="fill ${cls}" style="width:${pct}%"></div></div><span class="text-xs text-dim">${pct}%</span></div>`;
}
