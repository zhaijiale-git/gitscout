/* ============================================================
   API 客户端 — 所有请求从这里走
   ============================================================ */
class GitscoutAPI {
  constructor(base = '') {
    this.base = base;
  }

  async _fetch(path, opts = {}) {
    const url = this.base + `/api${path}`;
    const res = await fetch(url, {
      headers: { 'Content-Type': 'application/json', ...opts.headers },
      ...opts,
      credentials: 'same-origin',
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(`API ${res.status}: ${err}`);
    }
    return res.json();
  }

  // 总览
  overview() { return this._fetch('/overview'); }
  system() { return this._fetch('/system'); }
  health() { return fetch(this.base + '/health').then(r => r.json()).catch(() => ({status:'error'})); }

  // 事件
  events(params = {}) {
    const clean = {};
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== '' && v !== false) clean[k] = v;
    }
    const q = new URLSearchParams(clean).toString();
    return this._fetch('/events' + (q ? '?' + q : ''));
  }
  eventStats(hours = 24) { return this._fetch(`/events/stats?hours=${hours}`); }

  // 推荐
  recommendations(limit = 200, offset = 0) {
    return this._fetch(`/recommendations?limit=${limit}&offset=${offset}`);
  }

  // 反馈
  feedback(limit = 200, offset = 0) {
    return this._fetch(`/feedback?limit=${limit}&offset=${offset}`);
  }

  // 偏好
  preferences() { return this._fetch('/preferences'); }
  createPreference(content, kind = 'general') {
    return this._fetch('/preferences', { method: 'POST', body: JSON.stringify({content, kind}) });
  }
  updatePreference(id, content) {
    return this._fetch(`/preferences/${id}`, { method: 'PUT', body: JSON.stringify({content}) });
  }
  deletePreference(id) {
    return this._fetch(`/preferences/${id}`, { method: 'DELETE' });
  }

  // 画像
  getProfile() { return this._fetch('/profile'); }
  updateProfile(content) {
    return this._fetch('/profile', { method: 'PUT', body: JSON.stringify({content}) });
  }

  // 调度器
  scheduler() { return this._fetch('/scheduler'); }
  triggerReport() { return this._fetch('/scheduler/trigger', { method: 'POST' }); }
}
