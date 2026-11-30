import { defineStore } from 'pinia'
import { UserState } from '../types'
import store from '../pinia'
import { disconnectWebSocket } from '@/utils/connection/socket'

import Avatar from '@/assets/img_avatar.gif'

const defaultAvatar = Avatar

const useUserStore = defineStore('user-info', {
  state: () => {
    return {
      userId: 0,
      roleId: 0 as number | null,
      token: '',
      userName: '',
      nickName: '',
      avatar: defaultAvatar,
      password: '',
      selected_environment: null,
      selected_environment_title: '选择测试环境',
      is_super_admin: false,
    }
  },
  actions: {
    saveUser(userInfo: UserState, password: string) {
      return new Promise<UserState>((resolve) => {
        this.userId = userInfo.userId
        this.roleId = userInfo.roleId
        this.token = userInfo.token
        this.userName = userInfo.userName
        this.nickName = userInfo.name
        this.password = password
        this.avatar = userInfo.avatar || defaultAvatar
        this.selected_environment = userInfo.selected_environment
        this.is_super_admin = !!userInfo.is_super_admin
        resolve(userInfo)
      })
    },
    isTokenExpire() {
      return !this.token
    },
    changeNickName(newNickName: string) {
      this.nickName = newNickName
    },
    logout() {
      return new Promise<void>((resolve) => {
        // 先断开 WebSocket
        disconnectWebSocket()

        // 清理用户数据
        this.$reset()
        localStorage.clear()
        sessionStorage.clear()
        resolve()
      })
    },
  },
  presist: {
    enable: true,
    resetToState: true,
    option: {
      exclude: [],
    },
  },
})

export default useUserStore

export function useUserStoreContext() {
  return useUserStore(store)
}
