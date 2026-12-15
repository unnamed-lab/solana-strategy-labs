// Pip overlay rig: canonical three-lobe geometry copied unchanged from
// video/production/project/assets/pip.js, extended with the extra parts the
// six demo states need (folded arm, sprout perk/droop, smirk, wave smile and
// motion arcs). Nothing here alters the resting silhouette.
(function () {
  'use strict';

  var BODY = '#a7f04b', SPROUT = '#12c98b', ARM = '#1ff07c', INK = '#06130f';

  // Padded viewBox: same 200-unit character space, extra transparent margin so
  // the raised wave arm, arcs and bob never clip at the frame edge.
  var MARKUP = '<svg viewBox="-25 -30 250 250" role="img" aria-label="Pip">'
    + '<g class="pip-bob"><g class="pip-scale"><g class="pip-lean"><g class="pip-bars">'
    + '<rect class="pip-body" x="61" y="34" width="78" height="132" rx="39" fill="' + BODY + '"/>'
    + '<rect class="pip-sprout" x="112" y="4" width="27" height="62" rx="13.5" fill="' + SPROUT + '" transform="rotate(-27 125.5 64)"/>'
    + '<rect class="pip-arm" x="39" y="122" width="18" height="36" rx="9" fill="' + ARM + '" transform="rotate(40 48 140)"/>'
    + '</g><g class="pip-face" fill="' + INK + '">'
    + '<rect class="pip-eye pip-eye-l" x="72.8" y="105.8" width="12.4" height="12.4" rx="6.2"/>'
    + '<rect class="pip-eye pip-eye-r" x="114.8" y="105.8" width="12.4" height="12.4" rx="6.2"/>'
    + '<ellipse class="pip-mouth" cx="100" cy="131" rx="5.4" ry="6.8" opacity="0"/>'
    + '<path class="pip-smirk" d="M91 130 q9 6 17 1" stroke="' + INK + '" stroke-width="3.4" fill="none" stroke-linecap="round" opacity="0"/>'
    + '<path class="pip-smile" d="M100 124 q7 6 14 0" stroke="' + INK + '" stroke-width="3.4" fill="none" stroke-linecap="round" opacity="0"/>'
    + '</g><g class="pip-arcs" fill="none" stroke="#a9ef4a" stroke-width="4" stroke-linecap="round">'
    + '<path class="pip-arc-a" d="M160 14 q12 12 14 28" opacity="0"/>'
    + '<path class="pip-arc-b" d="M178 22 q10 15 10 32" opacity="0"/>'
    + '</g></g></g></g></svg>';

  // Resting arm pose, and the wave pose already shipped in
  // docs/submission/graphics-source/index.html (#pip-wave).
  var ARM_REST = { x: 39, y: 122, width: 18, height: 36, rx: 9, transform: 'rotate(40 48 140)' };
  var ARM_WAVE = { x: 136, y: 14, width: 19, height: 54, rx: 9.5, transform: 'rotate(-40 145.5 41)' };
  var ARM_FOLD = { x: 71, y: 129, width: 18, height: 38, rx: 9, transform: 'rotate(70 80 148)' };
  var ARM_SHRUG = { x: 34, y: 126, width: 18, height: 36, rx: 9, transform: 'rotate(64 43 144)' };
  var ARM_RAISE = { x: 43, y: 117, width: 18, height: 36, rx: 9, transform: 'rotate(22 52 135)' };

  function $(root, sel) { return root.querySelectorAll(sel); }

  function mount(target) {
    var el = typeof target === 'string' ? document.querySelector(target) : target;
    if (!el) throw new Error('Pip mount target not found: ' + target);
    el.innerHTML = MARKUP;
    return {
      el: el,
      bob: el.querySelector('.pip-bob'),
      scale: el.querySelector('.pip-scale'),
      lean: el.querySelector('.pip-lean'),
      face: el.querySelector('.pip-face'),
      eyes: Array.from($(el, '.pip-eye')),
      leftEye: el.querySelector('.pip-eye-l'),
      rightEye: el.querySelector('.pip-eye-r'),
      mouth: el.querySelector('.pip-mouth'),
      smirk: el.querySelector('.pip-smirk'),
      smile: el.querySelector('.pip-smile'),
      sprout: el.querySelector('.pip-sprout'),
      arm: el.querySelector('.pip-arm'),
      arcA: el.querySelector('.pip-arc-a'),
      arcB: el.querySelector('.pip-arc-b')
    };
  }

  function eyeOrigins(p) { return ['79 112', '121 112']; }

  function blink(tl, p, at, lidScale) {
    var to = lidScale !== undefined ? lidScale : 0.18;
    [p.leftEye, p.rightEye].forEach(function (eye, i) {
      var origin = eyeOrigins(p)[i];
      tl.fromTo(eye, { scaleY: 1 }, { scaleY: to, duration: 0.07, ease: 'none', svgOrigin: origin }, at);
      tl.fromTo(eye, { scaleY: to }, { scaleY: 1, duration: 0.07, ease: 'none', svgOrigin: origin }, at + 0.07);
    });
  }

  // fromTo-only helpers so any frame can be sought directly.
  function leanTo(tl, p, at, deg, dur) {
    tl.fromTo(p.lean, { rotation: deg * 0 }, { rotation: deg, duration: dur || 0.5, ease: 'power3.out', svgOrigin: '100 166' }, at);
  }
  function leanFromTo(tl, p, at, from, to, dur) {
    tl.fromTo(p.lean, { rotation: from }, { rotation: to, duration: dur, ease: 'power2.inOut', svgOrigin: '100 166' }, at);
  }
  function sproutTo(tl, p, at, rot, dur) {
    tl.fromTo(p.sprout, { rotation: -27 }, { rotation: rot, duration: dur || 0.55, ease: 'power2.out', svgOrigin: '125.5 64' }, at);
  }
  function sproutFromTo(tl, p, at, from, to, dur) {
    tl.fromTo(p.sprout, { rotation: from }, { rotation: to, duration: dur, ease: 'power2.inOut', svgOrigin: '125.5 64' }, at);
  }
  function armTo(tl, p, at, pose, dur) {
    tl.fromTo(p.arm, { attr: ARM_REST }, { attr: pose, duration: dur || 0.5, ease: 'power3.inOut' }, at);
  }
  function armFromTo(tl, p, at, from, to, dur) {
    tl.fromTo(p.arm, { attr: from }, { attr: to, duration: dur, ease: 'power3.inOut' }, at);
  }
  function eyesWide(tl, p, at, dur) {
    [p.leftEye, p.rightEye].forEach(function (eye, i) {
      tl.fromTo(eye, { scaleX: 1, scaleY: 1, y: 0 },
        { scaleX: 1.11, scaleY: 1.32, y: -2, duration: dur || 0.2, ease: 'power2.out', svgOrigin: eyeOrigins(p)[i] }, at);
    });
  }
  function eyesRest(tl, p, at, dur) {
    [p.leftEye, p.rightEye].forEach(function (eye, i) {
      tl.fromTo(eye, { scaleX: 1.11, scaleY: 1.32, y: -2 },
        { scaleX: 1, scaleY: 1, y: 0, duration: dur || 0.25, ease: 'power2.inOut', svgOrigin: eyeOrigins(p)[i] }, at);
    });
  }
  function eyesLid(tl, p, at, amount, dur) {
    [p.leftEye, p.rightEye].forEach(function (eye, i) {
      tl.fromTo(eye, { scaleY: 1 }, { scaleY: amount, duration: dur || 0.4, ease: 'power2.out', svgOrigin: eyeOrigins(p)[i] }, at);
    });
  }
  function eyesUnlid(tl, p, at, dur) {
    [p.leftEye, p.rightEye].forEach(function (eye, i) {
      tl.fromTo(eye, { scaleY: 0.45 }, { scaleY: 1, duration: dur || 0.35, ease: 'power2.inOut', svgOrigin: eyeOrigins(p)[i] }, at);
    });
  }
  function faceLook(tl, p, at, dx, dy, dur) {
    tl.fromTo(p.face, { x: 0, y: 0 }, { x: dx, y: dy, duration: dur || 0.35, ease: 'power2.out' }, at);
  }


  function buildIdle(tl, p) {
    // 6.6 s seamless loop: three 2.2 s bob cycles, one blink, one look away and back.
    [0, 2.2, 4.4].forEach(function (t) {
      tl.fromTo(p.bob, { y: 0 }, { y: -4, duration: 1.1, ease: 'sine.inOut' }, t);
      tl.fromTo(p.bob, { y: -4 }, { y: 0, duration: 1.1, ease: 'sine.inOut' }, t + 1.1);
    });
    leanFromTo(tl, p, 0.0, 0, 1.6, 2.2);
    leanFromTo(tl, p, 2.2, 1.6, -1.2, 2.2);
    leanFromTo(tl, p, 4.4, -1.2, 0, 2.2);
    blink(tl, p, 2.2);
    faceLook(tl, p, 3.3, 2.6, -1.2, 0.4);
    tl.fromTo(p.face, { x: 2.6, y: -1.2 }, { x: 0, y: 0, duration: 0.5, ease: 'power2.inOut' }, 4.4);
    return 6.6;
  }

  function buildConfident(tl, p) {
    // Anticipation crouch, tilt, half-lid smirk, arm folded across the body, small nod, return.
    tl.fromTo(p.scale, { scale: 1 }, { scale: 0.97, duration: 0.3, ease: 'power2.out', svgOrigin: '100 166' }, 0);
    leanTo(tl, p, 0.3, -7, 0.5);
    eyesLid(tl, p, 0.35, 0.45, 0.4);
    armTo(tl, p, 0.35, ARM_FOLD, 0.55);
    sproutTo(tl, p, 0.4, -33, 0.5);
    tl.fromTo(p.smirk, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: 'power1.out' }, 0.55);
    tl.fromTo(p.scale, { scale: 0.97 }, { scale: 1, duration: 0.35, ease: 'power2.out', svgOrigin: '100 166' }, 0.45);
    // Confident nod: tilt eases toward level and back.
    leanFromTo(tl, p, 1.05, -7, -4, 0.18);
    leanFromTo(tl, p, 1.23, -4, -7, 0.3);
    blink(tl, p, 1.6, 0.45);
    // Return to rest so the clip cuts cleanly back to the idle loop.
    leanFromTo(tl, p, 2.1, -7, 0, 0.6);
    eyesUnlid(tl, p, 2.15, 0.45);
    armFromTo(tl, p, 2.1, ARM_FOLD, ARM_REST, 0.6);
    sproutFromTo(tl, p, 2.15, -33, -27, 0.55);
    tl.fromTo(p.smirk, { opacity: 1 }, { opacity: 0, duration: 0.4, ease: 'power1.in' }, 2.2);
    return 3.0;
  }

  function buildCurious(tl, p) {
    // Eyes lead left-up toward the product, body leans in, sprout perks, arm lifts a little.
    faceLook(tl, p, 0.25, -3, -2, 0.35);
    leanTo(tl, p, 0.35, -10, 0.6);
    sproutTo(tl, p, 0.45, -38, 0.6);
    armTo(tl, p, 0.5, ARM_RAISE, 0.55);
    blink(tl, p, 1.5);
    tl.fromTo(p.bob, { y: 0 }, { y: -3, duration: 0.9, ease: 'sine.inOut' }, 1.1);
    tl.fromTo(p.bob, { y: -3 }, { y: 0, duration: 0.8, ease: 'sine.inOut' }, 2.0);
    leanFromTo(tl, p, 2.2, -10, 0, 0.6);
    sproutFromTo(tl, p, 2.25, -38, -27, 0.55);
    armFromTo(tl, p, 2.2, ARM_RAISE, ARM_REST, 0.6);
    tl.fromTo(p.face, { x: -3, y: -2 }, { x: 0, y: 0, duration: 0.5, ease: 'power2.inOut' }, 2.3);
    return 3.0;
  }

  function buildQuestioning(tl, p) {
    // Head cock one way, pause, cock the other, settle. Sprout droops, arm shrugs out.
    leanTo(tl, p, 0.2, 8, 0.5);
    sproutTo(tl, p, 0.25, -15, 0.55);
    faceLook(tl, p, 0.25, 3, -2.5, 0.4);
    armTo(tl, p, 0.3, ARM_SHRUG, 0.55);
    tl.fromTo(p.mouth, { opacity: 0, scaleY: 1 }, { opacity: 1, scaleY: 0.32, duration: 0.3, ease: 'power1.out', svgOrigin: '100 131' }, 0.5);
    leanFromTo(tl, p, 1.35, 8, -6, 0.45);
    tl.fromTo(p.face, { x: 3, y: -2.5 }, { x: -2, y: -2.5, duration: 0.4, ease: 'power2.inOut' }, 1.4);
    leanFromTo(tl, p, 2.0, -6, 0, 0.5);
    sproutFromTo(tl, p, 2.05, -15, -27, 0.5);
    armFromTo(tl, p, 2.0, ARM_SHRUG, ARM_REST, 0.5);
    tl.fromTo(p.face, { x: -2, y: -2.5 }, { x: 0, y: 0, duration: 0.45, ease: 'power2.inOut' }, 2.05);
    tl.fromTo(p.mouth, { opacity: 1, scaleY: 0.32 }, { opacity: 0, scaleY: 1, duration: 0.35, ease: 'power1.in', svgOrigin: '100 131' }, 2.1);
    return 2.6;
  }

  function buildPositive(tl, p) {
    // Workflow-complete beat only: anticipation, small hop, wide eyes, open mouth, settle.
    tl.fromTo(p.scale, { scaleY: 1 }, { scaleY: 0.95, duration: 0.18, ease: 'power2.out', svgOrigin: '100 166' }, 0);
    tl.fromTo(p.scale, { scaleY: 0.95 }, { scale: 1.06, duration: 0.22, ease: 'power2.out', svgOrigin: '100 166' }, 0.18);
    tl.fromTo(p.bob, { y: 0 }, { y: -9, duration: 0.18, ease: 'power2.out' }, 0.18);
    tl.fromTo(p.bob, { y: -9 }, { y: 0, duration: 0.24, ease: 'power2.in' }, 0.36);
    eyesWide(tl, p, 0.2, 0.2);
    tl.fromTo(p.mouth, { opacity: 0 }, { opacity: 1, duration: 0.15, ease: 'power1.out' }, 0.2);
    tl.fromTo(p.scale, { scale: 1.06 }, { scale: 1, duration: 0.35, ease: 'power2.inOut', svgOrigin: '100 166' }, 0.75);
    eyesRest(tl, p, 0.8, 0.3);
    tl.fromTo(p.mouth, { opacity: 1 }, { opacity: 0, duration: 0.25, ease: 'power1.in' }, 0.85);
    tl.fromTo(p.bob, { y: 0 }, { y: -4, duration: 0.55, ease: 'sine.inOut' }, 0.9);
    tl.fromTo(p.bob, { y: -4 }, { y: 0, duration: 0.55, ease: 'sine.inOut' }, 1.45);
    return 2.0;
  }

  function buildWaveGoodbye(tl, p) {
    // Turns to the viewer, raises the arm lobe into the shipped wave pose,
    // waves three times, then holds the friendly closing pose.
    leanTo(tl, p, 0, 3, 0.4);
    eyesWide(tl, p, 0.2, 0.3);
    armTo(tl, p, 0.45, ARM_WAVE, 0.55);
    tl.fromTo(p.smile, { opacity: 0 }, { opacity: 1, duration: 0.35, ease: 'power1.out' }, 0.8);
    tl.fromTo(p.arcA, { opacity: 0 }, { opacity: 0.85, duration: 0.3, ease: 'power1.out' }, 0.95);
    tl.fromTo(p.arcB, { opacity: 0 }, { opacity: 0.5, duration: 0.3, ease: 'power1.out' }, 1.1);
    // Swings tween the transform attribute directly: mixing GSAP rotation
    // parsing with the attr-set wave transform displaces the arm on seek.
    function swing(at, from, to, dur) {
      tl.fromTo(p.arm, { attr: { transform: 'rotate(' + from + ' 145.5 41)' } },
        { attr: { transform: 'rotate(' + to + ' 145.5 41)' }, duration: dur, ease: 'sine.inOut' }, at);
    }
    swing(1.05, -40, -26, 0.28);
    swing(1.33, -26, -54, 0.36);
    swing(1.69, -54, -26, 0.36);
    swing(2.05, -26, -52, 0.36);
    swing(2.41, -52, -40, 0.32);
    tl.fromTo(p.arcA, { opacity: 0.85 }, { opacity: 0.4, duration: 0.3, ease: 'sine.inOut' }, 1.4);
    tl.fromTo(p.arcA, { opacity: 0.4 }, { opacity: 0.85, duration: 0.3, ease: 'sine.inOut' }, 1.9);
    tl.fromTo(p.arcB, { opacity: 0.5 }, { opacity: 0.25, duration: 0.3, ease: 'sine.inOut' }, 1.55);
    tl.fromTo(p.arcB, { opacity: 0.25 }, { opacity: 0.5, duration: 0.3, ease: 'sine.inOut' }, 2.05);
    tl.fromTo(p.bob, { y: 0 }, { y: -3, duration: 0.8, ease: 'sine.inOut' }, 1.2);
    tl.fromTo(p.bob, { y: -3 }, { y: 0, duration: 0.8, ease: 'sine.inOut' }, 2.0);
    leanFromTo(tl, p, 2.6, 3, 0, 0.5);
    // Hold the final wave pose to the end of the clip.
    tl.fromTo(p.arcA, { opacity: 0.85 }, { opacity: 0.85, duration: 0.5, ease: 'none' }, 2.9);
    return 3.4;
  }

  var BUILDERS = {
    idle: buildIdle,
    confident: buildConfident,
    curious: buildCurious,
    questioning: buildQuestioning,
    positive: buildPositive,
    wave_goodbye: buildWaveGoodbye
  };

  window.PipOverlay = { mount: mount, BUILDERS: BUILDERS, MARKUP: MARKUP };
}());
