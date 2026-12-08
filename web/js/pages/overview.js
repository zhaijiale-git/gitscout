/* 总览页 — 系统状态面板 */
register('overview', async (api, el) => {
  el.innerHTML = `<div class="space-y-6">${skeletonHtml()}</div>`;
  try {
    const [ov, sys] = await Promise.allSettled([api.overview(), api.system()]);
    const d = ov.status === 'fulfilled' ? ov.value : null;
    const s = sys.status === 'fulfilled' ? sys.value : null;
    if (!d) { el.innerHTML = errBox('连接失败 — 后端服务不可达'); return; }

    const stats = d.stats_24h || {};
    const dist = Object.entries(stats.by_category || {});

    el.innerHTML = `<div class="mb-6 stagger-1 animate-once animate-slide-up">
        <h1>系统总览</h1>
        <p class="page-subtitle">刷新 ${new Date().toLocaleTimeString('zh-CN')} · 运行时间 ${(d.server_uptime||'').substring(11,19) || '--'}</p></div>
      <div class="grid-4 mb-8 stagger-2 animate-once animate-slide-up">
        ${statCard('模型', d.provider || '?', '', 'rgba(0,229,255,0.1)')}
        ${statCard('飞书', d.feishu.connected ? '在线' : '离线', d.feishu.app_id || '', d.feishu.connected ? 'rgba(0,230,118,0.1)' : 'rgba(255,145,0,0.1)')}
        ${statCard('24h事件', stats.total_events || 0, `失败 ${stats.total_failed || 0}`, 'rgba(0,229,255,0.08)')}
        ${statCard('推送时间', d.push_time || '09:00', `每日 Top${d.top_n || 5}`, 'rgba(255,145,0,0.08)')}
      </div>
      ${s ? `<div class="grid-4 mb-8 stagger-3 animate-once animate-slide-up">
        ${statCard('CPU', s.cpu_percent + '%', '', 'rgba(0,0,0,0.2)')}
        ${statCard('已用内存', s.memory_used_mb + ' MB', s.memory_percent + '% / 共' + s.memory_total_mb + ' MB', 'rgba(0,0,0,0.2)')}
        ${statCard('磁盘已用', s.disk_used_gb + ' GB', s.disk_percent + '% / 共' + s.disk_total_gb + ' GB', 'rgba(0,0,0,0.2)')}
        ${statCard('运行时间', (d.server_uptime||'').substring(11,19) || '--', '', 'rgba(0,0,0,0.2)')}
      </div>` : ''}
      <div class="card mb-8 stagger-4 animate-once animate-slide-up">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:1rem;">
          <h2 style="font-family:var(--font-display);font-size:0.85rem;font-weight:600;color:#fff;letter-spacing:0.06em;text-transform:uppercase;">24小时事件分布</h2></div>
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>分类</th><th>总数</th><th>失败</th><th>成功率</th><th>按级别</th></tr></thead>
          <tbody>${dist.length ? dist.map(([cat, d]) => {
            const rate = d.total > 0 ? ((1 - d.failures / d.total) * 100).toFixed(1) : 100;
            const cls = rate >= 99 ? 'text-green' : rate >= 90 ? 'text-amber' : 'text-red';
            return `<tr><td><span class="badge badge-info">${cat}</span></td><td>${d.total}</td><td>${d.failures}</td><td class="${cls} font-medium">${rate}%</td><td>${Object.entries(d.by_level || {}).map(([lvl, cnt]) => `<span class="badge ${lvl === 'ERROR' ? 'badge-err' : lvl === 'WARNING' ? 'badge-warn' : 'badge-ok'} mr-1">${lvl}:${cnt}</span>`).join('')}</td></tr>`;
          }).join('') : '<tr><td colspan="5" class="text-center text-faint" style="padding:2rem;">最近24小时无事件</td></tr>'}</tbody></table></div></div>`;
  } catch (e) { el.innerHTML = errBox('加载失败: ' + e.message); }
});

function statCard(label, value, sub, bgColor) {
  return `<div class="stat-card"><div class="stat-icon" style="background:${bgColor || 'rgba(0,229,255,0.06)'};color:var(--cyan);">${label.substring(0,1)}</div><div><div class="stat-value">${value}</div><div class="stat-label">${label}</div>${sub ? `<div class="stat-sub">${sub}</div>` : ''}</div></div>`;
}
function skeletonHtml() { return '<div class="grid-4 mb-8">'+Array(4).fill('<div class="skeleton h-24 rounded-xl"></div>').join('')+'</div><div class="skeleton h-64 rounded-xl"></div>'; }
