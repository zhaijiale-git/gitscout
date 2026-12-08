/* 偏好记忆页 */
register('preferences', async (api, el) => {
  el.innerHTML = prefShell(); let rows = [];
  const renderList = async () => {
    const c = document.getElementById('prefs-list'); if (!c) return;
    try {
      rows = await api.preferences();
      if (!rows.length) { c.innerHTML = '<div class="text-center text-faint" style="padding:3rem;">暂无偏好记忆<br><span style="font-size:0.65rem;">在飞书上跟机器人说"我喜欢 Rust"就会自动记在这里</span></div>'; return; }
      c.innerHTML = rows.map(r => `<div class="card group" style="margin-bottom:0.75rem;"><div class="flex items-start justify-between"><div class="flex-1"><div class="flex items-center gap-2 mb-2"><span class="badge ${r.kind==='like'?'badge-ok':r.kind==='dislike'?'badge-err':'badge-info'}">${r.kind}</span><span class="text-xs text-faint">${r.created_at}</span></div><p id="pref-c-${r.id}" style="color:var(--text);font-size:0.82rem;">${escHtml(r.content)}</p></div><div class="flex gap-2" style="opacity:0;transition:opacity var(--transition);margin-left:1rem;"><button class="btn btn-ghost btn-sm" onclick="window._editPref(${r.id})">编辑</button><button class="btn btn-ghost btn-sm text-red" onclick="window._delPref(${r.id})">删除</button></div></div></div>`).join('');
      document.querySelectorAll('#prefs-list .card').forEach(card => { card.addEventListener('mouseenter', () => { card.querySelector('.flex.items-start > div:last-child').style.opacity = '1'; }); card.addEventListener('mouseleave', () => { card.querySelector('.flex.items-start > div:last-child').style.opacity = '0'; }); });
    } catch (e) { c.innerHTML = errBox(e.message); }
  };
  window._delPref = async id => { if (!confirm('确认删除这条偏好？')) return; try { await api.deletePreference(id); toast('已删除'); renderList(); } catch(e) { toast(e.message, false); } };
  window._editPref = id => { const el = document.getElementById(`pref-c-${id}`); if (!el) return; const old = rows.find(r => r.id === id); el.innerHTML = `<div class="flex gap-2"><input id="ei-${id}" class="input flex-1" value="${escAttr(old?.content||'')}"><button class="btn btn-primary btn-sm" onclick="window._savePref(${id})">保存</button><button class="btn btn-ghost btn-sm" onclick="renderList()">取消</button></div>`; };
  window._savePref = async id => { const inp = document.getElementById(`ei-${id}`); if (!inp) return; try { await api.updatePreference(id, inp.value); toast('已保存'); renderList(); } catch(e) { toast(e.message, false); } };
  document.getElementById('btn-add-pref')?.addEventListener('click', async () => { const c = prompt('偏好内容（如"喜欢 Rust 后端"）:'); if (!c) return; const k = prompt('分类 (like/dislike/interest/fact/general):', 'general') || 'general'; try { await api.createPreference(c, k); toast('已添加'); renderList(); } catch(e) { toast(e.message, false); } });
  renderList();
});
function prefShell() { return `<div class="page-header"><div><h1>偏好记忆</h1><p class="page-subtitle">Agent 通过对话自动记住的用户偏好</p></div><button id="btn-add-pref" class="btn btn-primary">添加偏好</button></div><div id="prefs-list"></div>`; }
