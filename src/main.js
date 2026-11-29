import './style.css'
import {
  addHistory,
  deleteItem,
  insertItem,
  loadAll,
  savePurse,
  subscribe,
  takeQuantity,
  updateItem,
} from './db.js'
import {
  InputError,
  coinWeightCents,
  coinsToken,
  copper,
  formatAmount,
  formatCoins,
  makeCoins,
  normalizeFlags,
  parseActor,
  parseDecimal,
  parseIntField,
  parseName,
  parseNotes,
  splitCoins,
} from './logic.js'
import {
  describeChanges,
  formatWhen,
  summaryAdd,
  summaryCoins,
  summaryDelete,
  summaryEdit,
  summarySplit,
  summaryTake,
} from './text.js'

const WHO_KEY = 'inventari-qui'
const QUANTITY_MESSAGE = 'La quantitat ha de ser un enter entre 1 i 9999.'
const COIN_MESSAGE = 'Les monedes han de ser enters entre 0 i 1000000.'
const PLAYERS_MESSAGE = 'El nombre de jugadors ha de ser un enter entre 1 i 20.'

const state = {
  items: [],
  purse: makeCoins(),
  history: [],
  loading: true,
  error: '',
  flash: '',
  busy: false,
  formError: '',
  formDraft: null,
  preview: null,
}

const main = document.getElementById('contingut')
const whoInput = document.getElementById('who')
whoInput.value = localStorage.getItem(WHO_KEY) || ''

document.getElementById('who-form').addEventListener('submit', (event) => {
  event.preventDefault()
  try {
    rememberWho()
    state.flash = 'Nom desat en aquest navegador.'
    state.error = ''
    render()
  } catch (error) {
    state.error = messageOf(error)
    render()
  }
})

main.addEventListener('submit', (event) => {
  const form = event.target
  if (!(form instanceof HTMLFormElement)) return
  event.preventDefault()
  const kind = form.dataset.form
  if (kind === 'take') onTake(form)
  else if (kind === 'item') onSaveItem(form)
  else if (kind === 'delete') onDelete(form)
  else if (kind === 'coins') onSaveCoins(form)
  else if (kind === 'split') onSplit(form, event.submitter)
})

main.addEventListener('click', (event) => {
  const button = event.target.closest('[data-action="retry"]')
  if (button) load({ force: true })
})

let navigating = false
let reloadTimer = 0

window.addEventListener('hashchange', () => {
  if (navigating) {
    navigating = false
    return
  }
  state.flash = ''
  state.formError = ''
  state.formDraft = null
  state.preview = null
  render()
})

subscribe(
  () => load(),
  (status) => {
    document.getElementById('live').hidden = status !== 'SUBSCRIBED'
  },
)

load({ force: true })

function rememberWho() {
  const who = parseActor(whoInput.value)
  localStorage.setItem(WHO_KEY, who)
  whoInput.value = who
  return who
}

function route() {
  const parts = (location.hash.replace(/^#/, '') || '/').split('/').filter(Boolean)
  if (parts[0] === 'monedes') return { name: 'coins' }
  if (parts[0] === 'repartir') return { name: 'split' }
  if (parts[0] === 'historial') return { name: 'history' }
  if (parts[0] === 'nou') return { name: 'form', id: null }
  if (parts[0] === 'editar') return { name: 'form', id: Number(parts[1]) }
  if (parts[0] === 'eliminar') return { name: 'delete', id: Number(parts[1]) }
  return { name: 'items' }
}

function load(options = {}) {
  clearTimeout(reloadTimer)
  reloadTimer = setTimeout(() => loadNow(options), options.force ? 0 : 120)
}

async function loadNow({ force = false } = {}) {
  const active = document.activeElement
  const editing = !force && active?.closest?.('#contingut') && /^(INPUT|TEXTAREA)$/.test(active.tagName)
  try {
    const data = await loadAll()
    state.items = data.items
    state.purse = data.purse
    state.history = data.history
    state.loading = false
    if (!editing) render()
  } catch (error) {
    state.loading = false
    state.error = 'No s\'ha pogut carregar l\'inventari. Torna-ho a provar.'
    console.error(error)
    if (!editing) render()
  }
}

function render() {
  const current = route()
  const y = window.scrollY
  main.innerHTML = view(current)
  document.querySelectorAll('.tabs a').forEach((link) => {
    const section = current.name === 'form' || current.name === 'delete' ? 'items' : current.name === 'split' ? 'coins' : current.name
    if (link.dataset.nav === section) link.setAttribute('aria-current', 'page')
    else link.removeAttribute('aria-current')
  })
  const titles = {
    items: 'Objectes',
    coins: 'Monedes',
    split: 'Repartir',
    history: 'Historial',
    form: current.id ? 'Editar objecte' : 'Afegir objecte',
    delete: 'Eliminar',
  }
  document.title = `${titles[current.name] || 'Inventari'} · La party`
  window.scrollTo(0, y)
}

function view(current) {
  if (state.loading) return '<p class="empty">Carregant l\'inventari…</p>'
  const banner = `${state.error ? `<p class="error" role="alert">${esc(state.error)}</p>` : ''}${state.flash ? `<p class="flash" role="status">${esc(state.flash)}</p>` : ''}`
  if (current.name === 'coins') return banner + coinsView()
  if (current.name === 'split') return banner + splitView()
  if (current.name === 'history') return banner + historyView()
  if (current.name === 'form') return banner + itemForm(current.id)
  if (current.name === 'delete') return banner + deleteView(current.id)
  return banner + itemsView()
}

function coinsChips(coins) {
  return `<ul class="coins">
    <li><abbr title="peces de coure">CP</abbr> ${coins.cp}</li>
    <li><abbr title="peces de plata">SP</abbr> ${coins.sp}</li>
    <li><abbr title="peces d'electrum">EP</abbr> ${coins.ep}</li>
    <li><abbr title="peces d'or">GP</abbr> ${coins.gp}</li>
    <li><abbr title="peces de platí">PP</abbr> ${coins.pp}</li>
  </ul>`
}

function totalLine(cents) {
  return `<p class="total"><span class="vh">Total de la party: </span>${esc(formatAmount(cents))} <abbr title="peces d'or">GP</abbr></p>`
}

function itemsView() {
  const itemWeight = state.items.reduce((sum, item) => sum + item.weightCents * item.quantity, 0)
  const itemValue = state.items.reduce((sum, item) => sum + item.valueCents * item.quantity, 0)
  const moneyWeight = coinWeightCents(state.purse)
  const cards = state.items.length
    ? `<div class="stack-list">${state.items.map(itemCard).join('')}</div>`
    : '<p class="empty">L\'inventari és buit. Quan caigui botí, afegiu-lo aquí.</p>'
  return `<section class="summary">
      ${totalLine(copper(state.purse))}
      ${coinsChips(state.purse)}
      <p class="meta">Valor dels objectes ${esc(formatAmount(itemValue))} GP · pes dels objectes ${esc(formatAmount(itemWeight))} lb · pes de les monedes ${esc(formatAmount(moneyWeight))} lb · pes total ${esc(formatAmount(itemWeight + moneyWeight))} lb</p>
      <p class="hint">50 monedes pesen 1 lb. 1 PP = 10 GP · 1 GP = 2 EP = 10 SP = 100 CP.</p>
      <p class="actions">
        <a class="button secondary" href="#/monedes">Edita les monedes</a>
        <a class="button secondary" href="#/repartir">Reparteix</a>
      </p>
    </section>
    <div class="section-head">
      <h2>Objectes</h2>
      <a class="button" href="#/nou">Afegir</a>
    </div>
    ${cards}`
}

function itemCard(item) {
  const badges = item.isMagic || item.attune
    ? `<p class="badges">${item.isMagic ? '<span class="badge magic">Màgic</span>' : ''}${item.attune ? '<span class="badge attune">Sintonia</span>' : ''}</p>`
    : ''
  const stats = item.quantity > 1
    ? `${esc(formatAmount(item.weightCents))} lb i ${esc(formatAmount(item.valueCents))} GP cadascun · ${esc(formatAmount(item.weightCents * item.quantity))} lb i ${esc(formatAmount(item.valueCents * item.quantity))} GP en total`
    : `${esc(formatAmount(item.weightCents))} lb · ${esc(formatAmount(item.valueCents))} GP`
  const notes = item.notes ? `<p class="notes">${esc(item.notes)}</p>` : ''
  return `<article class="card${item.isMagic ? ' magic' : ''}">
    <header><h3>${esc(item.name)}</h3><p class="qty">× ${item.quantity}</p></header>
    ${badges}
    <p class="stats">${stats}</p>
    ${notes}
    <form class="take" data-form="take" data-id="${item.id}">
      <label>Quantitat
        <input name="amount" type="number" min="1" max="${item.quantity}" value="1" inputmode="numeric" required>
      </label>
      <button type="submit">Agafa</button>
    </form>
    <p class="row-actions">
      <a href="#/editar/${item.id}">Edita</a>
      <a class="danger" href="#/eliminar/${item.id}">Elimina</a>
    </p>
  </article>`
}

function itemForm(id) {
  const existing = id ? state.items.find((item) => item.id === id) : null
  if (id && !existing && !state.formDraft) return missing()
  const draft = state.formDraft || (existing
    ? {
        name: existing.name,
        quantity: String(existing.quantity),
        weight: formatAmount(existing.weightCents),
        value: formatAmount(existing.valueCents),
        notes: existing.notes,
        magic: existing.isMagic,
        attune: existing.attune,
      }
    : { name: '', quantity: '1', weight: '', value: '', notes: '', magic: false, attune: false })
  const heading = id ? 'Editar objecte' : 'Afegir objecte'
  return `<h2>${heading}</h2>
    ${state.formError ? `<p class="error" role="alert">${esc(state.formError)}</p>` : ''}
    <form class="stack" data-form="item" data-id="${id || ''}" autocomplete="off">
      <label>Nom <input name="name" required maxlength="80" value="${esc(draft.name)}"></label>
      <label>Quantitat <input name="quantity" required inputmode="numeric" value="${esc(draft.quantity)}"></label>
      <label>Pes (lb) <input name="weight" inputmode="decimal" value="${esc(draft.weight)}" placeholder="0"></label>
      <label>Valor (GP) <input name="value" inputmode="decimal" value="${esc(draft.value)}" placeholder="0"></label>
      <label class="check"><input type="checkbox" name="magic" value="si"${draft.magic ? ' checked' : ''}> Màgic</label>
      <label class="check"><input type="checkbox" name="attune" value="si"${draft.attune ? ' checked' : ''}> Requereix sintonia</label>
      <label>Notes <textarea name="notes" maxlength="500" rows="3">${esc(draft.notes)}</textarea></label>
      <button type="submit">Desa</button>
      <a class="button secondary" href="#/">Torna</a>
    </form>`
}

function deleteView(id) {
  const item = state.items.find((entry) => entry.id === id)
  if (!item) return missing()
  const notes = item.notes ? `<p class="notes">${esc(item.notes)}</p>` : ''
  return `<h2>Treure ${esc(item.name)}?</h2>
    <p>× ${item.quantity} desapareixerà de l'inventari. L'historial en guardarà constància.</p>
    ${notes}
    ${state.formError ? `<p class="error" role="alert">${esc(state.formError)}</p>` : ''}
    <form class="stack" data-form="delete" data-id="${item.id}">
      <button type="submit" class="danger">Elimina</button>
      <a class="button secondary" href="#/">Torna</a>
    </form>`
}

function coinsView() {
  const fields = state.formDraft || state.purse
  return `<h2>Monedes</h2>
    ${totalLine(copper(state.purse))}
    <p class="meta">Pes de les monedes: ${esc(formatAmount(coinWeightCents(state.purse)))} lb</p>
    <p class="hint">1 PP = 10 GP · 1 GP = 2 EP = 10 SP = 100 CP. 50 monedes pesen 1 lb.</p>
    ${state.formError ? `<p class="error" role="alert">${esc(state.formError)}</p>` : ''}
    <form class="stack" data-form="coins" autocomplete="off">
      <input type="hidden" name="seen" value="${esc(coinsToken(state.purse))}">
      <div class="coin-fields">
        ${coinRow('cp', 'CP', 'coure', 'peces de coure', fields.cp)}
        ${coinRow('sp', 'SP', 'plata', 'peces de plata', fields.sp)}
        ${coinRow('ep', 'EP', 'electrum', "peces d'electrum", fields.ep)}
        ${coinRow('gp', 'GP', 'or', "peces d'or", fields.gp)}
        ${coinRow('pp', 'PP', 'platí', 'peces de platí', fields.pp)}
      </div>
      <button type="submit">Desa les monedes</button>
      <a class="button secondary" href="#/repartir">Reparteix entre la taula</a>
    </form>`
}

function coinRow(name, abbr, label, title, value) {
  return `<div class="coin-row">
    <label for="${name}"><abbr title="${title}">${abbr}</abbr> ${label}</label>
    <input id="${name}" name="${name}" inputmode="numeric" value="${esc(value)}">
  </div>`
}

function splitView() {
  const players = state.formDraft?.players ?? '4'
  const electrum = state.formDraft ? state.formDraft.electrum : true
  const preview = state.preview
    ? `<section class="result" aria-live="polite">
        <h3>Cada jugador rep ${esc(state.preview.eachGp)} GP</h3>
        <p>Romanent a l'inventari: ${esc(state.preview.remainderGp)} GP</p>
        <p class="preview">${esc(state.preview.summary)}</p>
      </section>`
    : ''
  return `<h2>Repartir monedes</h2>
    ${totalLine(copper(state.purse))}
    ${coinsChips(state.purse)}
    <p class="hint">Converteix totes les monedes a coure, les parteix entre els jugadors i deixa el romanent aquí. Calcular no canvia res. Aplicar treu de l'inventari la part de cada jugador; el detall queda a l'historial, no en bosses separades.</p>
    ${state.formError ? `<p class="error" role="alert">${esc(state.formError)}</p>` : ''}
    ${preview}
    <form class="stack" data-form="split" autocomplete="off">
      <label>Jugadors
        <input name="players" type="number" min="1" max="20" inputmode="numeric" required value="${esc(players)}">
      </label>
      <label class="check">
        <input type="checkbox" name="electrum" value="si"${electrum ? ' checked' : ''}>
        Inclou peces d'electrum
      </label>
      <div class="button-row">
        <button type="submit" name="action" value="calcula">Calcula</button>
        <button type="submit" name="action" value="aplica" class="danger">Aplica el repartiment</button>
      </div>
    </form>`
}

function historyView() {
  if (!state.history.length) return '<h2>Historial</h2><p class="hint">Qui ha agafat què. El més nou primer.</p><p class="empty">Encara no hi ha cap moviment.</p>'
  const rows = state.history.map((entry) => `<li>
      <time datetime="${esc(entry.created_at)}">${esc(formatWhen(entry.created_at))}</time>
      <span class="actor">${esc(entry.who || '—')}</span>
      <p>${esc(entry.details || entry.action)}</p>
    </li>`).join('')
  return `<h2>Historial</h2>
    <p class="hint">Qui ha agafat què. El més nou primer.</p>
    <ol class="log">${rows}</ol>`
}

function missing() {
  return `<h2>No hem trobat aquest objecte.</h2><p><a class="button" href="#/">Torna a l'inventari</a></p>`
}

async function onTake(form) {
  if (state.busy) return
  const item = state.items.find((entry) => entry.id === Number(form.dataset.id))
  if (!item) return
  try {
    const amount = parseIntField(new FormData(form).get('amount'), { minimum: 1, maximum: 9999, message: QUANTITY_MESSAGE })
    const who = rememberWho()
    if (amount > item.quantity) throw new InputError(`Només n'hi ha ${item.quantity} × ${item.name}.`)
    state.busy = true
    const ok = await takeQuantity(item, amount)
    if (!ok) throw new InputError('Algú altre ha modificat aquest objecte. Actualitza la pàgina.')
    const left = amount === item.quantity ? 0 : item.quantity - amount
    await addHistory(who, 'item_take', summaryTake(item.name, amount, left))
    state.flash = `Has agafat ${amount} × ${item.name}.`
    state.error = ''
    await loadNow({ force: true })
  } catch (error) {
    state.error = messageOf(error)
    render()
  } finally {
    state.busy = false
  }
}

async function onSaveItem(form) {
  if (state.busy) return
  const raw = Object.fromEntries(new FormData(form).entries())
  raw.magic = form.elements.magic.checked
  raw.attune = form.elements.attune.checked
  const id = form.dataset.id ? Number(form.dataset.id) : null
  try {
    const [isMagic, attune] = normalizeFlags(raw.magic, raw.attune)
    const fields = {
      name: parseName(raw.name),
      quantity: parseIntField(raw.quantity, { minimum: 1, maximum: 9999, message: QUANTITY_MESSAGE }),
      weightCents: parseDecimal(raw.weight, 'El pes'),
      valueCents: parseDecimal(raw.value, 'El valor'),
      notes: parseNotes(raw.notes),
      isMagic,
      attune,
    }
    const who = rememberWho()
    state.busy = true
    if (!id) {
      await insertItem(fields)
      await addHistory(who, 'item_add', summaryAdd(fields.name, fields.quantity))
      state.flash = 'Objecte afegit.'
    } else {
      const current = state.items.find((item) => item.id === id)
      if (!current) throw new InputError('Aquest objecte ja no hi és.')
      const changes = describeChanges(current, fields)
      if (changes) {
        await updateItem(id, fields)
        await addHistory(who, 'item_edit', summaryEdit(fields.name, changes))
        state.flash = 'Objecte actualitzat.'
      } else {
        state.flash = 'Cap canvi.'
      }
    }
    state.formError = ''
    state.formDraft = null
    show('#/')
    await loadNow({ force: true })
  } catch (error) {
    state.formDraft = { ...raw, magic: Boolean(raw.magic), attune: Boolean(raw.attune) }
    state.formError = messageOf(error)
    render()
  } finally {
    state.busy = false
  }
}

async function onDelete(form) {
  if (state.busy) return
  const item = state.items.find((entry) => entry.id === Number(form.dataset.id))
  if (!item) return
  try {
    const who = rememberWho()
    state.busy = true
    await deleteItem(item.id)
    await addHistory(who, 'item_delete', summaryDelete(item.name, item.quantity))
    state.flash = `Has eliminat ${item.name}.`
    show('#/')
    await loadNow({ force: true })
  } catch (error) {
    state.formError = messageOf(error)
    render()
  } finally {
    state.busy = false
  }
}

async function onSaveCoins(form) {
  if (state.busy) return
  const raw = Object.fromEntries(new FormData(form).entries())
  try {
    const next = makeCoins({
      cp: parseIntField(raw.cp, { minimum: 0, maximum: 1_000_000, message: COIN_MESSAGE, blank: 0 }),
      sp: parseIntField(raw.sp, { minimum: 0, maximum: 1_000_000, message: COIN_MESSAGE, blank: 0 }),
      ep: parseIntField(raw.ep, { minimum: 0, maximum: 1_000_000, message: COIN_MESSAGE, blank: 0 }),
      gp: parseIntField(raw.gp, { minimum: 0, maximum: 1_000_000, message: COIN_MESSAGE, blank: 0 }),
      pp: parseIntField(raw.pp, { minimum: 0, maximum: 1_000_000, message: COIN_MESSAGE, blank: 0 }),
    })
    const who = rememberWho()
    const seen = state.purse
    if (coinsToken(seen) === coinsToken(next)) {
      state.flash = 'Cap canvi.'
      state.formError = ''
      state.formDraft = null
      render()
      return
    }
    state.busy = true
    const ok = await savePurse(next, seen)
    if (!ok) throw new InputError('Les monedes han canviat mentrestant. Torna-ho a mirar.')
    await addHistory(who, 'purse_set', summaryCoins(seen, next))
    state.flash = 'Monedes actualitzades.'
    state.formError = ''
    state.formDraft = null
    await loadNow({ force: true })
  } catch (error) {
    state.formDraft = raw
    state.formError = messageOf(error)
    render()
  } finally {
    state.busy = false
  }
}

function show(hash) {
  if ((location.hash || '#/') === hash) return
  navigating = true
  location.hash = hash
}

async function onSplit(form, submitter) {
  if (state.busy) return
  const data = new FormData(form)
  const action = submitter?.value || 'calcula'
  const playersRaw = String(data.get('players') ?? '')
  const electrum = data.get('electrum') === 'si'
  state.formDraft = { players: playersRaw, electrum }
  try {
    const players = parseIntField(playersRaw, { minimum: 1, maximum: 20, message: PLAYERS_MESSAGE })
    const result = splitCoins(state.purse, players, electrum)
    const summary = summarySplit(players, result.each, result.remainder)
    if (action === 'aplica') {
      const who = rememberWho()
      state.busy = true
      const ok = await savePurse(result.remainder, state.purse)
      if (!ok) throw new InputError('Les monedes han canviat mentrestant. Torna-ho a mirar.')
      await addHistory(who, 'purse_split', summary)
      state.flash = 'Repartiment aplicat.'
      state.preview = null
      state.formError = ''
      state.formDraft = null
      show('#/monedes')
      await loadNow({ force: true })
      return
    }
    state.preview = {
      summary,
      eachGp: formatAmount(copper(result.each)),
      remainderGp: formatAmount(copper(result.remainder)),
    }
    state.formError = ''
    render()
  } catch (error) {
    state.formError = messageOf(error)
    state.preview = null
    render()
  } finally {
    state.busy = false
  }
}

function messageOf(error) {
  if (error instanceof InputError) return error.message
  return 'No s\'ha pogut desar. Torna-ho a provar.'
}

function esc(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
}
