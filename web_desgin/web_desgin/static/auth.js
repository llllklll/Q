// auth.js - إدارة تسجيل الدخول عبر الخادم

const auth = (() => {
  async function parseJsonSafe(res) {
    try {
      return await res.json();
    } catch {
      return null;
    }
  }

  async function postJson(url, payload) {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload || {})
    });

    const data = await parseJsonSafe(res);
    if (!res.ok) {
      return data || { ok: false, message: 'حدث خطأ' };
    }
    return data || { ok: false, message: 'حدث خطأ' };
  }

  async function getSession() {
    const res = await fetch('/api/session');
    const data = await parseJsonSafe(res);
    if (!data || !data.authenticated) {
      return { authenticated: false, username: null, role: null, isAdmin: false };
    }
    return {
      authenticated: true,
      username: data.username || null,
      role: data.role || 'patient',
      isAdmin: !!data.isAdmin
    };
  }

  async function getCurrentUser() {
    const session = await getSession();
    return session.authenticated ? session.username : null;
  }

  async function register(username, password, confirm) {
    if (!username || !password) {
      return { ok: false, message: 'اكمل جميع الحقول' };
    }
    if (password !== confirm) {
      return { ok: false, message: 'كلمتا المرور غير متطابقتين' };
    }
    return await postJson('/api/register', { username, password, confirm });
  }

  async function login(username, password) {
    if (!username || !password) {
      return { ok: false, message: 'اكمل جميع الحقول' };
    }
    return await postJson('/api/login', { username, password });
  }

  async function logout() {
    await postJson('/api/logout', {});
  }

  return {
    register,
    login,
    getSession,
    getCurrentUser,
    logout
  };
})();
