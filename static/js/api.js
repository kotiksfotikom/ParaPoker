// ---------- Токени ----------
function setTokens(access, refresh) {
  localStorage.setItem('access', access);
  localStorage.setItem('refresh', refresh);
}

function clearTokens() {
  localStorage.removeItem('access');
  localStorage.removeItem('refresh');
}

function logout() {
  clearTokens();
  window.location.href = '/login/';
}

// ---------- Запити до API ----------
// Додає Authorization: Bearer <access>; при 401 (токен прострочений) веде на /login/
async function authFetch(url, options = {}) {
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  const token = localStorage.getItem('access');
  if (token) {
    headers['Authorization'] = 'Bearer ' + token;
  }
  const response = await fetch(url, { ...options, headers });
  if (response.status === 401) {
    clearTokens();
    window.location.href = '/login/';
  }
  return response;
}

// Те саме, але одразу повертає { ok, status, data }
async function api(url, options = {}) {
  const response = await authFetch(url, options);
  let data = null;
  try {
    data = await response.json();
  } catch (e) {
    data = null;
  }
  return { ok: response.ok, status: response.status, data: data };
}

function post(url, body) {
  return api(url, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) });
}

function patch(url, body) {
  return api(url, { method: 'PATCH', body: JSON.stringify(body) });
}

// ---------- Допоміжні функції ----------
// Захист від XSS: усе, що прийшло від користувачів, показуємо через esc()
function esc(value) {
  return String(value === null || value === undefined ? '' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// Перетворює відповідь DRF із помилками на один рядок
function errorText(data) {
  if (!data) return 'Помилка запиту.';
  if (typeof data === 'string') return data;
  if (data.detail) return String(data.detail);
  const parts = [];
  for (const field in data) {
    const value = Array.isArray(data[field]) ? data[field].join(', ') : data[field];
    parts.push(field + ': ' + value);
  }
  return parts.join('; ') || 'Помилка запиту.';
}

function toast(message, type = 'ok') {
  const box = document.createElement('div');
  box.textContent = message;
  box.className =
    'fixed top-20 right-4 z-50 max-w-sm rounded-xl px-4 py-3 font-medium shadow-lg border-2 ' +
    (type === 'ok'
      ? 'bg-mint text-ultra border-ultra'
      : 'bg-red-100 text-red-800 border-red-400');
  document.body.appendChild(box);
  setTimeout(() => box.remove(), 3500);
}

function formatDate(iso) {
  return iso ? new Date(iso).toLocaleString('uk-UA') : '';
}

// ---------- Косметика: effect_code товару -> стиль ----------
const FRAME_STYLES = {
  wooden_frame: 'border-color:#8B5A2B;box-shadow:0 0 8px #8B5A2Baa',
  bronze_frame: 'border-color:#CD7F32;box-shadow:0 0 10px #CD7F32aa',
  silver_frame: 'border-color:#C0C0C0;box-shadow:0 0 10px #C0C0C0cc',
  gold_frame: 'border-color:#E6B800;box-shadow:0 0 12px #E6B800cc',
};

const NAME_STYLES = {
  red_name: 'color:#E5383B',
  blue_name: 'color:#2563EB',
  green_name: 'color:#16A34A',
  gold_name: 'color:#C99700',
  rainbow_name:
    'background:linear-gradient(90deg,#E5383B,#F59E0B,#16A34A,#2563EB,#7C3AED);' +
    '-webkit-background-clip:text;background-clip:text;color:transparent',
};

// Нікнейм гравця з його рамкою, кольором і титулом
function renderUser(user) {
  if (!user) return '';
  const frame = user.frame
    ? FRAME_STYLES[user.frame.effect_code] || 'border-color:#A09BE7'
    : 'border-color:transparent';
  const nameStyle = user.name_color
    ? NAME_STYLES[user.name_color.effect_code] || 'color:#5F00BA'
    : 'color:#1f1235';
  const title = user.title
    ? '<span class="rounded-full bg-cream px-2 py-0.5 text-xs font-bold text-ultra">' +
      esc(user.title.name) +
      '</span>'
    : '';
  return (
    '<span class="inline-flex flex-wrap items-center gap-2">' +
    '<span class="inline-flex items-center rounded-full border-2 px-3 py-0.5 font-semibold" style="' +
    frame + ';' + nameStyle + '">' + esc(user.username) + '</span>' + title + '</span>'
  );
}

// ---------- Шапка сайту ----------
function fillHeader(me) {
  const box = document.getElementById('user-box');
  if (box) {
    box.innerHTML =
      '<span class="font-bold text-ultra">🪙 ' + esc(me.balance) + '</span>' +
      renderUser(me) +
      '<button onclick="logout()" class="btn btn-ghost text-sm">Вийти</button>';
  }
  const modLink = document.getElementById('nav-mod');
  if (modLink) {
    modLink.classList.toggle('hidden', !me.is_moderator);
  }
  const banner = document.getElementById('ban-banner');
  if (banner) {
    if (me.is_banned && me.ban) {
      const until = me.ban.expires_at ? 'до ' + formatDate(me.ban.expires_at) : 'назавжди';
      banner.textContent = 'Ваш акаунт заблоковано ' + until + '. Причина: ' + me.ban.reason;
      banner.classList.remove('hidden');
    } else {
      banner.classList.add('hidden');
    }
  }
}

function fillGuestHeader() {
  const box = document.getElementById('user-box');
  if (box) {
    box.innerHTML = '<a href="/login/" class="btn btn-primary text-sm">Увійти</a>';
  }
  document.querySelectorAll('[data-auth-only]').forEach((link) => link.classList.add('hidden'));
}

function highlightNav() {
  document.querySelectorAll('[data-nav]').forEach((link) => {
    if (link.getAttribute('href') === window.location.pathname) {
      link.classList.add('bg-cream', 'text-ultra');
    }
  });
}

// Оновити дані поточного гравця (наприклад, після покупки)
async function refreshMe() {
  const r = await api('/api/users/me/');
  if (r.ok) {
    window.me = r.data;
    fillHeader(r.data);
  }
  return window.me;
}

// Викликається на кожній сторінці. <body data-auth="required|optional|none">
async function initPage() {
  highlightNav();
  const mode = document.body.dataset.auth;
  if (mode === 'none') return null;

  if (!localStorage.getItem('access')) {
    if (mode === 'required') {
      window.location.href = '/login/';
    } else {
      fillGuestHeader();
    }
    return null;
  }

  const r = await api('/api/users/me/');
  if (!r.ok) return null;
  window.me = r.data;
  fillHeader(r.data);
  return r.data;
}
