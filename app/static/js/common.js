/* =====================================================================
   common.js — Shared utilities, Toast, Modal, form helpers and the
   page shell (sidebar + top bar) used by both portals.

   Backend-connected user portal:
   - Customer identity is loaded from GET /auth/me.
   - Login state is held in the FastAPI session cookie.
   - Logout calls POST /auth/logout.
   - No LocalStorage user authentication is used by the user portal.

   Admin demo compatibility is retained until admin authentication is
   connected to the backend.
   ===================================================================== */


/* ---------------------------- Tiny utilities ---------------------------- */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

/* Escape text before inserting into innerHTML (prevents HTML injection). */
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
}[c]));

const Util = {
    money(n) {
        n = Number(n) || 0;
        return '₹' + (Number.isInteger(n)
            ? n.toLocaleString('en-IN')
            : n.toLocaleString('en-IN', {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            }));
    },

    date(iso) {
        return iso
            ? new Date(iso).toLocaleDateString('en-IN', {
                day: '2-digit',
                month: 'short',
                year: 'numeric'
            })
            : '—';
    },

    dateTime(iso) {
        return iso
            ? new Date(iso).toLocaleString('en-IN', {
                day: '2-digit',
                month: 'short',
                year: 'numeric',
                hour: '2-digit',
                minute: '2-digit'
            })
            : '—';
    },

    time(d = new Date()) {
        return d.toLocaleTimeString('en-IN', {
            hour: '2-digit',
            minute: '2-digit'
        });
    },

    fileSize(b) {
        return b < 1024
            ? b + ' B'
            : b < 1048576
                ? (b / 1024).toFixed(1) + ' KB'
                : (b / 1048576).toFixed(2) + ' MB';
    },

    initials(name) {
        return String(name || '?')
            .trim()
            .split(/\s+/)
            .slice(0, 2)
            .map(w => w[0])
            .join('')
            .toUpperCase();
    },

    uid(prefix) {
        return prefix + '-' + Math.floor(100000 + Math.random() * 900000);
    },

    debounce(fn, ms = 250) {
        let t;
        return (...a) => {
            clearTimeout(t);
            t = setTimeout(() => fn(...a), ms);
        };
    },

    greeting() {
        const h = new Date().getHours();
        return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
    },

    todayKey() {
        return new Date().toISOString().slice(0, 10);
    },

    emptyState({ icon = 'fa-box-open', title, text = '', action = '' }) {
        return `<div class="empty-state">
            <div class="empty-icon"><i class="fa-solid ${icon}"></i></div>
            <h3>${esc(title)}</h3>
            <p>${esc(text)}</p>
            ${action}
        </div>`;
    }
};


/* ------------------------------- Toasts ------------------------------- */

const Toast = {
    show(message, type = 'info', ms = 3800) {
        let box = $('#toasts');

        if (!box) {
            box = document.createElement('div');
            box.id = 'toasts';
            box.className = 'toasts';
            box.setAttribute('aria-live', 'polite');
            document.body.appendChild(box);
        }

        const icons = {
            success: 'fa-circle-check',
            error: 'fa-circle-exclamation',
            warning: 'fa-triangle-exclamation',
            info: 'fa-circle-info'
        };

        const t = document.createElement('div');
        t.className = 'toast toast-' + type;
        t.innerHTML = `<i class="fa-solid ${icons[type] || icons.info}"></i>
            <span>${esc(message)}</span>
            <button type="button" aria-label="Dismiss notification">&times;</button>`;

        const remove = () => {
            t.classList.add('out');
            setTimeout(() => t.remove(), 220);
        };

        t.querySelector('button').addEventListener('click', remove);
        box.appendChild(t);
        setTimeout(remove, ms);
    }
};


/* ------------------------------- Modals ------------------------------- */

const Modal = {
    el: null,
    prevFocus: null,

    /* buttons: [{text, cls, icon, onClick}] */
    open({ title, body, buttons = [], size = 'md' }) {
        Modal.close();
        Modal.prevFocus = document.activeElement;

        const ov = document.createElement('div');
        ov.className = 'modal-overlay';

        ov.innerHTML = `<div class="modal modal-${size}" role="dialog"
                aria-modal="true" aria-labelledby="modalTitle">
            <div class="modal-head">
                <h2 id="modalTitle">${esc(title)}</h2>
                <button type="button" class="icon-btn" data-close
                    aria-label="Close dialog">
                    <i class="fa-solid fa-xmark"></i>
                </button>
            </div>
            <div class="modal-body"></div>
            <div class="modal-foot"></div>
        </div>`;

        const bodyEl = $('.modal-body', ov);

        if (typeof body === 'string') {
            bodyEl.innerHTML = body;
        } else if (body) {
            bodyEl.appendChild(body);
        }

        const foot = $('.modal-foot', ov);

        if (!buttons.length) foot.remove();

        buttons.forEach((b) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'btn ' + (b.cls || 'btn-outline');

            btn.innerHTML = (b.icon
                ? `<i class="fa-solid ${b.icon}"></i> `
                : '') + esc(b.text);

            btn.addEventListener('click', (e) => {
                if (!b.onClick || b.onClick(e, ov) !== false) {
                    Modal.close();
                }
            });

            foot.appendChild(btn);
        });

        ov.addEventListener('mousedown', (e) => {
            if (e.target === ov) Modal.close();
        });

        $('[data-close]', ov).addEventListener('click', () => Modal.close());

        document.body.appendChild(ov);
        document.body.classList.add('modal-open');
        Modal.el = ov;

        const first = $('input, select, textarea', bodyEl)
            || $('.btn-primary, .btn-danger', foot)
            || $('[data-close]', ov);

        if (first) first.focus();

        return ov;
    },

    close() {
        if (!Modal.el) return;

        Modal.el.remove();
        Modal.el = null;
        document.body.classList.remove('modal-open');

        if (Modal.prevFocus && Modal.prevFocus.focus) {
            Modal.prevFocus.focus();
        }
    },

    confirm({
        title = 'Are you sure?',
        message = '',
        confirmText = 'Confirm',
        danger = false,
        icon = 'fa-circle-question'
    }) {
        return new Promise((resolve) => {
            let answered = false;

            const done = (v) => {
                if (!answered) {
                    answered = true;
                    resolve(v);
                }
            };

            Modal.open({
                title,
                size: 'sm',

                body: `<div class="confirm-body">
                    <span class="confirm-icon ${danger ? 'danger' : ''}">
                        <i class="fa-solid ${icon}"></i>
                    </span>
                    <p>${message}</p>
                </div>`,

                buttons: [
                    {
                        text: 'Cancel',
                        cls: 'btn-outline',
                        onClick: () => done(false)
                    },
                    {
                        text: confirmText,
                        cls: danger ? 'btn-danger' : 'btn-primary',
                        onClick: () => done(true)
                    }
                ]
            });

            const currentModal = Modal.el;

            const watcher = new MutationObserver(() => {
                if (!document.body.contains(currentModal)) {
                    done(false);
                    watcher.disconnect();
                }
            });

            watcher.observe(document.body, {
                childList: true
            });
        });
    }
};

document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        Modal.close();
        document.body.classList.remove('nav-open');
    }
});


/* --------------------------- Form helpers --------------------------- */

const Form = {
    isEmail: (v) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v),

    isPhone: (v) => /^(\+91[\s-]?)?[6-9]\d{9}$/.test(
        String(v).replace(/\s/g, '')
    ),

    error(input, msg) {
        const g = input.closest('.field');
        if (!g) return;

        g.classList.add('has-error');

        let e = $('.field-error', g);

        if (!e) {
            e = document.createElement('p');
            e.className = 'field-error';
            e.setAttribute('role', 'alert');
            g.appendChild(e);
        }

        e.textContent = msg;
        input.setAttribute('aria-invalid', 'true');
    },

    clear(form) {
        $$('.field', form).forEach((g) => {
            g.classList.remove('has-error');

            const e = $('.field-error', g);
            if (e) e.remove();

            const i = $('[aria-invalid]', g);
            if (i) i.removeAttribute('aria-invalid');
        });
    },

    /* Show/hide password buttons */
    bindPasswordToggles(root = document) {
        $$('[data-toggle-password]', root).forEach((btn) => {
            if (btn.dataset.bound) return;

            btn.dataset.bound = '1';

            btn.addEventListener('click', () => {
                const input = document.getElementById(
                    btn.dataset.togglePassword
                );

                if (!input) return;

                const show = input.type === 'password';
                input.type = show ? 'text' : 'password';

                btn.innerHTML = `<i class="fa-solid ${
                    show ? 'fa-eye-slash' : 'fa-eye'
                }"></i>`;

                btn.setAttribute(
                    'aria-label',
                    show ? 'Hide password' : 'Show password'
                );
            });
        });
    }
};

/* --------------------------- Page shell (Layout) --------------------------- */

const NAV = {
    user: [
        ['/user/dashboard', 'Dashboard', 'fa-gauge-high', 'dashboard'],
        ['/user/chat', 'AI Health Assistant', 'fa-robot', 'chat'],
       ['/user/voice', 'Voice Assistant', 'fa-microphone-lines', 'voice-assistant'],
        ['/medicines-page', 'Find Medicines', 'fa-magnifying-glass', 'medicine-search'],
        ['/user/cart', 'My Cart', 'fa-cart-shopping', 'cart'],
        ['/user/upload-prescription', 'Upload Prescription', 'fa-file-medical', 'upload-prescription'],
        ['/user/orders', 'My Orders', 'fa-box', 'order-history'],
        ['/user/profile', 'Profile', 'fa-user', 'profile']
    ],

    admin: [
        ['dashboard.html', 'Dashboard', 'fa-chart-line', 'dashboard'],
        ['inventory.html', 'Inventory', 'fa-warehouse', 'inventory'],
        ['orders.html', 'Orders', 'fa-clipboard-list', 'orders'],
        ['prescriptions.html', 'Prescriptions', 'fa-file-prescription', 'prescriptions']
    ]
};


const Layout = {
    currentUser: null,

    /*
     * User portal uses FastAPI session authentication.
     * Admin portal retains the original demo authentication temporarily.
     */
    async init() {
        const body = document.body;
        const portal = body.dataset.portal;

        if (!portal) return true;

        let who = null;
        const isAdmin = portal === 'admin';

        if (portal === 'user') {
            try {
                const response = await fetch('/auth/me', {
                    method: 'GET',
                    credentials: 'same-origin',
                    headers: {
                        'Accept': 'application/json'
                    }
                });

                if (!response.ok) {
                    location.replace('/user/login');
                    return false;
                }

                who = await response.json();
                Layout.currentUser = who;

            } catch (error) {
                console.error(
                    'Could not verify customer session:',
                    error
                );

                location.replace('/user/login');
                return false;
            }

        } else if (portal === 'admin') {

            // Retained for the existing admin demo.
            if (typeof Auth === 'undefined' || !Auth.adminSession) {
                console.error(
                    'Admin demo authentication is not loaded.'
                );

                location.replace('/admin/login');
                return false;
            }

            who = Auth.adminSession();

            if (!who) {
                location.replace('/admin/login');
                return false;
            }

        } else {
            return true;
        }

        const page = body.dataset.page || '';
        const title = body.dataset.title || '';

        const name = isAdmin
            ? (who.name || 'Administrator')
            : (who.full_name || 'Customer');

        const email = who.email || '';
        const initials = Util.initials(name);

        const sidebar = $('#sidebar');
        const topbar = $('#topbar');

        if (!sidebar || !topbar) {
            console.error(
                'Dashboard shell elements #sidebar or #topbar are missing.'
            );

            return false;
        }

        const navItems = NAV[portal] || [];

        sidebar.innerHTML = `
            <div class="sidebar-brand">
                <a href="${
                    isAdmin ? 'dashboard.html' : '/user/dashboard'
                }" class="logo">

                    <span class="logo-mark">
                        <i class="fa-solid fa-capsules"></i>
                    </span>

                    <span class="logo-text">
                        ${
                            isAdmin
                                ? 'Pharma <b>Admin</b>'
                                : 'Agentic AI <b>Pharma</b>'
                        }
                    </span>
                </a>

                <button type="button"
                    class="icon-btn sidebar-close"
                    id="sidebarClose"
                    aria-label="Close menu">

                    <i class="fa-solid fa-xmark"></i>
                </button>
            </div>

            ${
                isAdmin
                    ? '<span class="console-tag"><i class="fa-solid fa-shield-halved"></i> Admin console · Demo</span>'
                    : ''
            }

            <nav aria-label="${
                isAdmin ? 'Admin' : 'User'
            } navigation">

                <ul class="nav-list">

                    ${navItems.map(([href, label, icon, key]) => `
                        <li>
                            <a href="${href}"
                               class="nav-link ${
                                   key === page ? 'active' : ''
                               }"
                               ${
                                   key === page
                                       ? 'aria-current="page"'
                                       : ''
                               }>

                                <i class="fa-solid ${icon}"></i>
                                <span>${label}</span>
                            </a>
                        </li>
                    `).join('')}

                </ul>
            </nav>

            <div class="sidebar-footer">

                <div class="user-chip">
                    <span class="avatar">${esc(initials)}</span>

                    <div>
                        <strong>${esc(name)}</strong>
                        <small>${esc(email)}</small>
                    </div>
                </div>

                <button type="button"
                    class="btn btn-outline btn-block"
                    id="logoutBtn">

                    <i class="fa-solid fa-right-from-bracket"></i>
                    Logout
                </button>

            </div>
        `;


        topbar.innerHTML = `
            <button type="button"
                class="icon-btn menu-btn"
                id="menuBtn"
                aria-label="Open menu"
                aria-expanded="false">

                <i class="fa-solid fa-bars"></i>
            </button>

            <div class="topbar-title">
                <h1>${esc(title)}</h1>
            </div>

            <div class="topbar-actions">

                ${
                    isAdmin
                        ? `
                            <span class="chip chip-warning">
                                <i class="fa-solid fa-flask"></i>
                                Demo data
                            </span>

                            <span class="chip hide-sm">
                                <i class="fa-regular fa-calendar"></i>
                                ${Util.date(new Date().toISOString())}
                            </span>
                        `
                        : `
                            <span class="avatar" aria-label="Account">
                                ${esc(initials)}
                            </span>
                        `
                }

            </div>
        `;


        const appMain = $('.app-main');

        if (appMain && !$('.app-footer', appMain)) {
            const footer = document.createElement('footer');

            footer.className = 'app-footer';

            footer.innerHTML = isAdmin
                ? '<i class="fa-solid fa-circle-info"></i> Admin console demo. Admin authentication and permissions must be connected to the backend before deployment.'
                : '<i class="fa-solid fa-circle-info"></i> Academic prototype. Medicine and prescription decisions must be verified; this system does not replace professional medical advice.';

            appMain.appendChild(footer);
        }


        const close = () => {
            body.classList.remove('nav-open');

            const menuButton = $('#menuBtn');

            if (menuButton) {
                menuButton.setAttribute(
                    'aria-expanded',
                    'false'
                );
            }
        };


        $('#menuBtn')?.addEventListener('click', () => {
            const open = body.classList.toggle('nav-open');

            $('#menuBtn').setAttribute(
                'aria-expanded',
                String(open)
            );
        });

        $('#sidebarClose')?.addEventListener('click', close);
        $('#sidebarBackdrop')?.addEventListener('click', close);


        $('#logoutBtn')?.addEventListener('click', async () => {

            const confirmed = await Modal.confirm({
                title: 'Log out?',
                message: 'You will be returned to the login page.',
                confirmText: 'Log out',
                icon: 'fa-right-from-bracket'
            });

            if (!confirmed) return;

            if (isAdmin) {
                // Retain the existing admin demo logout.
                Auth.adminLogout();
                return;
            }

            try {
                await fetch('/auth/logout', {
                    method: 'POST',
                    credentials: 'same-origin'
                });

            } catch (error) {
                console.error('Logout request failed:', error);
            }

            location.replace('/user/login');
        });


        if (!isAdmin) {
            Layout.refreshBadges();

            const welcomeTitle = $('#welcomeTitle');

            if (welcomeTitle) {
                welcomeTitle.textContent =
                    `${Util.greeting()}, ${name}!`;
            }
        }

        return true;
    },


    /* Cart badge will be connected to the server-side cart API later. */
   async refreshBadges() {

    const cartLink = document.querySelector(
        'a[href="/user/cart"]'
    );

    if (!cartLink) {
        return;
    }

    try {

        const response = await fetch(
            "/user/api/cart/summary",
            {
                credentials: "same-origin",
                cache: "no-store"
            }
        );

        if (!response.ok) {
            throw new Error("Cart summary unavailable.");
        }

        const data = await response.json();

        const quantity = Number(
            data.total_quantity || 0
        );

        let badge = cartLink.querySelector(
            ".live-cart-badge"
        );

        if (!badge) {

            badge = document.createElement("span");

            badge.className = "live-cart-badge";

            cartLink.appendChild(badge);
        }

        badge.textContent = quantity > 99
            ? "99+"
            : String(quantity);

        badge.hidden = quantity === 0;

        badge.title = `${quantity} units in your cart`;

    } catch (error) {

        const badge = cartLink.querySelector(
            ".live-cart-badge"
        );

        if (badge) {
            badge.hidden = true;
        }

        console.warn(
            "Cart badge refresh failed:",
            error
        );
    }
}
};


/* --------------------------- App bootstrap --------------------------- */

const App = {
    queue: [],

    /* Register page code: App.page('dashboard', fn) runs only on that page ('*' = every page). */
    page(name, fn) {
        App.queue.push([name, fn]);
    },


    async run() {
        const page = document.body.dataset.page;

        // Short branded loading animation.
        const loader = document.createElement('div');

        loader.className = 'page-loader';

        loader.innerHTML =
            '<div class="loader-ring"></div><i class="fa-solid fa-capsules"></i>';

        document.body.appendChild(loader);

        setTimeout(() => {
            loader.classList.add('done');

            setTimeout(() => loader.remove(), 350);
        }, 280);


        // Legacy database checks.
// These only run if the old frontend DB object exists.

if (typeof DB !== "undefined" && DB) {

    if (DB.unavailable) {
        Toast.show(
            "Browser storage is unavailable.",
            "warning"
        );
    }

    if (DB.catalogMissing) {
        Toast.show(
            "Legacy medicine catalogue is unavailable.",
            "warning"
        );
    }

    if (DB.migrated) {
        Toast.show(
            "Medicine catalogue updated.",
            "success"
        );
    }

    if (Array.isArray(DB.repaired) && DB.repaired.length) {
        Toast.show(
            "Some legacy demo data was repaired.",
            "warning"
        );
    }
}


        window.addEventListener('db-error', () => {
            Toast.show(
                'Could not save legacy demo data in browser storage.',
                'error',
                6000
            );
        });


        // Wait for the server session check before running page-specific code.
        const layoutReady = await Layout.init();

        if (layoutReady === false) return;


        App.queue.forEach(([registeredPage, fn]) => {

            if (
                registeredPage === page ||
                registeredPage === '*'
            ) {
                try {
                    fn();

                } catch (e) {
                    console.error(
                        '[page error]',
                        registeredPage,
                        e
                    );

                    Toast.show(
                        'Something went wrong loading this page. See the browser console for details.',
                        'error'
                    );
                }
            }
        });
    }
};


document.addEventListener('DOMContentLoaded', () => {
    App.run();
});


/* --------------------------- Smooth page transitions --------------------------- */

document.addEventListener('click', (e) => {

    const a = e.target.closest('a[href]');

    if (
        !a ||
        e.defaultPrevented ||
        e.button ||
        e.metaKey ||
        e.ctrlKey ||
        e.shiftKey ||
        a.target ||
        a.hasAttribute('download')
    ) {
        return;
    }

    const h = a.getAttribute('href');

    if (
        !h ||
        h.startsWith('#') ||
        /^(https?:|mailto:|tel:|javascript:)/.test(h)
    ) {
        return;
    }

    e.preventDefault();

    document.body.classList.add('page-leave');

    setTimeout(() => {
        location.href = a.href;
    }, 130);
});


window.addEventListener('pageshow', () => {
    document.body.classList.remove('page-leave');
});


/* --------------------------- Landing page: mobile menu + footer year --------------------------- */

App.page('landing', () => {

    const btn = $('#navToggle');
    const nav = $('#landingNav');

    if (btn && nav) {

        btn.addEventListener('click', () => {

            const open = nav.classList.toggle('open');

            btn.setAttribute(
                'aria-expanded',
                String(open)
            );
        });


        $$('#landingNav a').forEach(a => {
            a.addEventListener('click', () => {
                nav.classList.remove('open');
            });
        });
    }


    const year = $('#year');

    if (year) {
        year.textContent = new Date().getFullYear();
    }


    // Preserve old demo stats only on pages where the legacy DB layer exists.
    if (
        typeof DB !== 'undefined' &&
        DB &&
        typeof DB.list === 'function'
    ) {
        const set = (id, value) => {
            const el = document.getElementById(id);

            if (el) {
                el.textContent = value;
            }
        };

        set('statMeds', DB.list('meds').length);
        set('statOrders', DB.list('orders').length);
    }
});



/* Live backend cart synchronization */

document.addEventListener("DOMContentLoaded", () => {

    setTimeout(() => {
        Layout.refreshBadges();
    }, 1000);

    setInterval(() => {

        if (!document.hidden) {
            Layout.refreshBadges();
        }

    }, 60000);

});

window.addEventListener("focus", () => {

    Layout.refreshBadges();

});