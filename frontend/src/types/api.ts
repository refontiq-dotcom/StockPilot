/**
 * Types partagés : miroirs des schémas Pydantic du back-end.
 * Toute réponse API consommée par le front passe par ici.
 *
 * Les dates sont des ISO 8601 (le FastAPI sérialise les `datetime` en string).
 */

export type Role = 'admin' | 'user'

export type ProductStatus = 'ok' | 'low' | 'out'

export type MovementType = 'in' | 'out'

/** Utilisateur renvoyé par /auth/register et /auth/login (voir AuthService._to_public). */
export interface UserPublic {
  id: string
  account_id: string
  account_name: string
  full_name: string
  email: string
  role: Role
}

export interface AuthResponse {
  token: string
  user: UserPublic
}

export interface RegisterInput {
  account_name: string
  full_name: string
  email: string
  password: string
}

export interface LoginInput {
  email: string
  password: string
}

export interface CategoryWithCount {
  id: string
  account_id: string
  name: string
  created_at: string
  product_count: number
}

export interface CategoryInput {
  name: string
}

export interface ProductPublic {
  id: string
  account_id: string
  category_id: string | null
  name: string
  sku: string
  description?: string
  purchase_price: number
  selling_price: number
  quantity: number
  minimum_quantity: number
  active: boolean
  status: ProductStatus
  created_at: string
  updated_at?: string
}

export interface ProductInput {
  name: string
  sku: string
  description?: string
  category_id?: string | null
  purchase_price: number
  selling_price: number
  quantity: number
  minimum_quantity: number
}

/** Correspond à ProductUpdate : `quantity` est volontairement absent (le stock ne bouge que par mouvements). */
export interface ProductUpdateInput {
  name: string
  description?: string
  category_id?: string | null
  purchase_price: number
  selling_price: number
  minimum_quantity: number
}

export interface Movement {
  id: string
  account_id: string
  product_id: string
  user_id: string
  movement_type: MovementType
  quantity: number
  previous_quantity: number
  new_quantity: number
  reason?: string
  created_at: string
}

export interface MovementInput {
  product_id: string
  movement_type: MovementType
  quantity: number
  reason?: string
}

/** Réponse de liste paginée (produits, mouvements). */
export interface Paginated<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

/** /dashboard/summary — 4 indicateurs. */
export interface DashboardSummary {
  total_products: number
  inventory_value: number
  low_stock_count: number
  out_of_stock_count: number
}

/** /dashboard/alerts — un item d'alerte de stock bas / rupture. */
export interface DashboardAlert {
  product_id: string
  name: string
  sku: string
  quantity: number
  minimum_quantity: number
  message: string
  level: 'warning' | 'critical'
}

/** Erreur uniforme de l'API : { detail, code } — le front réagit sur `code`. */
export interface ApiErrorBody {
  detail: string
  code: string
}

/* ===== Phase C : Achats & coûts d'acquisition ===== */

export type SupplierStatus = 'active' | 'inactive'

export interface SupplierPublic {
  id: string
  account_id: string
  name: string
  phone?: string
  email?: string
  address?: string
  notes?: string
  active: boolean
  created_at: string
  updated_at?: string
  total_purchased_xof: number
  total_paid_xof: number
  due_xof: number
}

export interface SupplierWithStats extends SupplierPublic {
  purchase_count: number
}

export interface SupplierBalance {
  supplier_id: string
  purchased_xof: number
  paid_xof: number
  due_xof: number
  purchase_count: number
}

export interface SupplierInput {
  name: string
  phone?: string
  email?: string
  address?: string
  notes?: string
}

export interface SupplierUpdate extends SupplierInput {
  active: boolean
}

export interface PaginatedSupplier {
  items: SupplierPublic[]
  total: number
  page: number
  page_size: number
}

export type CarrierStatus = 'active' | 'inactive'

export interface CarrierPublic {
  id: string
  account_id: string
  name: string
  phone?: string
  email?: string
  address?: string
  notes?: string
  active: boolean
  created_at: string
  updated_at?: string
  total_billed_xof: number
  total_paid_xof: number
  due_xof: number
}

export interface CarrierWithStats extends CarrierPublic {
  purchase_count: number
}

export interface CarrierInput {
  name: string
  phone?: string
  email?: string
  address?: string
  notes?: string
}

export interface CarrierUpdate extends CarrierInput {
  active: boolean
}

export type PurchaseType = 'local' | 'international'
export type PurchaseStatus = 'draft' | 'ordered' | 'partially_received' | 'received' | 'cancelled'
export type PaymentStatus = 'unpaid' | 'partially_paid' | 'paid'

export interface PurchaseLine {
  product_id: string
  quantity: number
  unit_price: number
  discount: number
  total: number
  total_xof: number
}

export interface PurchaseLineCreate {
  product_id: string
  quantity: number
  unit_price: number
  discount: number
}

export interface PurchasePublic {
  id: string
  account_id: string
  user_id: string
  reference: string
  type: PurchaseType
  supplier_id: string
  carrier_id?: string
  order_date: string
  expected_date?: string
  currency: string
  rate_to_xof?: number
  invoice_ref?: string
  notes?: string
  lines: PurchaseLine[]
  total: number
  total_xof: number
  status: PurchaseStatus
  expenses_total_xof: number
  paid_xof: number
  due_xof: number
}

export interface PurchaseWithStats extends PurchasePublic {
  receptions_count: number
  expenses_count: number
  payments_count: number
}

export interface PaginatedPurchase {
  items: PurchasePublic[]
  total: number
  page: number
  page_size: number
}

export interface PurchaseCreate {
  type: PurchaseType
  supplier_id: string
  carrier_id?: string
  order_date: string
  expected_date?: string
  currency: string
  rate_to_xof?: number
  invoice_ref?: string
  notes?: string
  lines: PurchaseLineCreate[]
}

export interface PurchaseUpdate {
  type?: PurchaseType
  order_date?: string
  expected_date?: string
  currency?: string
  rate_to_xof?: number
  invoice_ref?: string
  notes?: string
}

export type AllocationMethod = 'value' | 'quantity' | 'weight' | 'volume' | 'direct'

export interface PurchaseExpense {
  id: string
  account_id: string
  purchase_id: string
  label: string
  category?: string
  amount: number
  currency: string
  rate_to_xof?: number
  amount_xof: number
  allocable: boolean
  allocation_method?: AllocationMethod
  product_id?: string
  notes?: string
  created_at: string
}

export interface PurchaseExpenseCreate {
  label: string
  category?: string
  amount: number
  currency: string
  rate_to_xof?: number
  allocable: boolean
  allocation_method?: AllocationMethod
  product_id?: string
  notes?: string
}

export interface PurchaseExpenseUpdate {
  label?: string
  category?: string
  amount?: number
  allocable?: boolean
  allocation_method?: AllocationMethod
  product_id?: string
  notes?: string
}

export type PayeeKind = 'supplier' | 'carrier'
export type PaymentMethod = 'cash' | 'transfer' | 'check' | 'other'

export interface PurchasePayment {
  id: string
  account_id: string
  purchase_id: string
  payee_kind: PayeeKind
  payee_id: string
  amount: number
  currency: string
  rate_to_xof?: number
  amount_xof: number
  method: PaymentMethod
  paid_at: string
  notes?: string
  created_at: string
  created_by: string
}

export interface PurchasePaymentCreate {
  payee_kind: PayeeKind
  payee_id: string
  amount: number
  currency: string
  rate_to_xof?: number
  method: PaymentMethod
  paid_at?: string
  notes?: string
}

export type ReceptionStatus = 'pending' | 'validated' | 'cancelled'
export type ReceptionLineStatus = 'open' | 'full' | 'partial' | 'short'

export interface ReceptionLine {
  line_index: number
  product_id: string
  ordered_quantity: number
  received_quantity: number
  missing_quantity: number
  damaged_quantity: number
  unit_cost_xof: number
  status: ReceptionLineStatus
  notes?: string
}

export interface Reception {
  id: string
  account_id: string
  purchase_id: string
  user_id: string
  received_at: string
  status: ReceptionStatus
  lines: ReceptionLine[]
  notes?: string
  validated_at?: string
}

export interface ReceptionLineCreate {
  line_index: number
  received_quantity: number
  missing_quantity: number
  damaged_quantity: number
  notes?: string
}

export interface ReceptionCreate {
  received_at?: string
  lines: ReceptionLineCreate[]
  notes?: string
  validate_now: boolean
}

export interface CostHistoryEntry {
  id: string
  account_id: string
  product_id: string
  purchase_id?: string
  reception_id?: string
  kind: string
  quantity: number
  unit_cost_xof: number
  cmp_before_xof: number
  cmp_after_xof: number
  notes?: string
  created_at: string
  created_by: string
}

export interface ReceptionRegularization {
  product_id: string
  adjustment_xof: number
  notes?: string
}

export interface Customer {
  id: string
  account_id: string
  name: string
  phone: string
  notes?: string
  sales_count: number
  total_spent_xof: number
  last_sale_at?: string
  created_at: string
  updated_at?: string
}

export interface SaleLine {
  product_id: string
  product_name: string
  sku: string
  quantity: number
  unit_price: number
  total_xof: number
}

export interface SaleLineCreate {
  product_id: string
  quantity: number
  unit_price?: number
}

export interface Sale {
  id: string
  account_id: string
  user_id: string
  reference: string
  customer_id?: string
  customer_name: string
  customer_phone: string
  lines: SaleLine[]
  total_xof: number
  status: 'completed' | 'returned'
  notes?: string
  return_reason?: string
  returned_at?: string
  created_at: string
}

export interface SaleCreate {
  customer_id?: string
  customer_name: string
  customer_phone: string
  notes?: string
  lines: SaleLineCreate[]
}
