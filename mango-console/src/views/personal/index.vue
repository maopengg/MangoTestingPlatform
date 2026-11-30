<template>
  <TableBody class="mango-personal-workbench">
    <template #header>
      <TableHeader title="个人中心">
        <template #header-extra>
          <a-button class="mango-back-button" size="small" @click="goBack">返回</a-button>
        </template>
      </TableHeader>
    </template>
    <main class="mango-personal-page">
      <aside class="mango-personal-navigation" aria-label="个人中心导航">
        <a-menu :selected-keys="[activeSection]" @menu-item-click="selectSection">
          <a-menu-item v-for="section in personalSections" :key="section.key">
            <template #icon><component :is="section.icon" /></template>
            {{ section.title }}
          </a-menu-item>
        </a-menu>
      </aside>
      <div class="mango-personal-content">
      <section v-if="activeSection === 'profile'" class="mango-personal-profile" :aria-busy="loading">
        <div class="mango-section-title"><h2>个人信息</h2></div>
        <MangoPanelSpin :loading="loading" class="mango-personal-profile__loading">
        <header class="mango-personal-profile__header">
          <div class="mango-personal-profile__identity">
            <a-avatar :size="48" class="mango-personal-profile__avatar">
              <icon-user />
            </a-avatar>
            <div class="mango-personal-profile__name">
              <h2 :title="profile?.name">{{ profile?.name || '-' }}</h2>
              <p :title="profile?.username">{{ profile?.username || '-' }}</p>
            </div>
          </div>
        </header>

        <dl class="mango-personal-profile__details">
          <div class="mango-personal-profile__detail"><dt>账号 ID</dt><dd>{{ profile?.id || '-' }}</dd></div>
          <div class="mango-personal-profile__detail">
            <dt>角色</dt>
            <dd :title="profile?.roleName || '未分配角色'">
              <a-tag :color="enumStore.colors[(userStore.roleId || 0) % enumStore.colors.length]">{{ profile?.roleName || '未分配角色' }}</a-tag>
            </dd>
          </div>
          <div class="mango-personal-profile__detail">
            <dt>部门</dt>
            <dd :title="profile?.departmentNames.join('、') || '-'">
              <a-space v-if="profile?.departmentNames.length" wrap>
                <a-tag v-for="(name, index) in profile.departmentNames" :key="name" :color="enumStore.colors[(index + 2) % enumStore.colors.length]">{{ name }}</a-tag>
              </a-space>
              <span v-else>-</span>
            </dd>
          </div>
          <div class="mango-personal-profile__detail">
            <dt>登录 IP</dt>
            <dd :title="profile?.ip || ''">{{ profile?.ip || '-' }}</dd>
          </div>
        </dl>
        <dl class="mango-personal-profile__details">
          <div class="mango-personal-profile__detail"><dt>创建时间</dt><dd>{{ profile?.createdAt || '-' }}</dd></div>
          <div class="mango-personal-profile__detail"><dt>更新时间</dt><dd>{{ profile?.updatedAt || '-' }}</dd></div>
        </dl>

        <div class="mango-personal-profile__actions">
          <a-button
            size="small"
            :disabled="!profile || loading || loggingOut"
            :loading="loggingOut"
            @click="openPassword"
            data-testid="qa-views-personal-button-修改密码"
          >
            修改密码
          </a-button>
          <a-button size="small" :disabled="!profile || loading || loggingOut" @click="openResetPassword">
            重置密码
          </a-button>
        </div>
        </MangoPanelSpin>
        <PersonalCredentialPanel />
      </section>

      <UserConfigPanel v-else-if="activeSection === 'config'" />
      <NotificationSubscriptionsPanel v-else-if="activeSection === 'subscriptions'" />
      <PersonalAccessPanel v-else />
      </div>
    </main>
  </TableBody>
  <PasswordChangeDialog ref="passwordDialog" :user-id="profile?.id || 0" :requires-email-migration="profile?.requiresEmailMigration || false"
    :context-version="contextVersion" :is-context-current="isContextCurrent" @changed="handlePasswordChanged" />
  <PasswordResetDialog ref="resetPasswordDialog" :username="profile?.username || ''" :requires-email-migration="profile?.requiresEmailMigration || false"
    :context-version="contextVersion" :is-context-current="isContextCurrent" @reset="handlePasswordReset" />
</template>

<script lang="ts" setup>
import { reportLoadError } from '@/utils/request/load-error'

  import useUserStore from '@/store/modules/user'
  import { onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
  import { useRoute } from 'vue-router'
  import { Message } from '@arco-design/web-vue'
  import { getUserInfo } from '@/api/user/user'
  import MangoPanelSpin from '@/components/feedback/MangoPanelSpin.vue'
  import PersonalAccessPanel from './components/PersonalAccessPanel.vue'
  import PersonalCredentialPanel from './components/PersonalCredentialPanel.vue'
  import { useEnum } from '@/store/modules/get-enum'
  import UserConfigPanel from './components/UserConfigPanel.vue'
  import NotificationSubscriptionsPanel from './components/NotificationSubscriptionsPanel.vue'
  import PasswordChangeDialog from './components/PasswordChangeDialog.vue'
  import PasswordResetDialog from './components/PasswordResetDialog.vue'
  import { readPersonalProfile } from './records'
  import { personalSections } from './config'
  import type { PersonalSection } from './config'
  import type { PasswordDialogHandle, PersonalProfile } from './types'

  const userStore = useUserStore()
  const enumStore = useEnum()
  const route = useRoute()
  const activeSection = ref<PersonalSection>('profile')
  function goBack(): void { window.history.back() }
  function selectSection(key: string): void {
    if (key !== 'profile' && key !== 'config' && key !== 'access' && key !== 'subscriptions') return
    passwordDialog.value?.close()
    resetPasswordDialog.value?.close()
    activeSection.value = key
  }
  const profile = ref<PersonalProfile | null>(null), passwordDialog = ref<PasswordDialogHandle | null>(null)
  const resetPasswordDialog = ref<PasswordDialogHandle | null>(null)
  const loading = ref(false), failed = ref(false), loggingOut = ref(false), contextVersion = ref(0)
  let mounted = false, active = true, disposed = false, needsRead = true, readVersion = 0
  let pending: { version: number; promise: Promise<void> } | null = null
  const available = () => !disposed && active && route.path === '/personal/info' && (typeof document === 'undefined' || !document.hidden)
  const isContextCurrent = (version: number) => available() && version === contextVersion.value
  function suspend(clear: boolean): void {
    contextVersion.value++; readVersion++; pending = null; needsRead = true; loading.value = false
    passwordDialog.value?.close()
    resetPasswordDialog.value?.close()
    if (clear) { profile.value = null; failed.value = false }
  }
  function loadProfile(): Promise<void> {
    if (!mounted || !available() || userStore.userId < 1) return Promise.resolve()
    if (pending) return pending.promise
    const version = contextVersion.value, request = ++readVersion, id = userStore.userId
    const current = () => isContextCurrent(version) && request === readVersion
    loading.value = true; failed.value = false
    const promise = Promise.resolve().then(async () => {
      try {
        if (!current()) return
        const response = await getUserInfo({ id })
        if (!current()) return
        profile.value = readPersonalProfile(response, id)
        needsRead = false
      } catch (loadFailure0) { if (current()) (reportLoadError(loadFailure0, "加载失败，请重试", false), failed.value = true) }
      finally { if (current()) { loading.value = false; pending = null } }
    })
    pending = { version, promise }
    return promise
  }
  function resume(): void { if (mounted && needsRead) void loadProfile() }
  function openPassword(): void { if (available() && profile.value && !loading.value && !loggingOut.value) { resetPasswordDialog.value?.close(); passwordDialog.value?.open() } }
  function openResetPassword(): void { if (available() && profile.value && !loading.value && !loggingOut.value) { passwordDialog.value?.close(); resetPasswordDialog.value?.open() } }
  function handlePasswordReset(version: number): Promise<void> { return handlePasswordChanged(version, '随机密码已发送到登录邮箱，请使用新密码重新登录') }
  async function handlePasswordChanged(version: number, message = '密码已修改，请重新登录'): Promise<void> {
    if (!isContextCurrent(version) || loggingOut.value) return
    loggingOut.value = true
    const userId = userStore.userId, token = userStore.token
    Message.success(message)
    try {
      await userStore.logout()
      if (!userStore.token && userStore.userId === 0) {
        window.localStorage.removeItem('visited-routes')
        window.location.reload()
      }
    } catch {
      if (!disposed && userStore.userId === userId && userStore.token === token) Message.error('退出登录失败，请重新登录')
    } finally { loggingOut.value = false }
  }
  watch(() => [userStore.userId, userStore.roleId, userStore.token, userStore.selected_environment], () => {
    suspend(true)
    void Promise.resolve().then(resume)
  }, { flush: 'sync' })
  watch(() => route.path, () => { suspend(false); void Promise.resolve().then(resume) }, { flush: 'sync' })
  function onVisibilityChange(): void { if (document.hidden) suspend(false); else resume() }
  onMounted(() => { mounted = true; if (typeof document !== 'undefined') document.addEventListener('visibilitychange', onVisibilityChange); resume() })
  onActivated(() => { active = true; resume() })
  onDeactivated(() => { active = false; suspend(false) })
  onBeforeUnmount(() => { disposed = true; suspend(true); if (typeof document !== 'undefined') document.removeEventListener('visibilitychange', onVisibilityChange) })
</script>
<style lang="less" scoped>
  .mango-personal-workbench :deep(.mango-table-body__content) {
    display: flex;
    flex-direction: column;
    padding: 0;
    background: var(--m-surface);
  }

  .mango-personal-page {
    flex: 1;
    display: grid;
    grid-template-columns: 248px minmax(0, 1fr);
    align-items: stretch;
    gap: 0;
    width: 100%;
    min-height: 100%;
    box-sizing: border-box;
    background: var(--m-surface);
  }

  .mango-personal-navigation {
    padding: var(--m-page-gap);
    min-width: 0;
    background: var(--m-surface-soft);

    :deep(.arco-menu) {
      background: transparent;
    }

    :deep(.arco-menu-item) {
      margin-bottom: var(--m-space-sm);
      font-size: var(--m-font-body);
      color: var(--m-text-2);
      background: transparent;
      border-radius: var(--m-radius-md);
    }

    :deep(.arco-menu-item:hover) {
      color: var(--m-layout-sidebar-active-text);
      background: var(--m-layout-sidebar-hover-bg);
    }

    :deep(.arco-menu-item.arco-menu-selected) {
      color: var(--m-layout-sidebar-active-text);
      background: var(--m-layout-sidebar-active-bg);
      font-weight: 600;
    }

    :deep(.arco-menu-icon) {
      margin-right: var(--m-space-md);
      font-size: var(--m-font-subtitle);
      color: inherit;
    }
  }

  .mango-personal-content {
    display: flex;
    flex-direction: column;
    min-width: 0;
    font-size: var(--m-font-body);
  }

  .mango-personal-profile {
    flex: 1;
    min-width: 0;
    padding: var(--m-card-padding);
  }

  .mango-personal-profile__loading {
    display: block;
    width: 100%;
  }

  .mango-personal-profile__header,
  .mango-personal-profile__identity {
    display: flex;
    align-items: center;
  }

  .mango-personal-profile__header {
    padding-bottom: var(--m-space-lg);
    border-bottom: 1px solid var(--m-border);
  }

  .mango-personal-profile__identity {
    min-width: 0;
    width: 100%;
    gap: var(--m-space-lg);
  }

  .mango-personal-profile__avatar {
    flex: 0 0 auto;
    color: var(--m-layout-sidebar-active-text);
    background: var(--m-primary-soft);
    border: 1px solid var(--m-primary-border);
    font-size: 24px;
  }

  .mango-personal-profile__name {
    width: 100%;
    min-width: 0;

    h2,
    p {
      overflow: hidden;
      margin: 0;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    h2 {
      color: var(--m-text);
      font-size: 18px;
      font-weight: 650;
      line-height: 26px;
    }

    p {
      margin-top: var(--m-space-xs);
      color: var(--m-muted);
      font-size: var(--m-font-body);
    }
  }

  .mango-personal-profile__details {
    margin: var(--m-page-gap) 0 0;
  }

  .mango-personal-profile__detail {
    display: grid;
    grid-template-columns: 112px minmax(0, 1fr);
    align-items: center;
    min-width: 0;
    padding: var(--m-space-md) 0;
    border-bottom: 1px solid var(--m-border);

    dt {
      color: var(--m-muted);
      font-size: var(--m-font-body);
    }

    dd {
      overflow: hidden;
      margin: 0;
      color: var(--m-text);
      font-size: var(--m-font-body);
      text-align: left;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  }

  .mango-personal-profile__actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--m-page-gap);
    margin-top: var(--m-card-padding);
  }
</style>
