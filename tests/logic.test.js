import assert from 'node:assert/strict'
import test from 'node:test'

import {
  InputError,
  SEED_COINS,
  coinWeightCents,
  copper,
  formatAmount,
  formatCoins,
  fromCopper,
  makeCoins,
  normalizeFlags,
  parseDecimal,
  splitCoins,
} from '../src/logic.js'
import { describeChanges, formatWhen, summarySplit, summaryTake } from '../src/text.js'

test('exchange rates and the seeded purse', () => {
  assert.equal(copper(makeCoins({ gp: 1 })), 100)
  assert.equal(copper(makeCoins({ sp: 1 })), 10)
  assert.equal(copper(makeCoins({ ep: 1 })), 50)
  assert.equal(copper(makeCoins({ pp: 1 })), 1000)
  assert.equal(copper(makeCoins({ pp: 1, gp: 1, ep: 1, sp: 1, cp: 1 })), 1161)
  assert.equal(formatAmount(1161), '11,61')
  assert.equal(copper(SEED_COINS), 5035)
  assert.equal(formatAmount(copper(SEED_COINS)), '50,35')
})

test('fifty coins weigh one pound', () => {
  assert.equal(coinWeightCents(makeCoins({ gp: 50 })), 100)
  assert.equal(formatAmount(coinWeightCents(makeCoins({ gp: 50 }))), '1')
  assert.equal(formatAmount(coinWeightCents(makeCoins({ cp: 49 }))), '0,98')
  assert.equal(formatAmount(coinWeightCents(SEED_COINS)), '1,56')
})

test('formatAmount uses Catalan separators', () => {
  assert.equal(formatAmount(0), '0')
  assert.equal(formatAmount(50), '0,5')
  assert.equal(formatAmount(10), '0,1')
  assert.equal(formatAmount(1258), '12,58')
  assert.equal(formatAmount(100050), '1.000,5')
  assert.equal(formatAmount(-150), '-1,5')
})

test('split of the seeded purse keeps the copper', () => {
  const withEp = splitCoins(SEED_COINS, 4, true)
  assert.deepEqual(withEp.each, { cp: 8, sp: 0, ep: 1, gp: 2, pp: 1 })
  assert.deepEqual(withEp.remainder, { cp: 3, sp: 0, ep: 0, gp: 0, pp: 0 })
  assert.equal(copper(withEp.each) * 4 + copper(withEp.remainder), copper(SEED_COINS))

  const withoutEp = splitCoins(SEED_COINS, 4, false)
  assert.deepEqual(withoutEp.each, { cp: 8, sp: 5, ep: 0, gp: 2, pp: 1 })
  assert.deepEqual(withoutEp.remainder, { cp: 3, sp: 0, ep: 0, gp: 0, pp: 0 })
  assert.equal(copper(withoutEp.each) * 4 + copper(withoutEp.remainder), copper(SEED_COINS))
  assert.equal(formatCoins(withoutEp.each).includes('1 EP'), false)
})

test('exact splits and rejected ones', () => {
  const exact = splitCoins(makeCoins({ gp: 10 }), 2)
  assert.deepEqual(exact.each, { cp: 0, sp: 0, ep: 0, gp: 5, pp: 0 })
  assert.deepEqual(exact.remainder, { cp: 0, sp: 0, ep: 0, gp: 0, pp: 0 })
  assert.equal(formatCoins(exact.remainder), 'cap moneda')
  assert.throws(() => splitCoins(makeCoins(), 4), InputError)
  assert.throws(() => splitCoins(makeCoins({ cp: 3 }), 4), InputError)
  assert.throws(() => splitCoins(makeCoins({ gp: 1 }), 0), InputError)
  assert.throws(() => splitCoins(makeCoins({ gp: 1 }), 21), InputError)
})

test('copper roundtrip and rejected coins', () => {
  const original = makeCoins({ cp: 3, sp: 4, ep: 1, gp: 2, pp: 1 })
  assert.deepEqual(fromCopper(copper(original), true), original)
  assert.throws(() => makeCoins({ cp: -1 }), InputError)
  assert.throws(() => makeCoins({ cp: true }), InputError)
})

test('parseDecimal accepts a comma and a blank', () => {
  assert.equal(parseDecimal('0,5', 'El pes'), 50)
  assert.equal(parseDecimal('', 'El pes'), 0)
  assert.throws(() => parseDecimal('-1', 'El pes'), /negatiu/)
  assert.throws(() => parseDecimal('una lliura', 'El pes'), /no és un nombre/)
})

test('attunement implies magic', () => {
  assert.deepEqual(normalizeFlags(false, true), [true, true])
  assert.deepEqual(normalizeFlags(true, false), [true, false])
  assert.deepEqual(normalizeFlags(false, false), [false, false])
})

test('history sentences and Madrid time', () => {
  assert.equal(summaryTake('Torxa', 2, 4), "N'ha agafat 2 × Torxa. En queden 4.")
  assert.equal(summaryTake('Torxa', 1, 1), "N'ha agafat 1 × Torxa. En queda 1.")
  assert.equal(summaryTake('Torxa', 6, 0), "N'ha agafat 6 × Torxa. Ja no en queda.")
  const sentence = summarySplit(4, { cp: 8, sp: 0, ep: 1, gp: 2, pp: 1 }, { cp: 3, sp: 0, ep: 0, gp: 0, pp: 0 })
  assert.equal(sentence.includes('Cadascú: 1 PP, 2 GP, 1 EP, 8 CP (12,58 GP).'), true)
  assert.equal(sentence.includes('Romanent: 3 CP (0,03 GP).'), true)
  assert.equal(formatWhen('2026-01-15T18:30:00+00:00'), '15 gen. 2026, 19:30')
  assert.equal(formatWhen('2026-07-15T12:00:00+00:00'), '15 jul. 2026, 14:00')
})

test('describeChanges lists only what moved', () => {
  const before = {
    name: 'Torxa',
    quantity: 6,
    weightCents: 100,
    valueCents: 1,
    isMagic: false,
    attune: false,
    notes: '',
  }
  assert.equal(describeChanges(before, { ...before }), '')
  assert.equal(
    describeChanges(before, { ...before, quantity: 4, notes: 'molles' }),
    'quantitat 6 → 4, notes actualitzades',
  )
})
