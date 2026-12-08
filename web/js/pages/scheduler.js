/* 调度器页 */
register('scheduler', async (api, el) => {
  el.innerHTML = `<div class="page-header"><div><h1>调度器</h1></div><button id="btn-refresh-sched" class="btn btn-ghost btn-sm">刷新</button></div><div id="sched-container"><div class="skeleton h-64 rounded-xl"></div></div>`;
  const render = async () => {
    const c = document.getElementById('sched-container'); if (!c) return;
    try {
      const data = await api.scheduler();
      c.innerHTML = `<div class="grid-2 gap-6">
        <div class="card"><h2 style="font-family:var(--font-display);font-size:0.8rem;font-weight:600;color:#fff;letter-spacing:0.06em;text-transform:uppercase;margin-bottom:1rem;">定时任务</h2>
          ${(data.jobs||[]).map(j => `<div style="display:flex;justify-content:space-between;align-items:center;padding:0.75rem 0;border-top:1px solid var(--border);"><div><div style="font-size:0.78rem;font-weight:500;color:#fff;font-family:var(--font-mono);">${j.id}</div><div class="text-xs text-dim mt-1">触发器: ${j.trigger}</div></div><div style="text-align:right;"><div class="text-xs text-faint">下次执行</div><div class="text-sm ${j.next_run?'text-cyan':'text-faint'}" style="font-family:var(--font-mono);">${j.next_run?new Date(j.next_run).toLocaleString('zh-CN'):'未知'}</div></div></div>`).join('') || '<div class="text-dim text-center" style="padding:2rem;">无任务</div>'}</div>
        <div class="card"><h2 style="font-family:var(--font-display);font-size:0.8rem;font-weight:600;color:#fff;letter-spacing:0.06em;text-transform:uppercase;margin-bottom:1rem;">手动触发</h2><p class="text-dim text-sm mb-4">立即执行一次日报（异步执行，查看事件日志确认结果）</p><button id="btn-trigger" class="btn btn-primary">立即触发日报</button><div id="trigger-result" class="mt-3 text-sm"></div></div></div>`;
      document.getElementById('btn-trigger').addEventListener('click', async () => { const btn=document.getElementById('btn-trigger'),r=document.getElementById('trigger-result'); btn.disabled=true;btn.textContent='执行中...'; try{const d=await api.triggerReport();r.innerHTML=`<span class="text-cyan">${d.message}</span>`;}catch(e){r.innerHTML=`<span class="text-red">失败: ${e.message}</span>`;} finally{btn.disabled=false;btn.textContent='立即触发日报';} });
    } catch (e) { c.innerHTML = errBox(e.message); }
  };
  document.getElementById('btn-refresh-sched').addEventListener('click', render); render(); setInterval(render, 60000);
});
