/* =====================================================================
   admin.js — Admin portal: dashboard, inventory, orders, prescriptions.
   Reads/writes the SAME LocalStorage data as the customer portal, so
   inventory edits, order status changes and prescription decisions show
   up for customers immediately (in this browser).
   ===================================================================== */

/* ----------------------------- Admin dashboard ----------------------------- */
App.page('dashboard', () => {
  const orders = Orders.all(), meds = Meds.all(), rx = DB.list('rx');
  const billable = orders.filter(o => o.status !== 'Cancelled');
  const low = meds.filter(m => m.stock < m.minStock).sort((a, b) => a.stock - b.stock);
  const stats = [
    ['Total demo orders', orders.length, 'fa-clipboard-list', ''], ['Total medicines', meds.length, 'fa-pills', 'teal'],
    ['Low-stock medicines', low.length, 'fa-triangle-exclamation', 'red'], ['Pending orders', orders.filter(o => ['Placed', 'Processing'].includes(o.status)).length, 'fa-hourglass-half', 'amber'],
    ['Pending prescriptions', rx.filter(r => ['Uploaded', 'Under Review'].includes(r.status)).length, 'fa-file-prescription', 'amber'],
    ['Est. demo revenue', Util.money(billable.reduce((s, o) => s + o.total, 0)), 'fa-indian-rupee-sign', 'green']];
  $('#statGrid').innerHTML = stats.map(([l, v, ic, c]) => `<div class="stat"><span class="ic ${c}"><i class="fa-solid ${ic}"></i></span><div><strong>${v}</strong><span>${l}</span></div></div>`).join('');

  $('#recentOrders').innerHTML = orders.slice(0, 6).map(o => `<tr><td><strong>${esc(o.id)}</strong></td><td>${esc(o.customerName)}</td><td>${Util.date(o.date)}</td><td>${Util.money(o.total)}</td><td>${Orders.badge(o.status)}</td></tr>`).join('')
    || '<tr><td colspan="5">No orders yet.</td></tr>';

  $('#lowStock').innerHTML = low.length ? low.slice(0, 6).map(m => `<div class="row-item"><div class="mini ${Meds.catClass(m.category)}"><i class="fa-solid ${esc(m.icon)}"></i></div>
      <div class="grow"><strong>${esc(m.name)}</strong><small>${esc(m.id)} · minimum ${m.minStock}</small></div><span class="badge ${Meds.status(m).cls}">${m.stock <= 0 ? 'Out of stock' : m.stock + ' left'}</span></div>`).join('')
    : Util.emptyState({ icon: 'fa-circle-check', title: 'All stock levels healthy', text: 'No medicine is below its minimum level.' });

  // Order status summary + doughnut chart
  const colors = { Placed: '#2f80ed', Processing: '#f59e0b', Shipped: '#1a5fd0', Delivered: '#12a150', Cancelled: '#dc3545' };
  const counts = ORDER_STATUSES.map(s => orders.filter(o => o.status === s).length);
  $('#statusLegend').innerHTML = ORDER_STATUSES.map((s, i) => `<li><span><span class="dot" style="background:${colors[s]}"></span>${s}</span><strong>${counts[i]}</strong></li>`).join('');

  const noChart = (id) => { $(id).parentElement.innerHTML = '<div class="alert alert-warning"><i class="fa-solid fa-plug-circle-xmark"></i><div>Charts need the Chart.js CDN. Check your internet connection and reload.</div></div>'; };
  if (typeof Chart === 'undefined') { noChart('#statusChart'); noChart('#salesChart'); }
  else {
    new Chart($('#statusChart'), { type: 'doughnut', data: { labels: ORDER_STATUSES, datasets: [{ data: counts, backgroundColor: ORDER_STATUSES.map(s => colors[s]), borderWidth: 2 }] }, options: { maintainAspectRatio: false, cutout: '65%', plugins: { legend: { display: false } } } });
    let sales = null;
    const drawSales = (days) => {
      const labels = [], totals = [], key = (d) => d.toLocaleDateString('en-CA');
      for (let i = days - 1; i >= 0; i--) { const d = new Date(Date.now() - i * 864e5); labels.push(d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })); totals.push(billable.filter(o => key(new Date(o.date)) === key(d)).reduce((s, o) => s + o.total, 0)); }
      if (sales) sales.destroy();
      sales = new Chart($('#salesChart'), { type: 'bar', data: { labels, datasets: [{ label: 'Revenue (₹, demo)', data: totals, backgroundColor: 'rgba(26,95,208,.85)', borderRadius: 6 }] }, options: { maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { callback: v => '₹' + v } }, x: { grid: { display: false } } } } });
    };
    $('#range').addEventListener('change', (e) => drawSales(Number(e.target.value)));
    drawSales(Number($('#range').value));
  }

  if (typeof PHARMA_DB !== 'undefined') {
    const mt = PHARMA_DB.meta, sk = mt.skipped.length ? ` ${mt.skipped.length} product skipped (${esc(mt.skipped.map(x => x.name + ' – ' + x.reason).join('; '))}).` : '';
    $('#sourceNote').hidden = false;
    $('#sourceNote').innerHTML = `<i class="fa-solid fa-database"></i><div><strong>Catalogue source: ${esc(mt.source)}</strong> · ${mt.imported} medicines imported (prices in ₹).${sk} Stock uses demo values where the database has none. Re-run <code>tools/export_catalog.py</code> after changing the database.</div>`;
  }
  $('#resetDemo').addEventListener('click', async () => {
    if (await Modal.confirm({ title: 'Reset all demo data?', message: 'This restores the original sample medicines, users, orders, and prescriptions. Carts and any accounts you registered will be lost.', confirmText: 'Reset demo data', danger: true, icon: 'fa-rotate-left' })) {
      DB.reset(); Toast.show('Demo data restored to its original state.', 'success'); setTimeout(() => location.reload(), 700);
    }
  });
});

/* --------------------------------- Inventory --------------------------------- */
App.page('inventory', () => {
  const body = $('#invBody'), qEl = $('#q'), catEl = $('#cat'), lowEl = $('#lowOnly'), sortEl = $('#sort');
  CATEGORIES.forEach(c => catEl.insertAdjacentHTML('beforeend', `<option>${esc(c)}</option>`));

  function render() {
    const all = Meds.all(), q = qEl.value.trim().toLowerCase();
    let list = all.filter(m => (!q || (m.name + m.generic + m.id).toLowerCase().includes(q)) && (!catEl.value || m.category === catEl.value) && (!lowEl.checked || m.stock < m.minStock));
    const [k, dir] = sortEl.value.split('-'), d = dir === 'desc' ? -1 : 1;
    list.sort((a, b) => (k === 'name' ? a.name.localeCompare(b.name) : k === 'id' ? a.id.localeCompare(b.id) : a[k] - b[k]) * d);
    const lowCount = all.filter(m => m.stock < m.minStock).length;
    $('#lowBanner').hidden = lowCount === 0;
    $('#lowBanner').querySelector('span').textContent = `${lowCount} medicine${lowCount === 1 ? ' is' : 's are'} below the minimum stock level.`;
    $('#count').textContent = `${list.length} of ${all.length} medicines`;
    body.innerHTML = list.length ? list.map(m => { const s = Meds.status(m);
      return `<tr data-id="${esc(m.id)}" class="${s.key === 'out' ? 'row-out' : s.key === 'low' ? 'row-low' : ''}">
        <td><div class="cell-name"><span class="mini ${Meds.catClass(m.category)}"><i class="fa-solid ${esc(m.icon)}"></i></span><div><strong>${esc(m.name)}</strong><small>${esc([m.generic || (m.pzn ? 'PZN ' + m.pzn : ''), m.strength].filter(Boolean).join(' · '))}</small></div></div></td>
        <td>${esc(m.id)}</td><td>${esc(m.category)}</td>
        <td><input type="number" min="0.01" step="0.01" value="${m.price}" data-f="price" aria-label="Price of ${esc(m.name)}"></td>
        <td><input type="number" min="0" step="1" value="${m.stock}" data-f="stock" aria-label="Stock of ${esc(m.name)}"></td>
        <td>${m.minStock}</td><td>${m.rx ? '<span class="badge rx-tag">Rx</span>' : '<span class="badge badge-muted">OTC</span>'}</td>
        <td><span class="badge ${s.cls}">${s.key !== 'in' ? '<i class="fa-solid fa-triangle-exclamation"></i> ' : ''}${s.label}</span></td>
        <td><div class="flex gap-1"><button type="button" class="icon-btn sm" data-act="edit" aria-label="Edit ${esc(m.name)}"><i class="fa-solid fa-pen"></i></button><button type="button" class="icon-btn sm" data-act="del" aria-label="Delete ${esc(m.name)}" style="color:var(--error)"><i class="fa-solid fa-trash"></i></button></div></td></tr>`; }).join('')
      : `<tr><td colspan="9">${Util.emptyState({ icon: 'fa-magnifying-glass', title: 'No medicines found', text: 'Adjust the search or filters.' })}</td></tr>`;
  }

  /* Add / edit modal with validation */
  function openForm(med) {
    const isNew = !med; med = med || { name: '', generic: '', category: CATEGORIES[0], strength: '', pack: '', price: '', stock: '', minStock: 10, rx: false, desc: '' };
    const nextNum = Meds.all().reduce((m, x) => Math.max(m, parseInt(x.id.split('-')[1], 10) || 0), 0) + 1;
    const id = isNew ? 'MED-' + String(nextNum).padStart(3, '0') : med.id;
    const f = (lbl, name, val, type = 'text', extra = '', req = true) => `<div class="field"><label for="f_${name}">${lbl} ${req ? '<span class="req">*</span>' : '<span class="text-muted">(optional)</span>'}</label><input type="${type}" id="f_${name}" value="${esc(val)}" ${extra}></div>`;
    const box = Modal.open({ title: isNew ? 'Add new medicine' : 'Edit ' + med.name, size: 'lg', body: `<form id="medForm" novalidate>
      <div class="form-row"><div class="field"><label>Medicine ID</label><input type="text" value="${esc(id)}" disabled></div>
        <div class="field"><label for="f_category">Category <span class="req">*</span></label><select id="f_category">${CATEGORIES.map(c => `<option ${c === med.category ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></div></div>
      <div class="form-row">${f('Medicine name', 'name', med.name)}${f('Generic name', 'generic', med.generic, 'text', '', false)}</div>
      <div class="form-row">${f('Strength', 'strength', med.strength, 'text', '', false)}${f('Pack size', 'pack', med.pack)}</div>
      <div class="form-row">${f('Price (₹)', 'price', med.price, 'number', 'min="0.01" step="0.01"')}${f('Stock quantity', 'stock', med.stock, 'number', 'min="0" step="1"')}</div>
      ${f('Minimum stock level', 'minStock', med.minStock, 'number', 'min="0" step="1"')}
      <div class="field"><label for="f_desc">Description</label><textarea id="f_desc" rows="3">${esc(med.desc || '')}</textarea></div>
      <label class="check"><input type="checkbox" id="f_rx" ${med.rx ? 'checked' : ''}> Prescription required (customers need an approved prescription to check out)</label></form>`,
      buttons: [{ text: 'Cancel' }, { text: isNew ? 'Add medicine' : 'Save changes', cls: 'btn-primary', icon: 'fa-floppy-disk', onClick: () => save() }] });
    const g = (n) => $('#f_' + n, box);
    function save() {
      const form = $('#medForm', box); Form.clear(form); let ok = true;
      ['name', 'pack'].forEach(n => { if (!g(n).value.trim()) { Form.error(g(n), 'Required.'); ok = false; } });
      const num = (n, min, max) => { const v = Number(g(n).value); if (g(n).value === '' || !Number.isInteger(v) || v < min || (max && v > max)) { Form.error(g(n), `Enter a whole number${max ? ` from ${min} to ${max}` : ` ≥ ${min}`}.`); ok = false; } return v; };
      const priceV = Number(g('price').value); if (!(priceV > 0)) { Form.error(g('price'), 'Enter a price greater than 0.'); ok = false; }
      const price = Math.round(priceV * 100) / 100, stock = num('stock', 0), minStock = num('minStock', 0);
      if (!ok) return false;
      const meds = Meds.all();
      if (meds.some(m => m.id !== id && m.name.toLowerCase() === g('name').value.trim().toLowerCase() && m.strength.toLowerCase() === g('strength').value.trim().toLowerCase())) { Form.error(g('name'), 'A medicine with this name and strength already exists.'); return false; }
      const iconByCat = { 'Pain Relief': 'fa-tablets', 'Vitamins': 'fa-bottle-droplet', 'First Aid': 'fa-bandage', 'Personal Care': 'fa-hands-bubbles', 'Digestive Care': 'fa-capsules', 'Cold & Allergy': 'fa-wind', 'Eye Care': 'fa-eye-dropper', 'Health & Wellness': 'fa-heart-pulse' };
      const data = { id, name: g('name').value.trim(), generic: g('generic').value.trim(), category: g('category').value, strength: g('strength').value.trim(), pack: g('pack').value.trim(), price, stock, minStock, rx: g('rx').checked, desc: g('desc').value.trim() || 'No description provided.', icon: isNew ? (iconByCat[g('category').value] || 'fa-tablets') : med.icon, pzn: med.pzn || '' };
      if (isNew) meds.push(data); else Object.assign(meds.find(m => m.id === id), data);
      DB.save('meds', meds); Toast.show(isNew ? `${data.name} added to inventory.` : `${data.name} updated.`, 'success'); render();
    }
  }

  $('#addBtn').addEventListener('click', () => openForm(null));
  [qEl].forEach(el => el.addEventListener('input', Util.debounce(render, 200)));
  [catEl, lowEl, sortEl].forEach(el => el.addEventListener('change', render));
  $('#showLow').addEventListener('click', () => { lowEl.checked = true; render(); });
  body.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-act]'); if (!b) return;
    const id = b.closest('tr').dataset.id, m = Meds.get(id); if (!m) return;
    if (b.dataset.act === 'edit') openForm(m);
    if (b.dataset.act === 'del' && await Modal.confirm({ title: 'Delete medicine?', message: `<strong>${esc(m.name)}</strong> (${esc(m.id)}) will be removed from the catalogue. Existing order history keeps its record.`, confirmText: 'Delete', danger: true, icon: 'fa-trash' })) {
      DB.save('meds', Meds.all().filter(x => x.id !== id)); Toast.show(m.name + ' deleted.', 'success'); render();
    }
  });
  /* Inline price / stock edits save as soon as the field loses focus */
  body.addEventListener('change', (e) => {
    const inp = e.target.closest('input[data-f]'); if (!inp) return;
    const meds = Meds.all(), m = meds.find(x => x.id === inp.closest('tr').dataset.id), v = Number(inp.value), f = inp.dataset.f;
    const bad = inp.value === '' || (f === 'price' ? !(v > 0) : (!Number.isInteger(v) || v < 0));
    if (bad) { Toast.show(f === 'price' ? 'Enter a price greater than 0.' : 'Enter a whole number (0 or more) for stock.', 'error'); render(); return; }
    m[f] = f === 'price' ? Math.round(v * 100) / 100 : v; DB.save('meds', meds);
    Toast.show(`${m.name}: ${f} updated to ${f === 'price' ? Util.money(v) : v}.` + (f === 'stock' && v < m.minStock ? ' Low-stock warning!' : ''), f === 'stock' && v < m.minStock ? 'warning' : 'success'); render();
  });
  render();
});

/* ---------------------------------- Orders ---------------------------------- */
App.page('orders', () => {
  const body = $('#ordBody'), qEl = $('#q'); let filter = 'All';
  $('#statusChips').innerHTML = ['All', ...ORDER_STATUSES].map(s => `<button type="button" class="fchip ${s === 'All' ? 'active' : ''}" data-s="${s}">${s}</button>`).join('');
  function render() {
    const q = qEl.value.trim().toLowerCase();
    const list = Orders.all().filter(o => (filter === 'All' || o.status === filter) && (!q || (o.id + o.customerName + o.customerEmail).toLowerCase().includes(q)));
    $$('#statusChips .fchip').forEach(c => c.classList.toggle('active', c.dataset.s === filter));
    $('#count').textContent = `${list.length} order${list.length === 1 ? '' : 's'} · ${Util.money(list.filter(o => o.status !== 'Cancelled').reduce((s, o) => s + o.total, 0))} (excl. cancelled)`;
    body.innerHTML = list.length ? list.map(o => `<tr data-id="${esc(o.id)}"><td><strong>${esc(o.id)}</strong></td><td>${esc(o.customerName)}<small class="text-muted" style="display:block">${esc(o.customerEmail || '')}</small></td><td>${Util.date(o.date)}</td>
      <td style="max-width:240px"><span class="text-sm">${esc(Orders.itemsText(o))}</span></td><td><strong>${Util.money(o.total)}</strong></td>
      <td><span class="text-xs text-muted" style="display:block">${esc(o.payment.method)}</span>${Orders.payBadge(o.payment.status)}</td>
      <td><select data-act="status" aria-label="Status of ${esc(o.id)}" ${o.status === 'Cancelled' ? 'disabled' : ''} style="min-width:130px">${ORDER_STATUSES.map(s => `<option ${s === o.status ? 'selected' : ''}>${s}</option>`).join('')}</select></td>
      <td><button type="button" class="btn btn-outline btn-sm" data-act="view"><i class="fa-solid fa-eye"></i> View</button></td></tr>`).join('')
      : `<tr><td colspan="8">${Util.emptyState({ icon: 'fa-clipboard-list', title: 'No orders found', text: 'Orders placed by customers appear here.' })}</td></tr>`;
  }
  $('#statusChips').addEventListener('click', (e) => { const c = e.target.closest('[data-s]'); if (c) { filter = c.dataset.s; render(); } });
  qEl.addEventListener('input', Util.debounce(render, 200));
  body.addEventListener('click', (e) => { const b = e.target.closest('[data-act=view]'); if (b) Orders.openDetails(b.closest('tr').dataset.id); });
  body.addEventListener('change', async (e) => {
    const sel = e.target.closest('[data-act=status]'); if (!sel) return;
    const id = sel.closest('tr').dataset.id, next = sel.value;
    if (next === 'Cancelled' && !(await Modal.confirm({ title: 'Cancel this order?', message: `${esc(id)} will be cancelled, stock will be returned to inventory and this cannot be undone.`, confirmText: 'Cancel order', danger: true, icon: 'fa-ban' }))) { render(); return; }
    const r = Orders.setStatus(id, next);
    Toast.show(r.ok ? `${id} is now ${next}. The customer will see this in their order history.` : r.error, r.ok ? 'success' : 'error'); render();
  });
  render();
});

/* ------------------------------- Prescriptions ------------------------------- */
App.page('prescriptions', () => {
  const grid = $('#rxGrid'); let filter = 'All';
  $('#statusChips').innerHTML = ['All', ...RX_STATUSES].map(s => `<button type="button" class="fchip ${s === 'All' ? 'active' : ''}" data-s="${s}">${s}</button>`).join('');
  const update = (id, patch) => { const all = DB.list('rx'), r = all.find(x => x.id === id); Object.assign(r, patch); DB.save('rx', all); render(); };

  function render() {
    const users = DB.list('users'), all = DB.list('rx').sort((a, b) => new Date(b.uploadedAt) - new Date(a.uploadedAt));
    const list = all.filter(r => filter === 'All' || r.status === filter);
    $$('#statusChips .fchip').forEach(c => c.classList.toggle('active', c.dataset.s === filter));
    $('#count').textContent = `${list.length} prescription${list.length === 1 ? '' : 's'} · ${all.filter(r => ['Uploaded', 'Under Review'].includes(r.status)).length} pending`;
    grid.innerHTML = list.length ? list.map(r => {
      const u = users.find(x => x.id === r.userId) || {}, pending = ['Uploaded', 'Under Review'].includes(r.status);
      return `<article class="card" data-id="${esc(r.id)}">
        <div class="flex between center wrap gap-1"><strong>${esc(r.id)}</strong><span class="badge ${RX_BADGE[r.status]}">${esc(r.status)}</span></div>
        <div class="rx-prev" ${r.preview ? 'data-act="zoom" style="cursor:zoom-in"' : ''}>${r.preview ? `<img src="${r.preview}" alt="Prescription ${esc(r.id)}">` : `<div><i class="fa-solid ${r.fileType === 'application/pdf' ? 'fa-file-pdf' : 'fa-file-image'}"></i>No image preview<br>stored for this file</div>`}</div>
        <dl class="kv"><dt>Customer</dt><dd>${esc(u.name || r.userName)}</dd><dt>Contact</dt><dd>${esc(u.email || '—')}${u.phone ? ' · ' + esc(u.phone) : ''}</dd><dt>File</dt><dd>${esc(r.fileName)} (${Util.fileSize(r.size)})</dd><dt>Uploaded</dt><dd>${Util.dateTime(r.uploadedAt)}</dd>${r.notes ? `<dt>Customer note</dt><dd>${esc(r.notes)}</dd>` : ''}${r.reviewedAt ? `<dt>Reviewed</dt><dd>${Util.dateTime(r.reviewedAt)}</dd>` : ''}</dl>
        ${r.status === 'Rejected' ? `<div class="reject-box"><strong>Rejection reason:</strong> ${esc(r.reason)}</div>` : ''}
        ${pending ? `<div class="field mt-2 mb-0"><label for="rr-${esc(r.id)}">Reason for rejection <span class="text-muted">(required to reject)</span></label><textarea id="rr-${esc(r.id)}" rows="2" placeholder="e.g. Image is unclear or doctor’s signature is missing"></textarea></div>
          <div class="flex gap-1 wrap mt-2">${r.status === 'Uploaded' ? '<button type="button" class="btn btn-outline btn-sm" data-act="review"><i class="fa-solid fa-magnifying-glass"></i> Start review</button>' : ''}
          <button type="button" class="btn btn-success btn-sm" data-act="approve"><i class="fa-solid fa-check"></i> Approve</button><button type="button" class="btn btn-danger btn-sm" data-act="reject"><i class="fa-solid fa-xmark"></i> Reject</button></div>`
          : '<div class="mt-2"><button type="button" class="btn btn-ghost btn-sm" data-act="reopen"><i class="fa-solid fa-rotate-left"></i> Reopen for review</button></div>'}</article>`; }).join('')
      : Util.emptyState({ icon: 'fa-file-circle-question', title: 'No prescriptions here', text: 'Prescriptions uploaded by customers will appear in this queue.' });
  }
  $('#statusChips').addEventListener('click', (e) => { const c = e.target.closest('[data-s]'); if (c) { filter = c.dataset.s; render(); } });
  grid.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-act]'); if (!b) return;
    const card = b.closest('.card'), id = card.dataset.id, r = DB.list('rx').find(x => x.id === id), now = new Date().toISOString();
    switch (b.dataset.act) {
      case 'zoom': Modal.open({ title: 'Prescription ' + id, size: 'lg', body: `<img src="${r.preview}" alt="" style="width:100%;border-radius:12px">` }); break;
      case 'review': update(id, { status: 'Under Review' }); Toast.show(id + ' is now under review.', 'info'); break;
      case 'approve':
        if (await Modal.confirm({ title: 'Approve prescription?', message: `Mark <strong>${esc(id)}</strong> as approved for <strong>${esc(r.userName)}</strong>.<br><br><small>Demo only — this is not real medical authorisation. In a real pharmacy a registered pharmacist must verify the prescription.</small>`, confirmText: 'Approve', icon: 'fa-file-circle-check' })) { update(id, { status: 'Approved', reason: '', reviewedAt: now }); Toast.show(id + ' approved. The customer can now check out Rx items.', 'success'); }
        break;
      case 'reject': {
        const reason = $('textarea', card).value.trim();
        if (reason.length < 5) { Form.error($('textarea', card), 'Please enter a reason (at least 5 characters).'); $('textarea', card).focus(); return; }
        update(id, { status: 'Rejected', reason, reviewedAt: now }); Toast.show(id + ' rejected. The customer will see your reason.', 'warning'); break;
      }
      case 'reopen': update(id, { status: 'Under Review', reason: '', reviewedAt: null }); Toast.show(id + ' reopened for review.', 'info'); break;
    }
  });
  render();
});
