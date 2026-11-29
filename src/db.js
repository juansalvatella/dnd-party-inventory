import { createClient } from '@supabase/supabase-js'
import { SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL } from './config.js'

export const supabase = createClient(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY)

export function asItem(row) {
  return {
    id: row.id,
    name: row.name,
    quantity: row.quantity,
    weightCents: Math.round(Number(row.weight_lb) * 100),
    valueCents: Math.round(Number(row.value_gp) * 100),
    notes: row.notes || '',
    isMagic: Boolean(row.is_magic),
    attune: Boolean(row.requires_attunement),
  }
}

export function asCoins(row) {
  return {
    cp: row.cp,
    sp: row.sp,
    ep: row.ep,
    gp: row.gp,
    pp: row.pp,
  }
}

function centsToNumber(cents) {
  return Number((cents / 100).toFixed(2))
}

export async function loadAll() {
  const [itemsRes, purseRes, historyRes] = await Promise.all([
    supabase.from('items').select('*').order('name', { ascending: true }),
    supabase.from('purse').select('*').eq('id', 1).single(),
    supabase.from('history').select('*').order('id', { ascending: false }).limit(300),
  ])
  if (itemsRes.error) throw itemsRes.error
  if (purseRes.error) throw purseRes.error
  if (historyRes.error) throw historyRes.error
  const items = itemsRes.data.map(asItem).sort((a, b) => a.name.localeCompare(b.name, 'ca') || a.id - b.id)
  return { items, purse: asCoins(purseRes.data), history: historyRes.data }
}

export async function insertItem(fields) {
  const { error } = await supabase.from('items').insert({
    name: fields.name,
    quantity: fields.quantity,
    weight_lb: centsToNumber(fields.weightCents),
    value_gp: centsToNumber(fields.valueCents),
    notes: fields.notes,
    is_magic: fields.isMagic,
    requires_attunement: fields.attune,
  })
  if (error) throw error
}

export async function updateItem(id, fields) {
  const { data, error } = await supabase
    .from('items')
    .update({
      name: fields.name,
      quantity: fields.quantity,
      weight_lb: centsToNumber(fields.weightCents),
      value_gp: centsToNumber(fields.valueCents),
      notes: fields.notes,
      is_magic: fields.isMagic,
      requires_attunement: fields.attune,
      updated_at: new Date().toISOString(),
    })
    .eq('id', id)
    .select('id')
  if (error) throw error
  if (!data?.length) throw new Error('missing')
}

export async function deleteItem(id) {
  const { error } = await supabase.from('items').delete().eq('id', id)
  if (error) throw error
}

export async function takeQuantity(item, amount) {
  if (amount === item.quantity) {
    const { data, error } = await supabase.from('items').delete().eq('id', item.id).eq('quantity', item.quantity).select('id')
    if (error) throw error
    if (!data?.length) return false
    return true
  }
  const { data, error } = await supabase
    .from('items')
    .update({ quantity: item.quantity - amount, updated_at: new Date().toISOString() })
    .eq('id', item.id)
    .eq('quantity', item.quantity)
    .select('id')
  if (error) throw error
  return Boolean(data?.length)
}

export async function savePurse(next, seen) {
  let query = supabase
    .from('purse')
    .update({ ...next, updated_at: new Date().toISOString() })
    .eq('id', 1)
  for (const key of ['cp', 'sp', 'ep', 'gp', 'pp']) query = query.eq(key, seen[key])
  const { data, error } = await query.select('id')
  if (error) throw error
  return Boolean(data?.length)
}

export async function addHistory(who, action, details) {
  const { error } = await supabase.from('history').insert({ who, action, details })
  if (error) throw error
}

export function subscribe(onChange, onStatus) {
  return supabase
    .channel('party-stash')
    .on('postgres_changes', { event: '*', schema: 'public', table: 'items' }, onChange)
    .on('postgres_changes', { event: '*', schema: 'public', table: 'purse' }, onChange)
    .on('postgres_changes', { event: '*', schema: 'public', table: 'history' }, onChange)
    .subscribe(onStatus)
}
