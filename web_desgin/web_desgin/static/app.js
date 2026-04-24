// app.js - مصادقة مبسطة + مرضى + QR

const app = (() => {
  async function parseJsonSafe(res) {
    try {
      return await res.json();
    } catch {
      return null;
    }
  }

  async function apiGet(url) {
    const res = await fetch(url);
    const data = await parseJsonSafe(res);
    if (!res.ok) {
      return data || { ok: false, message: 'حدث خطأ' };
    }
    return data || { ok: false, message: 'حدث خطأ' };
  }

  async function apiPost(url, payload) {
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

  async function apiPatch(url, payload) {
    const res = await fetch(url, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload || {})
    });

    const data = await parseJsonSafe(res);
    if (!res.ok) {
      return data || { ok: false, message: 'حدث خطأ' };
    }
    return data || { ok: false, message: 'حدث خطأ' };
  }

  async function apiDelete(url) {
    const res = await fetch(url, { method: 'DELETE' });
    const data = await parseJsonSafe(res);
    if (!res.ok) {
      return data || { ok: false, message: 'حدث خطأ' };
    }
    return data || { ok: false, message: 'حدث خطأ' };
  }

  async function listPatients() {
    const data = await apiGet('/api/patients');
    return data.ok ? (data.patients || []) : [];
  }

  async function savePatient(patient) {
    if (!patient?.name || !patient?.age || !patient?.level || !patient?.guardianPhone) {
      return { ok: false, message: 'يرجى تعبئة الحقول المطلوبة' };
    }
    return await apiPost('/api/patients', patient);
  }

  async function getPatientById(id) {
    if (!id) return null;
    const data = await apiGet(`/api/public/patient?id=${encodeURIComponent(id)}`);
    return data.ok ? (data.patient || null) : null;
  }

  async function getSelectedPatientOrFirst() {
    const data = await apiGet('/api/patients/selected');
    return data.ok ? (data.patient || null) : null;
  }

  async function setSelectedPatient(id) {
    return await apiPost('/api/patients/select', { id });
  }

  async function populatePatientsSelect(selectId) {
    const select = document.getElementById(selectId);
    if (!select) return;

    const patients = await listPatients();
    select.innerHTML = '';

    patients.forEach((p) => {
      const opt = document.createElement('option');
      opt.value = p.id;
      const owner = p.ownerUsername ? ` - ${p.ownerUsername}` : '';
      opt.textContent = `${p.name} (${p.level})${owner}`;
      select.appendChild(opt);
    });

    const selected = await getSelectedPatientOrFirst();
    if (selected) {
      select.value = selected.id;
    }
  }

  function getPatientLocationLink(p) {
    const lat = p?.location?.lat;
    const lon = p?.location?.lon;
    if (typeof lat !== 'number' || typeof lon !== 'number') return null;
    return `https://maps.google.com/?q=${lat},${lon}`;
  }

  async function updateMyLocation(lat, lon) {
    return await apiPost('/api/patients/location', { lat, lon });
  }

  async function shareLocationForPatient() {
    if (!navigator.geolocation) {
      showPopup('خطأ', 'المتصفح لا يدعم مشاركة الموقع');
      return { ok: false, message: 'المتصفح لا يدعم مشاركة الموقع' };
    }

    return await new Promise((resolve) => {
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const res = await updateMyLocation(pos.coords.latitude, pos.coords.longitude);
          if (res.ok) {
            showPopup('تم', 'تم تحديث موقع المريض بنجاح.');
          } else {
            showPopup('تنبيه', res.message || 'تعذر تحديث موقع المريض.');
          }
          resolve(res);
        },
        () => {
          showPopup('تنبيه', 'تعذر الحصول على موقعك الحالي');
          resolve({ ok: false, message: 'تعذر الحصول على موقعك الحالي' });
        },
        { enableHighAccuracy: true, maximumAge: 0, timeout: 15000 }
      );
    });
  }

  function buildEmergencyUrl(patientId) {
    const url = new URL('/emergency.html', window.location.origin);
    url.searchParams.set('id', patientId);
    return url.toString();
  }

  function fillSmsTemplate(p) {
    const box = document.getElementById('smsText');
    if (!box) return;

    const link = getPatientLocationLink(p) || 'لا يوجد موقع محفوظ';

    box.value = `تم العثور على المريض:\nالاسم: ${p?.name || ''}\nالحالة: ${p?.level || ''}\nالموقع:\n${link}`;
  }

  async function renderWelcome() {
    const el = document.getElementById('welcomeText');
    if (!el || typeof auth === 'undefined') return;

    const user = await auth.getCurrentUser();
    el.textContent = user ? `مرحباً ${user}` : 'لم يتم تسجيل الدخول';
  }

  async function adminListAccounts() {
    return await apiGet('/api/admin/accounts');
  }

  async function adminCreateAccount(payload) {
    return await apiPost('/api/admin/accounts', payload);
  }

  async function adminUpdateAccount(userId, payload) {
    return await apiPatch(`/api/admin/accounts/${encodeURIComponent(userId)}`, payload);
  }

  async function adminChangePassword(userId, password) {
    return await apiPost(`/api/admin/accounts/${encodeURIComponent(userId)}/password`, { password });
  }

  async function adminDeleteAccount(userId) {
    return await apiDelete(`/api/admin/accounts/${encodeURIComponent(userId)}`);
  }

  return {
    savePatient,
    getPatientById,
    getSelectedPatientOrFirst,
    setSelectedPatient,
    populatePatientsSelect,
    updateMyLocation,
    shareLocationForPatient,
    getPatientLocationLink,
    buildEmergencyUrl,
    fillSmsTemplate,
    renderWelcome,
    adminListAccounts,
    adminCreateAccount,
    adminUpdateAccount,
    adminChangePassword,
    adminDeleteAccount
  };
})();

function ensureIconStyles() {
  if (document.getElementById('icon-font-fa')) return;
  const link = document.createElement('link');
  link.id = 'icon-font-fa';
  link.rel = 'stylesheet';
  link.href = 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/css/all.min.css';
  document.head.appendChild(link);
}

function injectSocialFooter() {
  if (document.querySelector('.site-footer')) return;
  if (window.location.pathname.endsWith('/emergency.html')) return;
  if (window.location.pathname.endsWith('/contact.html')) return;

  const footer = document.createElement('footer');
  footer.className = 'site-footer';
  footer.innerHTML = `
    <div class="footer-inner">
      <div class="footer-text">تابع منصة معك عبر وسائل التواصل</div>
      <div class="social-links">
        <a href="https://x.com" target="_blank" rel="noopener noreferrer" aria-label="X"><i class="fa-brands fa-x-twitter"></i></a>
        <a href="https://instagram.com" target="_blank" rel="noopener noreferrer" aria-label="Instagram"><i class="fa-brands fa-instagram"></i></a>
        <a href="https://youtube.com" target="_blank" rel="noopener noreferrer" aria-label="YouTube"><i class="fa-brands fa-youtube"></i></a>
        <a href="https://wa.me/966500000000" target="_blank" rel="noopener noreferrer" aria-label="WhatsApp"><i class="fa-brands fa-whatsapp"></i></a>
      </div>
    </div>
  `;
  document.body.appendChild(footer);
}

function initInteractiveBackground() {
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  if (document.getElementById('bgCanvas')) return;

  const canvas = document.createElement('canvas');
  canvas.id = 'bgCanvas';
  canvas.className = 'background-canvas';
  document.body.prepend(canvas);

  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const mouse = { x: 0, y: 0, active: false };
  let w = window.innerWidth;
  let h = window.innerHeight;
  let dpr = Math.max(1, window.devicePixelRatio || 1);
  const startTime = performance.now();
  const spacing = 14;

  function resize() {
    w = window.innerWidth;
    h = window.innerHeight;
    dpr = Math.max(1, window.devicePixelRatio || 1);
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    canvas.style.width = `${w}px`;
    canvas.style.height = `${h}px`;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function drawStrand(points, color, width) {
    if (points.length < 2) return;
    ctx.beginPath();
    ctx.moveTo(points[0].x, points[0].y);
    for (let i = 1; i < points.length; i += 1) {
      const prev = points[i - 1];
      const curr = points[i];
      const cx = (prev.x + curr.x) * 0.5;
      const cy = (prev.y + curr.y) * 0.5;
      ctx.quadraticCurveTo(prev.x, prev.y, cx, cy);
    }
    const last = points[points.length - 1];
    ctx.lineTo(last.x, last.y);
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.stroke();
  }

  function step(timeMs) {
    const t = timeMs * 0.001;
    ctx.clearRect(0, 0, w, h);
    const fadeIn = Math.min(1, (timeMs - startTime) / 2000);

    const centerXBase = Math.max(80, Math.min(230, w * 0.15));
    const centerX = centerXBase + (mouse.active ? ((mouse.x - w * 0.5) / w) * 8 : 0);
    const centerY = h * 0.5 + (mouse.active ? ((mouse.y - h * 0.5) / h) * 10 : 0);
    const helixHeight = Math.max(240, Math.min(420, h * 0.55));
    const startY = centerY - helixHeight / 2;
    const endY = centerY + helixHeight / 2;
    const amplitude = 15;
    const radiusBase = 7;

    const strandA = [];
    const strandB = [];

    for (let y = startY; y <= endY; y += spacing) {
      const p = (y - startY) * 0.06 + t * 0.42;
      const wave = Math.sin(p);
      const depth = (Math.cos(p) + 1) * 0.5;
      const radius = radiusBase + Math.sin(p + Math.PI / 2) * 2.1;
      const xc = centerX + wave * amplitude;
      const x1 = xc - radius;
      const x2 = xc + radius;

      strandA.push({ x: x1, y });
      strandB.push({ x: x2, y });

      ctx.beginPath();
      ctx.moveTo(x1, y);
      ctx.lineTo(x2, y);
      ctx.strokeStyle = `rgba(11,108,184,${(0.14 + depth * 0.28) * fadeIn})`;
      ctx.lineWidth = 0.9;
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(x1, y, 0.9 + depth * 1.1, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(15,130,201,${(0.28 + depth * 0.52) * fadeIn})`;
      ctx.fill();

      ctx.beginPath();
      ctx.arc(x2, y, 0.9 + (1 - depth) * 1.1, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(17,185,129,${(0.28 + (1 - depth) * 0.50) * fadeIn})`;
      ctx.fill();
    }

    ctx.shadowColor = 'rgba(11,108,184,.30)';
    ctx.shadowBlur = 7;
    drawStrand(strandA, `rgba(15,130,201,${0.46 * fadeIn})`, 1.35);
    drawStrand(strandB, `rgba(17,185,129,${0.46 * fadeIn})`, 1.35);
    ctx.shadowBlur = 0;

    requestAnimationFrame(step);
  }

  function setMouse(x, y) {
    mouse.x = x;
    mouse.y = y;
    mouse.active = true;
  }

  resize();
  requestAnimationFrame(step);

  window.addEventListener('resize', resize);
  window.addEventListener('mousemove', (e) => {
    setMouse(e.clientX, e.clientY);
  }, { passive: true });
  window.addEventListener('touchmove', (e) => {
    if (!e.touches || !e.touches[0]) return;
    setMouse(e.touches[0].clientX, e.touches[0].clientY);
  }, { passive: true });
  window.addEventListener('mouseleave', () => {
    mouse.active = false;
  });
  window.addEventListener('touchend', () => {
    mouse.active = false;
  });
}

document.addEventListener('DOMContentLoaded', () => {
  ensureIconStyles();
  initInteractiveBackground();
  injectSocialFooter();

  const navToggle = document.getElementById('navToggle');
  const nav = document.querySelector('header .nav-links');
  if (navToggle && nav) {
    navToggle.addEventListener('click', () => nav.classList.toggle('open'));
    nav.querySelectorAll('a').forEach((a) => a.addEventListener('click', () => nav.classList.remove('open')));
    document.addEventListener('click', (e) => {
      if (!nav.contains(e.target) && !navToggle.contains(e.target)) nav.classList.remove('open');
    });
  }

  const profileMenu = document.querySelector('.profile-menu');
  const profileBtn = document.querySelector('.profile-btn');
  if (profileMenu && profileBtn) {
    profileBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const isOpen = profileMenu.classList.toggle('open');
      profileBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
    });

    document.addEventListener('click', (e) => {
      if (!profileMenu.contains(e.target)) {
        profileMenu.classList.remove('open');
        profileBtn.setAttribute('aria-expanded', 'false');
      }
    });
  }

  if (document.getElementById('welcomeText') && typeof app !== 'undefined') {
    app.renderWelcome();
  }

  const header = document.querySelector('.header');
  if (header) {
    const onScroll = () => {
      header.classList.toggle('scrolled', window.scrollY > 8);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  const revealTargets = document.querySelectorAll('.card, .tile, .action-btn, .popup-box, .qr-wrap, .form-grid, .alert, .grid-cards, .page > section, .page > div');
  revealTargets.forEach((el) => el.classList.add('reveal'));

  const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (prefersReduced || !('IntersectionObserver' in window)) {
    revealTargets.forEach((el) => el.classList.add('is-visible'));
  } else {
    const observer = new IntersectionObserver((entries, obs) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          obs.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12 });

    revealTargets.forEach((el) => observer.observe(el));
  }
});

function showPopup(title, text) {
  const p = document.getElementById('popup');
  if (!p) {
    alert(`${title}\n${text}`);
    return;
  }
  document.getElementById('popupTitle').innerText = title;
  document.getElementById('popupText').innerText = text;
  p.style.display = 'flex';
}

function closePopup() {
  const p = document.getElementById('popup');
  if (p) p.style.display = 'none';
}


