import { defineStore } from 'pinia'
import { getUserConfig, updateUserConfig } from '@/api/user/user'
import { createFirstLoginGuide } from '@/hooks/app/useFirstLoginGuide'
import useUserStore from './user'
import { guideConfigKey } from '@/components/overlays/onboarding/config'

export default defineStore('user-onboarding', () => {
  const user = useUserStore()
  return createFirstLoginGuide({
    identity: () => user.token && user.userId ? `${user.userId}:${user.token}` : '',
    read: () => getUserConfig(undefined, { token: user.token }),
    write: (value, page) => updateUserConfig([{ key: guideConfigKey(page), value }], { token: user.token }),
  })
})
