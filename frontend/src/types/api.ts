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
