/** Petits helpers de formatage (dates ISO → fr-FR, montants). */

/** Montants exprimés en franc CFA (XOF) — devise de l'application. */
const currency = new Intl.NumberFormat('fr-FR', {
  style: 'currency',
  currency: 'XOF',
  currencyDisplay: 'narrowSymbol',
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
})

export function formatCurrency(value: number): string {
  return currency.format(value)
}

export function formatDate(iso: string | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('fr-FR')
}

export function formatDateTime(iso: string | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toLocaleDateString('fr-FR') + ' ' + d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
}

export function statusLabel(status: 'ok' | 'low' | 'out'): string {
  switch (status) {
    case 'ok':
      return 'Stock normal'
    case 'low':
      return 'Stock faible'
    case 'out':
      return 'Rupture'
  }
}
