(function () {
  'use strict';

  const MARKUP = '<svg viewBox="0 0 200 200" role="img" aria-label="Pip, a small lime mascot made from the Strategy Lab mark">'
    + '<g class="pip-bob">'
    + '<rect class="pip-tile" width="200" height="200" rx="50" fill="#06130F" opacity="0"/>'
    + '<g class="pip-lean"><g class="pip-bars">'
    + '<rect class="pip-body" x="61" y="34" width="78" height="132" rx="39" fill="#a7f04b" transform="rotate(0 100 100)"/>'
    + '<rect class="pip-sprout" x="112" y="4" width="27" height="62" rx="13.5" fill="#12c98b" transform="rotate(-27 125.5 64)"/>'
    + '<rect class="pip-arm" x="39" y="122" width="18" height="36" rx="9" fill="#1ff07c" transform="rotate(40 48 140)"/>'
    + '</g><g class="pip-face" fill="#06130F">'
    + '<rect class="pip-eye pip-eye-l" x="72.8" y="105.8" width="12.4" height="12.4" rx="6.2"/>'
    + '<rect class="pip-eye pip-eye-r" x="114.8" y="105.8" width="12.4" height="12.4" rx="6.2"/>'
    + '<ellipse class="pip-mouth" cx="100" cy="131" rx="5.4" ry="6.8" opacity="0"/>'
    + '</g></g></g></svg>';

  function eyeOrigin(eye) {
    return eye.classList.contains('pip-eye-l') ? '79 112' : '121 112';
  }

  function mount(target) {
    const el = typeof target === 'string' ? document.querySelector(target) : target;
    if (!el) throw new Error('Pip mount target not found: ' + target);
    el.innerHTML = MARKUP;
    const eyes = Array.from(el.querySelectorAll('.pip-eye'));
    return {
      el,
      bob: el.querySelector('.pip-bob'),
      lean: el.querySelector('.pip-lean'),
      eyes,
      leftEye: el.querySelector('.pip-eye-l'),
      rightEye: el.querySelector('.pip-eye-r'),
      mouth: el.querySelector('.pip-mouth'),
      tile: el.querySelector('.pip-tile')
    };
  }

  function rise(tl, p, at, opts) {
    const o = opts || {};
    const from = o.from !== undefined ? o.from : 90;
    const duration = o.duration !== undefined ? o.duration : 0.75;
    tl.fromTo(p.el, { y: from }, { y: 0, duration: duration, ease: 'power3.out' }, at);
  }

  function idle(tl, p, from, to) {
    if (!p || to <= from) return;
    const cycles = Math.floor((to - from) / 2.2);
    for (let i = 0; i < cycles; i++) {
      const t = from + i * 2.2;
      tl.to(p.bob, { y: -4, duration: 1.1, ease: 'sine.inOut' }, t);
      tl.to(p.bob, { y: 0, duration: 1.1, ease: 'sine.inOut' }, t + 1.1);
    }
  }

  function blink(tl, p, at) {
    for (const eye of p.eyes) {
      const origin = eyeOrigin(eye);
      tl.to(eye, { scaleY: 0.18, duration: 0.07, ease: 'none', svgOrigin: origin }, at);
      tl.to(eye, { scaleY: 1, duration: 0.07, ease: 'none', svgOrigin: origin }, at + 0.07);
    }
  }

  function look(tl, p, at, opts) {
    const o = opts || {};
    const dx = o.dx !== undefined ? o.dx : 0;
    const lean = o.lean !== undefined ? o.lean : 0;
    tl.to(p.eyes, { x: dx, duration: 0.35, ease: 'power2.out' }, at);
    tl.to(p.lean, { rotation: lean, duration: 0.55, ease: 'power2.out', svgOrigin: '100 166' }, at + 0.09);
  }

  function hop(tl, p, at, opts) {
    const o = opts || {};
    const arc = o.arc !== undefined ? o.arc : 12;
    const duration = o.duration !== undefined ? o.duration : 0.9;
    if (o.toX !== undefined) tl.to(p.el, { x: o.toX, duration: duration, ease: 'sine.inOut' }, at);
    tl.to(p.el, { y: -arc, duration: duration / 2, ease: 'power2.out' }, at);
    tl.to(p.el, { y: 0, duration: duration / 2, ease: 'power2.in' }, at + duration / 2);
  }

  function duck(tl, p, at, opts) {
    const o = opts || {};
    const by = o.by !== undefined ? o.by : 100;
    const duration = o.duration !== undefined ? o.duration : 0.45;
    tl.to(p.el, { y: by, duration: duration, ease: 'power2.in' }, at);
  }

  function react(tl, p, at, opts) {
    const o = opts || {};
    const scale = o.scale !== undefined ? o.scale : 1.05;
    const hold = o.hold !== undefined ? o.hold : 0.28;
    const settle = at + 0.16 + hold;
    tl.to(p.el, { scale: scale, transformOrigin: '50% 83%', duration: 0.16, ease: 'power2.out' }, at);
    for (const eye of p.eyes) {
      const origin = eyeOrigin(eye);
      tl.to(eye, { scaleX: 1.113, scaleY: 0.694, duration: 0.16, ease: 'power2.out', svgOrigin: origin }, at);
      tl.to(eye, { scaleX: 1, scaleY: 1, duration: 0.24, ease: 'power2.inOut', svgOrigin: origin }, settle);
    }
    tl.to(p.mouth, { opacity: 1, duration: 0.12, ease: 'power1.out' }, at);
    tl.to(p.el, { scale: 1, transformOrigin: '50% 83%', duration: 0.24, ease: 'power2.inOut' }, settle);
    tl.to(p.mouth, { opacity: 0, duration: 0.16, ease: 'power1.in' }, settle + 0.04);
  }

  window.Pip = { mount, rise, idle, blink, look, hop, duck, react };
}());
