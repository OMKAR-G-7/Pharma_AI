/* =====================================================================
   cart.js — Shopping cart (per user, saved in pharma_cart) and the
   Order Summary / checkout page. Payments are SIMULATED.
   ===================================================================== */
const Cart = {
  uid() { const u = Auth.current(); return u ? u.id : null; },
  raw() { return (DB.read(KEYS.cart, {})[Cart.uid()]) || []; },
  save(items) {
    const all = DB.read(KEYS.cart, {}); all[Cart.uid()] = items;
    DB.write(KEYS.cart, all); Layout.refreshBadges();
  },
  count() { return Cart.raw().reduce((s, i) => s + i.qty, 0); },
  clear() { Cart.save([]); },
  /* Adds qty units, never exceeding current stock. */
  add(medId, qty = 1) {
    const m = DB.list('meds').find(x => x.id === medId);
    if (!m) return { ok: false, error: 'This medicine is no longer available.' };
    if (m.stock <= 0) return { ok: false, error: m.name + ' is out of stock.' };
    const items = Cart.raw(), it = items.find(i => i.medId === medId), have = it ? it.qty : 0;
    if (have + qty > m.stock) return { ok: false, error: `Only ${m.stock} unit(s) of ${m.name} in stock` + (have ? ` (you already have ${have} in your cart).` : '.') };
    if (it) it.qty += qty; else items.push({ medId, qty });
    Cart.save(items);
    return { ok: true, med: m };
  },
  addWithToast(medId, qty = 1) {
    const r = Cart.add(medId, qty);
    if (r.ok) Toast.show(`${r.med.name} added to cart.` + (r.med.rx ? ' Prescription required at checkout.' : ''), 'success');
    else Toast.show(r.error, 'error');
    return r;
  },
  setQty(medId, qty) {
    const items = Cart.raw(), it = items.find(i => i.medId === medId); if (!it) return;
    it.qty = qty; Cart.save(items);
  },
  remove(medId) { Cart.save(Cart.raw().filter(i => i.medId !== medId)); },
  /* Cart lines joined with current catalogue data. Deleted medicines are dropped. */
  detailed() {
    const meds = DB.list('meds'), raw = Cart.raw(), out = [];
    raw.forEach(i => { const m = meds.find(x => x.id === i.medId); if (m) out.push({ ...m, qty: i.qty }); });
    if (out.length !== raw.length) Cart.save(raw.filter(i => meds.some(m => m.id === i.medId)));
    return out;
  },
  totals(lines, promoCode) {
    const subtotal = lines.reduce((s, l) => s + l.price * l.qty, 0);
    const delivery = subtotal === 0 ? 0 : (subtotal >= FREE_DELIVERY_ABOVE ? 0 : DELIVERY_FEE);
    const p = PROMO_CODES[promoCode];
    const discount = p ? Math.round(subtotal * p.percent / 100) : 0;
    const r2 = (n) => Math.round(n * 100) / 100;
    return { subtotal: r2(subtotal), delivery, discount, total: r2(subtotal + delivery - discount) };
  }
};

/* ------------------------- Order Summary page ------------------------- */
App.page('order-summary', () => {
  const user = Auth.current();
  let promo = '';
  const list = $('#cartList'), form = $('#addressForm');
  const f = { name: $('#a_name'), phone: $('#a_phone'), line: $('#a_line'), city: $('#a_city'), pin: $('#a_pin') };
  f.name.value = user.name; f.phone.value = user.phone || '';
  f.line.value = user.address?.line || ''; f.city.value = user.address?.city || ''; f.pin.value = user.address?.pincode || '';

  function render() {
    const lines = Cart.detailed();
    $('#emptyCart').hidden = lines.length > 0;
    $('#cartLayout').hidden = lines.length === 0;
    if (!lines.length) { $('#emptyCart').innerHTML = Util.emptyState({ icon: 'fa-cart-shopping', title: 'Your cart is empty', text: 'Add medicines from the catalogue to start an order.', action: '<a class="btn btn-primary" href="medicine-search.html"><i class="fa-solid fa-magnifying-glass"></i> Find medicines</a>' }); return; }
    list.innerHTML = lines.map(l => {
      const over = l.qty > l.stock;
      return `<div class="cart-item" data-id="${esc(l.id)}">
        <div class="mini ${Meds.catClass(l.category)}"><i class="fa-solid ${esc(l.icon)}"></i></div>
        <div><strong>${esc(l.name)}</strong><small>${esc(Meds.sub(l))} · ${Util.money(l.price)} each</small>
          ${l.rx ? '<span class="badge rx-tag mt-1"><i class="fa-solid fa-file-prescription"></i> Rx required</span> ' : ''}
          ${over ? `<span class="badge badge-error mt-1">Only ${l.stock} in stock</span>` : ''}</div>
        <div class="qty"><button type="button" data-act="dec" aria-label="Decrease quantity" ${l.qty <= 1 ? 'disabled' : ''}>&minus;</button><span aria-live="polite">${l.qty}</span><button type="button" data-act="inc" aria-label="Increase quantity" ${l.qty >= l.stock ? 'disabled' : ''}>+</button></div>
        <strong class="line-total">${Util.money(l.price * l.qty)}</strong>
        <button type="button" class="icon-btn sm" data-act="remove" aria-label="Remove ${esc(l.name)}"><i class="fa-solid fa-trash"></i></button></div>`;
    }).join('');
    const t = Cart.totals(lines, promo);
    $('#summary').innerHTML = `
      <div class="summary-row"><span>Subtotal (${lines.reduce((s, l) => s + l.qty, 0)} items)</span><span>${Util.money(t.subtotal)}</span></div>
      <div class="summary-row"><span>Delivery ${t.delivery === 0 ? '<small class="text-muted">(free above ' + Util.money(FREE_DELIVERY_ABOVE) + ')</small>' : ''}</span><span>${t.delivery === 0 ? 'FREE' : Util.money(t.delivery)}</span></div>
      <div class="summary-row"><span>Discount ${promo ? `<span class="badge badge-success">${esc(promo)}</span>` : ''}</span><span class="neg">${t.discount ? '−' + Util.money(t.discount) : '—'}</span></div>
      <div class="summary-row total"><span>Total</span><span>${Util.money(t.total)}</span></div>`;
    // Prescription notice
    const rxLines = lines.filter(l => l.rx), box = $('#rxNotice');
    if (rxLines.length) {
      const ok = Orders.hasApprovedRx(user.id);
      box.hidden = false;
      box.className = 'alert ' + (ok ? 'alert-success' : 'alert-warning');
      box.innerHTML = `<i class="fa-solid ${ok ? 'fa-circle-check' : 'fa-triangle-exclamation'}"></i><div><strong>Prescription medicines in cart:</strong> ${esc(rxLines.map(l => l.name).join(', '))}.<br>${ok ? 'You have a prescription marked Approved in this demo.' : 'Checkout is blocked until you have an approved prescription. <a href="upload-prescription.html">Upload a prescription</a>.'}</div>`;
    } else box.hidden = true;
  }

  list.addEventListener('click', async (e) => {
    const b = e.target.closest('[data-act]'); if (!b) return;
    const id = b.closest('.cart-item').dataset.id, line = Cart.detailed().find(l => l.id === id); if (!line) return;
    if (b.dataset.act === 'inc') { if (line.qty < line.stock) Cart.setQty(id, line.qty + 1); else Toast.show('No more stock available.', 'warning'); }
    if (b.dataset.act === 'dec') Cart.setQty(id, Math.max(1, line.qty - 1));
    if (b.dataset.act === 'remove') { Cart.remove(id); Toast.show(line.name + ' removed from cart.', 'info'); }
    render();
  });
  $('#applyPromo').addEventListener('click', () => {
    const code = $('#promo').value.trim().toUpperCase();
    if (!code) { Toast.show('Enter a promo code first.', 'warning'); return; }
    if (!PROMO_CODES[code]) { promo = ''; Toast.show('Invalid promo code. Try HEALTH10.', 'error'); }
    else { promo = code; Toast.show(`Promo ${code} applied — ${PROMO_CODES[code].label}.`, 'success'); }
    render();
  });
  $('#clearCart').addEventListener('click', async () => {
    if (await Modal.confirm({ title: 'Clear cart?', message: 'All items will be removed from your cart.', confirmText: 'Clear cart', danger: true, icon: 'fa-trash' })) { Cart.clear(); render(); }
  });

  function validate() {
    Form.clear(form); let ok = true;
    if (f.name.value.trim().length < 3) { Form.error(f.name, 'Enter the recipient’s full name.'); ok = false; }
    if (!Form.isPhone(f.phone.value.trim())) { Form.error(f.phone, 'Enter a valid 10-digit mobile number.'); ok = false; }
    if (f.line.value.trim().length < 5) { Form.error(f.line, 'Enter your house/street address.'); ok = false; }
    if (f.city.value.trim().length < 2) { Form.error(f.city, 'Enter your city.'); ok = false; }
    if (!/^\d{6}$/.test(f.pin.value.trim())) { Form.error(f.pin, 'Enter a 6-digit PIN code.'); ok = false; }
    return ok;
  }

  $('#placeOrder').addEventListener('click', (e) => {
    const btn = e.currentTarget, lines = Cart.detailed();
    if (!lines.length) { Toast.show('Your cart is empty.', 'warning'); return; }
    if (!validate()) { Toast.show('Please fix the highlighted address fields.', 'error'); return; }
    const method = (document.querySelector('input[name=payment]:checked') || {}).value;
    if (!method) { Toast.show('Select a payment method.', 'warning'); return; }
    btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> Placing order…';
    setTimeout(() => {   // short delay to simulate processing
      const r = Orders.place({ user, lines, method, promo, address: { name: f.name.value.trim(), phone: f.phone.value.trim(), line: f.line.value.trim(), city: f.city.value.trim(), pincode: f.pin.value.trim() } });
      btn.disabled = false; btn.innerHTML = '<i class="fa-solid fa-lock"></i> Place order (simulated)';
      if (!r.ok) {
        if (r.code === 'rx') Modal.open({ title: 'Prescription required', body: `<div class="confirm-body"><span class="confirm-icon"><i class="fa-solid fa-file-prescription"></i></span><p>${esc(r.error)}</p></div>`, size: 'sm', buttons: [{ text: 'Close' }, { text: 'Upload prescription', cls: 'btn-primary', onClick: () => { location.href = 'upload-prescription.html'; return false; } }] });
        else if (r.code === 'stock') { Modal.open({ title: 'Stock changed', body: `<p>${esc(r.error)}</p><ul class="mt-1">${r.problems.map(p => `<li class="text-sm">• ${esc(p)}</li>`).join('')}</ul>`, size: 'sm', buttons: [{ text: 'Update cart', cls: 'btn-primary' }] }); render(); }
        else Toast.show(r.error, 'error');
        return;
      }
      render(); Layout.refreshBadges();
      const o = r.order;
      Modal.open({ title: 'Order confirmed', size: 'sm', body: `<div class="text-center"><div class="success-burst"><i class="fa-solid fa-check"></i></div>
          <h3>Thank you, ${esc(user.name.split(' ')[0])}!</h3><p class="text-muted">Your demo order has been placed.</p>
          <dl class="kv" style="text-align:left"><dt>Order ID</dt><dd>${esc(o.id)}</dd><dt>Total</dt><dd>${Util.money(o.total)}</dd><dt>Payment</dt><dd>${esc(o.payment.method)}</dd></dl>
          <p class="text-xs text-muted mt-2"><i class="fa-solid fa-flask"></i> Simulated order and payment — no money was charged and nothing was sent to a pharmacy.</p></div>`,
        buttons: [{ text: 'Keep shopping', onClick: () => { location.href = 'medicine-search.html'; return false; } }, { text: 'View my orders', cls: 'btn-primary', onClick: () => { location.href = 'order-history.html'; return false; } }] });
    }, 900);
  });
  render();
});
