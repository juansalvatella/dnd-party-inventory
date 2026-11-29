/** Coin and item rules for the shared party stash.
 *
 * 5e (2024): 1 PP = 10 GP, 1 GP = 2 EP = 10 SP = 100 CP.
 * Weight: 50 coins = 1 lb, whatever the metal.
 * A split converts everything to copper, divides by N, and leaves the remainder.
 *
 * Money and weight are integer hundredths (cents of a GP, or hundredths of a pound)
 * so the maths stays exact.
 */

export class InputError extends Error {
  constructor(message) {
    super(message)
    this.name = 'InputError'
  }
}

export const SEED_COINS = { cp: 15, sp: 22, ep: 4, gp: 36, pp: 1 }

export function makeCoins({ cp = 0, sp = 0, ep = 0, gp = 0, pp = 0 } = {}) {
  for (const value of [cp, sp, ep, gp, pp]) {
    if (!Number.isInteger(value) || value < 0) {
      throw new InputError('Les monedes han de ser enters iguals o més grans que zero.')
    }
  }
  return { cp, sp, ep, gp, pp }
}

export function copper(coins) {
  return coins.cp + coins.sp * 10 + coins.ep * 50 + coins.gp * 100 + coins.pp * 1000
}

export function coinCount(coins) {
  return coins.cp + coins.sp + coins.ep + coins.gp + coins.pp
}

/** Hundredths of a pound. One coin is 0.02 lb. */
export function coinWeightCents(coins) {
  return coinCount(coins) * 2
}

export function fromCopper(amount, useElectrum = true) {
  if (!Number.isInteger(amount) || amount < 0) {
    throw new InputError('El valor en coure no és vàlid.')
  }
  let rest = amount
  const pp = Math.floor(rest / 1000)
  rest %= 1000
  const gp = Math.floor(rest / 100)
  rest %= 100
  let ep = 0
  if (useElectrum) {
    ep = Math.floor(rest / 50)
    rest %= 50
  }
  const sp = Math.floor(rest / 10)
  rest %= 10
  return { cp: rest, sp, ep, gp, pp }
}

export function splitCoins(coins, players, useElectrum = true) {
  if (!Number.isInteger(players) || players < 1 || players > 20) {
    throw new InputError('El nombre de jugadors ha de ser un enter entre 1 i 20.')
  }
  const total = copper(coins)
  if (total === 0) throw new InputError('No hi ha monedes per repartir.')
  const eachCopper = Math.floor(total / players)
  if (eachCopper === 0) {
    throw new InputError('No hi ha prou monedes perquè cada jugador en rebi.')
  }
  const remainderCopper = total - eachCopper * players
  return {
    players,
    each: fromCopper(eachCopper, useElectrum),
    remainder: fromCopper(remainderCopper, useElectrum),
  }
}

export function normalizeFlags(isMagic, requiresAttunement) {
  if (requiresAttunement) return [true, true]
  return [Boolean(isMagic), false]
}

export function formatAmount(cents) {
  const negative = cents < 0
  const abs = Math.abs(cents)
  const grouped = groupThousands(String(Math.floor(abs / 100)))
  const frac = String(abs % 100).padStart(2, '0').replace(/0+$/, '')
  const body = frac ? `${grouped},${frac}` : grouped
  return negative ? `-${body}` : body
}

function groupThousands(whole) {
  const pieces = []
  let rest = whole
  while (rest.length) {
    pieces.push(rest.slice(-3))
    rest = rest.slice(0, -3)
  }
  return pieces.reverse().join('.')
}

export function formatCoins(coins) {
  const parts = [
    [coins.pp, 'PP'],
    [coins.gp, 'GP'],
    [coins.ep, 'EP'],
    [coins.sp, 'SP'],
    [coins.cp, 'CP'],
  ]
  const text = parts.filter(([amount]) => amount).map(([amount, label]) => `${amount} ${label}`).join(', ')
  return text || 'cap moneda'
}

export function coinsToken(coins) {
  return `${coins.cp},${coins.sp},${coins.ep},${coins.gp},${coins.pp}`
}

export function parseDecimal(raw, label) {
  const text = String(raw ?? '').trim().replaceAll(' ', '').replaceAll(',', '.')
  if (text === '') return 0
  if (text.startsWith('-')) throw new InputError(`${label} no pot ser negatiu.`)
  if (!/^\d+(\.\d+)?$/.test(text)) throw new InputError(`${label} no és un nombre vàlid.`)
  const [whole, frac = ''] = text.split('.')
  const head = whole.replace(/^0+(?=\d)/, '')
  const digits = `${frac}000`
  let cents = Number(head) * 100 + Number(digits.slice(0, 2))
  if (Number(digits[2]) >= 5) cents += 1
  if (cents > 100_000_000) throw new InputError(`${label} és massa gran.`)
  return cents
}

export function parseIntField(raw, { minimum, maximum, message, blank } = {}) {
  const text = String(raw ?? '').trim()
  if (text === '' && blank !== undefined) return blank
  if (!/^\d+$/.test(text) || text.length > 7) throw new InputError(message)
  const value = Number(text)
  if (value < minimum || value > maximum) throw new InputError(message)
  return value
}

export function parseName(raw) {
  const name = String(raw ?? '').trim().split(/\s+/).filter(Boolean).join(' ')
  if (!name) throw new InputError('Cal un nom.')
  if (name.length > 80) throw new InputError('El nom és massa llarg (màxim 80 caràcters).')
  return name
}

export function parseNotes(raw) {
  const notes = String(raw ?? '').replaceAll('\r\n', '\n').trim()
  if (notes.length > 500) throw new InputError('Les notes són massa llargues (màxim 500 caràcters).')
  return notes
}

export function parseActor(raw) {
  const actor = String(raw ?? '').trim().split(/\s+/).filter(Boolean).join(' ')
  if (actor.length > 80) throw new InputError('El nom és massa llarg (màxim 80 caràcters).')
  return actor
}
