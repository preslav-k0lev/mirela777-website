/* Mirela 777 — auth pages: discreet motion + form helpers. */
(function () {
    'use strict';

    const root = document.documentElement;
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const MESSAGES = {
        valueMissing: 'Моля, попълнете това поле.',
        typeMismatch: 'Моля, въведете валиден имейл адрес.',
        tooShort: (el) => `Моля, въведете поне ${el.minLength} символа.`,
        generic: 'Моля, проверете стойността в това поле.',
        mismatch: 'Паролите не съвпадат.',
        caps: 'Caps Lock е включен',
        show: 'Покажи паролата',
        hide: 'Скрий паролата',
    };

    /* ------------------------------------------------------------------
       1. Staggered entrance
       ------------------------------------------------------------------ */
    function initReveal() {
        const items = document.querySelectorAll('[data-auth-reveal]');
        if (!root.classList.contains('auth-motion') || !items.length) {
            items.forEach((el) => el.classList.add('is-in'));
            return;
        }

        items.forEach((el, index) => {
            el.style.transitionDelay = `${80 + Math.min(index, 12) * 55}ms`;
            el.addEventListener('transitionend', function clear(event) {
                if (event.target !== el || event.propertyName !== 'opacity') return;
                el.style.transitionDelay = '';
                el.removeEventListener('transitionend', clear);
            });
        });

        // Two frames so the initial hidden state is painted first.
        requestAnimationFrame(() => requestAnimationFrame(() => {
            items.forEach((el) => el.classList.add('is-in'));
        }));
    }

    /* ------------------------------------------------------------------
       2. Soft parallax on the visual column / watermark
       ------------------------------------------------------------------ */
    function initParallax() {
        if (reduceMotion || !window.matchMedia('(pointer: fine)').matches) return;

        const visual = document.querySelector('.auth-visual.has-media');
        if (visual) {
            let frame = null;
            visual.addEventListener('pointermove', (event) => {
                if (frame) return;
                frame = requestAnimationFrame(() => {
                    const rect = visual.getBoundingClientRect();
                    const x = (event.clientX - rect.left) / rect.width - 0.5;
                    const y = (event.clientY - rect.top) / rect.height - 0.5;
                    visual.style.setProperty('--px', `${(-x * 14).toFixed(1)}px`);
                    visual.style.setProperty('--py', `${(-y * 14).toFixed(1)}px`);
                    frame = null;
                });
            });
            visual.addEventListener('pointerleave', () => {
                visual.style.setProperty('--px', '0px');
                visual.style.setProperty('--py', '0px');
            });
        }

        const mark = document.querySelector('.auth-solo-mark');
        if (mark) {
            let ticking = false;
            document.addEventListener('pointermove', (event) => {
                if (ticking) return;
                ticking = true;
                requestAnimationFrame(() => {
                    const y = event.clientY / window.innerHeight - 0.5;
                    mark.style.setProperty('--drift', `${(y * -18).toFixed(1)}px`);
                    ticking = false;
                });
            });
        }
    }

    /* ------------------------------------------------------------------
       3. Login / register tabs with a sliding indicator
       ------------------------------------------------------------------ */
    function initTabs() {
        document.querySelectorAll('.auth-tabs').forEach((tabs) => {
            const indicator = tabs.querySelector('.auth-tabs-indicator');
            const active = tabs.querySelector('.auth-tab.is-active');
            if (!indicator || !active) return;

            const moveTo = (tab) => {
                tabs.style.setProperty('--x', `${tab.offsetLeft}px`);
                tabs.style.setProperty('--w', `${tab.offsetWidth}px`);
            };

            indicator.style.transition = 'none';
            moveTo(active);
            tabs.classList.add('has-indicator');
            requestAnimationFrame(() => { indicator.style.transition = ''; });

            window.addEventListener('resize', () => moveTo(tabs.querySelector('.auth-tab.is-active')));

            tabs.querySelectorAll('.auth-tab:not(.is-active)').forEach((tab) => {
                tab.addEventListener('mouseenter', () => moveTo(tab));
                tab.addEventListener('mouseleave', () => moveTo(active));
                tab.addEventListener('click', (event) => {
                    if (reduceMotion || event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
                    event.preventDefault();
                    active.classList.remove('is-active');
                    tab.classList.add('is-active');
                    moveTo(tab);
                    const panel = tabs.closest('.auth-panel-inner');
                    if (panel) {
                        panel.style.transition = 'opacity .25s ease, transform .25s ease';
                        panel.style.opacity = '0';
                        panel.style.transform = 'translateY(6px)';
                    }
                    setTimeout(() => { window.location.href = tab.href; }, 230);
                });
            });
        });

        // Restore when returning via the back/forward cache.
        window.addEventListener('pageshow', (event) => {
            if (!event.persisted) return;
            document.querySelectorAll('.auth-panel-inner').forEach((panel) => {
                panel.style.opacity = '';
                panel.style.transform = '';
            });
            document.querySelectorAll('.auth-submit.is-loading').forEach((btn) => {
                btn.classList.remove('is-loading');
                btn.removeAttribute('aria-busy');
            });
        });
    }

    /* ------------------------------------------------------------------
       4. Password visibility + Caps Lock hint
       ------------------------------------------------------------------ */
    function initPasswordToggles() {
        document.querySelectorAll('[data-password-toggle]').forEach((btn) => {
            btn.addEventListener('click', () => {
                const input = document.getElementById(btn.getAttribute('data-password-toggle'));
                if (!input) return;
                const reveal = input.type === 'password';
                const icon = btn.querySelector('i');

                btn.classList.add('is-flipping');
                setTimeout(() => {
                    input.type = reveal ? 'text' : 'password';
                    if (icon) {
                        icon.classList.toggle('bi-eye', !reveal);
                        icon.classList.toggle('bi-eye-slash', reveal);
                    }
                    btn.classList.remove('is-flipping');
                }, reduceMotion ? 0 : 140);

                btn.setAttribute('aria-pressed', reveal ? 'true' : 'false');
                btn.setAttribute('aria-label', reveal ? MESSAGES.hide : MESSAGES.show);
                // Keep the caret where it was.
                const pos = input.selectionStart;
                input.focus();
                if (pos !== null) {
                    try { input.setSelectionRange(pos, pos); } catch (e) { /* noop */ }
                }
            });
        });

        document.querySelectorAll('.auth-caps').forEach((hint) => {
            const field = hint.closest('.auth-field');
            const input = field && field.querySelector('input');
            if (!input) return;
            const text = hint.querySelector('span');
            const update = (event) => {
                if (!event.getModifierState) return;
                const on = event.getModifierState('CapsLock');
                if (on === hint.classList.contains('is-visible')) return;
                hint.classList.toggle('is-visible', on);
                if (text) text.textContent = on ? MESSAGES.caps : '';
            };
            input.addEventListener('keydown', update);
            input.addEventListener('keyup', update);
            input.addEventListener('blur', () => {
                hint.classList.remove('is-visible');
                if (text) text.textContent = '';
            });
        });
    }

    /* ------------------------------------------------------------------
       5. Strength meter, rule checklist, confirmation match
       ------------------------------------------------------------------ */
    function scorePassword(value) {
        if (!value) return 0;
        let score = 0;
        if (value.length >= 8) score += 1;
        if (value.length >= 12) score += 1;
        if (/[a-zа-я]/.test(value) && /[A-ZА-Я]/.test(value)) score += 1;
        if (/\d/.test(value)) score += 0.5;
        if (/[^\p{L}\d]/u.test(value)) score += 0.75;
        if (/^\d+$/.test(value) || value.length < 8) score = Math.min(score, 1);
        return Math.max(1, Math.min(4, Math.round(score)));
    }

    const STRENGTH_LABELS = ['', 'Слаба', 'Средна', 'Добра', 'Силна'];

    function personalTokens(form) {
        const tokens = [];
        ['first_name', 'last_name', 'username', 'email'].forEach((name) => {
            const el = form.querySelector(`[name="${name}"]`);
            if (!el || !el.value) return;
            let v = el.value.trim().toLowerCase();
            if (name === 'email') v = v.split('@')[0];
            if (v.length >= 3) tokens.push(v);
        });
        return tokens;
    }

    function initStrength() {
        document.querySelectorAll('.auth-field[data-strength]').forEach((field) => {
            const input = field.querySelector('input');
            const meter = field.querySelector('.auth-strength');
            const label = field.querySelector('.auth-strength-label');
            const form = field.closest('form');
            if (!input || !meter) return;

            const rules = {
                length: (v) => v.length >= 8,
                numeric: (v) => v.length > 0 && !/^\d+$/.test(v),
                personal: (v) => {
                    if (!v) return false;
                    const lower = v.toLowerCase();
                    return !personalTokens(form).some((t) => lower.includes(t) || t.includes(lower));
                },
            };

            const update = () => {
                const v = input.value;
                const score = scorePassword(v);
                meter.setAttribute('data-score', String(score));
                if (label) label.textContent = STRENGTH_LABELS[score] || '\u00a0';
                field.querySelectorAll('[data-rule]').forEach((li) => {
                    const check = rules[li.getAttribute('data-rule')];
                    const met = check ? check(v) : false;
                    if (met === li.classList.contains('is-met')) return;
                    li.classList.toggle('is-met', met);
                    const icon = li.querySelector('i');
                    if (icon) {
                        icon.classList.toggle('bi-circle', !met);
                        icon.classList.toggle('bi-check-circle-fill', met);
                    }
                });
            };

            input.addEventListener('input', update);
            if (form) form.addEventListener('input', (e) => { if (e.target !== input && input.value) update(); });
            update();
        });

        document.querySelectorAll('.auth-field[data-match]').forEach((field) => {
            const input = field.querySelector('input');
            const other = document.getElementById(field.getAttribute('data-match'));
            const note = field.querySelector('.auth-match');
            if (!input || !other || !note) return;

            const update = () => {
                if (!input.value) {
                    note.className = 'auth-match';
                    note.innerHTML = '';
                    input.setCustomValidity('');
                    return;
                }
                const ok = input.value === other.value;
                input.setCustomValidity(ok ? '' : MESSAGES.mismatch);
                note.className = `auth-match ${ok ? 'is-ok' : 'is-bad'}`;
                note.innerHTML = ok
                    ? '<i class="bi bi-check2" aria-hidden="true"></i>Паролите съвпадат'
                    : '<i class="bi bi-x" aria-hidden="true"></i>Паролите все още не съвпадат';
            };
            input.addEventListener('input', update);
            other.addEventListener('input', () => { if (input.value) update(); });
        });
    }

    /* ------------------------------------------------------------------
       6. Validation states + submit feedback
       ------------------------------------------------------------------ */
    function messageFor(input) {
        const v = input.validity;
        if (v.valueMissing) return MESSAGES.valueMissing;
        if (v.typeMismatch) return MESSAGES.typeMismatch;
        if (v.tooShort) return MESSAGES.tooShort(input);
        if (v.customError) return input.validationMessage;
        return MESSAGES.generic;
    }

    function setDescribedBy(input, id, add) {
        const ids = (input.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean)
            .filter((x) => x !== id && document.getElementById(x));
        if (add) ids.push(id);
        if (ids.length) input.setAttribute('aria-describedby', ids.join(' '));
        else input.removeAttribute('aria-describedby');
    }

    function showError(field, input, text) {
        const box = field.querySelector('.auth-field-error');
        const note = field.querySelector('.auth-match');
        field.classList.add('is-invalid');
        input.setAttribute('aria-invalid', 'true');
        // The error replaces the live match hint, so the layout does not jump.
        if (note) note.hidden = true;
        if (box) {
            box.querySelector('.auth-field-error-text').textContent = text;
            box.hidden = false;
            setDescribedBy(input, box.id, true);
        }
    }

    function clearError(field, input) {
        const box = field.querySelector('.auth-field-error');
        const note = field.querySelector('.auth-match');
        field.classList.remove('is-invalid', 'has-server-error');
        input.setAttribute('aria-invalid', 'false');
        if (note) note.hidden = false;
        if (box && !box.hidden) {
            box.hidden = true;
            setDescribedBy(input, box.id, false);
        }
    }

    function shake(field) {
        if (reduceMotion) return;
        field.classList.remove('is-shaking');
        void field.offsetWidth; // restart animation
        field.classList.add('is-shaking');
        field.addEventListener('animationend', () => field.classList.remove('is-shaking'), { once: true });
    }

    function initForms() {
        document.querySelectorAll('form.auth-form').forEach((form) => {
            const touched = new WeakSet();

            form.querySelectorAll('.auth-field').forEach((field) => {
                const input = field.querySelector('input, select, textarea');
                if (!input) return;
                const box = field.querySelector('.auth-field-error');
                if (field.classList.contains('has-server-error') && box) {
                    input.setAttribute('aria-invalid', 'true');
                    setDescribedBy(input, box.id, true);
                } else {
                    setDescribedBy(input, '', false); // drop dangling ids (e.g. unrendered help text)
                }
            });

            const validate = (input) => {
                const field = input.closest('.auth-field');
                if (!field) return true;
                if (input.checkValidity()) {
                    clearError(field, input);
                    return true;
                }
                showError(field, input, messageFor(input));
                return false;
            };

            form.addEventListener('blur', (event) => {
                const input = event.target;
                if (!input.matches || !input.matches('input:not([type=hidden])')) return;
                if (input.value) touched.add(input);
                if (touched.has(input)) validate(input);
            }, true);

            form.addEventListener('input', (event) => {
                const input = event.target;
                if (!input.matches || !input.matches('input:not([type=hidden])')) return;
                const field = input.closest('.auth-field');
                if (!field) return;
                if (field.classList.contains('has-server-error')) clearError(field, input);
                if (touched.has(input) || field.classList.contains('is-invalid')) validate(input);
            });

            form.addEventListener('submit', (event) => {
                const inputs = Array.from(form.querySelectorAll('.auth-field input'));
                const invalid = inputs.filter((input) => {
                    touched.add(input);
                    return !validate(input);
                });

                if (invalid.length) {
                    event.preventDefault();
                    invalid.forEach((input) => shake(input.closest('.auth-field')));
                    invalid[0].focus();
                    return;
                }

                const btn = form.querySelector('.auth-submit');
                if (btn) {
                    if (btn.classList.contains('is-loading')) {
                        event.preventDefault(); // block double submits
                        return;
                    }
                    btn.classList.add('is-loading');
                    btn.setAttribute('aria-busy', 'true');
                }
            });

            const firstServerError = form.querySelector('.auth-field.has-server-error input');
            if (firstServerError) {
                firstServerError.focus({ preventScroll: true });
                shake(firstServerError.closest('.auth-field'));
            }
        });
    }

    function init() {
        initReveal();
        initParallax();
        initTabs();
        initPasswordToggles();
        initStrength();
        initForms();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
