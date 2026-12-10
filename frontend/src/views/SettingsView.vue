<script setup lang="ts">
import { computed } from 'vue'
import { LogOut, ShieldCheck, User as UserIcon, Building2, KeyRound } from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()

const user = computed(() => auth.user)
const roleLabel = computed(() => (user.value?.role === 'admin' ? 'Administrateur' : 'Utilisateur'))
const initial = computed(() => user.value?.full_name?.trim().charAt(0).toUpperCase() ?? '?')

async function logout() {
  await auth.logout()
}
</script>

<template>
  <div class="settings">
    <section class="card settings__card">
      <div class="settings__head">
        <div class="settings__avatar">{{ initial }}</div>
        <div class="settings__who">
          <h2 class="settings__name">{{ user?.full_name ?? '…' }}</h2>
          <p class="muted settings__mail">{{ user?.email }}</p>
        </div>
      </div>

      <dl class="settings__list">
        <div class="settings__row">
          <dt class="settings__dt">
            <Building2 :size="16" />
            <span>Compte commercial</span>
          </dt>
          <dd class="settings__dd">{{ user?.account_name }}</dd>
        </div>
        <div class="settings__row">
          <dt class="settings__dt">
            <ShieldCheck :size="16" />
            <span>Rôle</span>
          </dt>
          <dd class="settings__dd">
            <span class="badge" :class="user?.role === 'admin' ? 'badge--warning' : 'badge--ok'">{{ roleLabel }}</span>
          </dd>
        </div>
        <div class="settings__row">
          <dt class="settings__dt">
            <UserIcon :size="16" />
            <span>Profil</span>
          </dt>
          <dd class="settings__dd">{{ user ? 'Connecté' : 'Déconnecté' }}</dd>
        </div>
      </dl>
    </section>

    <section class="card settings__card">
      <div class="settings__row settings__row--between">
        <div class="settings__row-txt">
          <dt class="settings__dt settings__dt--strong">
            <KeyRound :size="16" />
            <span>Sécurity</span>
          </dt>
          <p class="muted settings__note">La session est gérée par jeton JWT. La durée de vie d'un jeton est de 60 minutes.</p>
        </div>
        <button class="btn btn--ghost settings__logout" @click="logout">
          <LogOut :size="16" />
          <span>Se déconnecter</span>
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.settings {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.settings__card {
  padding: 20px;
}

.settings__head {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 18px;
}

.settings__avatar {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--color-accent-soft);
  color: var(--color-accent);
  font-size: 20px;
  font-weight: 700;
  flex-shrink: 0;
}

.settings__name {
  margin: 0;
  font-size: 17px;
}

.settings__mail {
  margin: 0;
  font-size: 13px;
}

.settings__list {
  margin: 0;
}

.settings__row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid var(--color-border);
}

.settings__row:last-child {
  border-bottom: none;
}

.settings__row--between {
  justify-content: space-between;
}

.settings__row-txt {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.settings__dt {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 500;
  color: var(--color-text-muted);
}

.settings__dt--strong {
  color: var(--color-text);
  font-size: 14px;
}

.settings__dt svg {
  color: var(--color-accent);
}

.settings__dd {
  margin: 0;
  font-size: 14px;
}

.settings__note {
  margin: 0;
  font-size: 13px;
}

.settings__logout {
  white-space: nowrap;
}
</style>
