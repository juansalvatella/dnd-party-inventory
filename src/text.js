import { copper, formatAmount, formatCoins } from './logic.js'

const MONTHS = ['gen.', 'febr.', 'març', 'abr.', 'maig', 'juny', 'jul.', 'ag.', 'set.', 'oct.', 'nov.', 'des.']

export function formatWhen(iso) {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Europe/Madrid',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(new Date(iso))
  const pick = (type) => parts.find((part) => part.type === type)?.value ?? ''
  const month = MONTHS[Number(pick('month')) - 1]
  return `${Number(pick('day'))} ${month} ${pick('year')}, ${pick('hour')}:${pick('minute')}`
}

export function summaryAdd(name, quantity) {
  return `Ha afegit ${quantity} × ${name}.`
}

export function summaryEdit(name, changes) {
  return `Ha actualitzat ${name}: ${changes}.`
}

export function summaryDelete(name, quantity) {
  return `Ha eliminat ${quantity} × ${name}.`
}

export function summaryTake(name, amount, left) {
  if (left <= 0) return `N'ha agafat ${amount} × ${name}. Ja no en queda.`
  if (left === 1) return `N'ha agafat ${amount} × ${name}. En queda 1.`
  return `N'ha agafat ${amount} × ${name}. En queden ${left}.`
}

export function summaryCoins(oldCoins, newCoins) {
  return `Ha canviat les monedes de ${formatCoins(oldCoins)} a ${formatCoins(newCoins)} (${formatAmount(copper(newCoins))} GP).`
}

export function summarySplit(players, each, remainder) {
  return (
    `Ha repartit les monedes entre ${players} jugadors. ` +
    `Cadascú: ${formatCoins(each)} (${formatAmount(copper(each))} GP). ` +
    `Romanent: ${formatCoins(remainder)} (${formatAmount(copper(remainder))} GP).`
  )
}

export function describeChanges(before, after) {
  const parts = []
  if (before.name !== after.name) parts.push(`nom «${before.name}» → «${after.name}»`)
  if (before.quantity !== after.quantity) parts.push(`quantitat ${before.quantity} → ${after.quantity}`)
  if (before.weightCents !== after.weightCents) {
    parts.push(`pes ${formatAmount(before.weightCents)} → ${formatAmount(after.weightCents)} lb`)
  }
  if (before.valueCents !== after.valueCents) {
    parts.push(`valor ${formatAmount(before.valueCents)} → ${formatAmount(after.valueCents)} GP`)
  }
  if (before.isMagic !== after.isMagic) parts.push(after.isMagic ? 'ara és màgic' : 'ja no és màgic')
  if (before.attune !== after.attune) {
    parts.push(after.attune ? 'ara requereix sintonia' : 'ja no requereix sintonia')
  }
  if (before.notes !== after.notes) parts.push('notes actualitzades')
  return parts.join(', ')
}
