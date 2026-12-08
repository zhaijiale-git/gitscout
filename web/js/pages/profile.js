/* 兴趣画像编辑页 */
register('profile', async (api, el) => {
  el.innerHTML = `<div class="mb-6"><h1>兴趣画像</h1><p class="page-subtitle">Markdown 格式 — 决定推荐打分和对话风格，保存后即时生效</p></div><div id="profile-container"><div class="skeleton h-64 rounded-xl"></div></div>`;
  try {
    const data = await api.getProfile(); const content = data.content || '';
    document.getElementById('profile-container').innerHTML = `<div class="card"><textarea id="profile-editor" class="input textarea">${escHtml(content)}</textarea><div class="flex justify-between items-center mt-4"><span id="profile-status" class="text-xs text-dim"></span><div class="flex gap-3"><button id="btn-reload" class="btn btn-ghost btn-sm">重新加载</button><button id="btn-save" class="btn btn-primary">保存画像</button></div></div></div>`;
    document.getElementById('btn-save').addEventListener('click', async () => { try { await api.updateProfile(document.getElementById('profile-editor').value); setStatus('已保存，Agent 已重建', 'text-cyan'); } catch(e) { setStatus('失败: ' + e.message, 'text-red'); } });
    document.getElementById('btn-reload').addEventListener('click', async () => { const d = await api.getProfile(); document.getElementById('profile-editor').value = d.content || ''; });
    function setStatus(msg, cls) { const s = document.getElementById('profile-status'); s.textContent = msg; s.className = 'text-xs ' + cls; }
  } catch (e) { document.getElementById('profile-container').innerHTML = errBox(e.message); }
});
