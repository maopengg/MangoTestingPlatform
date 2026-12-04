import { post } from '@/api/http'
import type { Response } from '@/api/http'

export function loginAccount(username: string, password: string): Promise<Response<unknown>> {
  return post<unknown>({ url: '/login', data: { username, password, type: 1 } })
}

export function registerAccount(name: string, email: string): Promise<Response<unknown>> {
  return post<unknown>({ url: '/register', data: { name, email } })
}

export interface NonEmailRegistrationPayload {
  username: string
  name: string
  password: string
  confirm_password: string
}

export function registerWithoutEmail(data: NonEmailRegistrationPayload): Promise<Response<unknown>> {
  const { username, name, password, confirm_password } = data
  return post<unknown>({
    url: '/register',
    data: { registration_method: 'account', username, name, password, confirm_password },
  })
}

export function resetAccountPassword(email: string): Promise<Response<unknown>> {
  return post<unknown>({ url: '/reset-password', data: { email } })
}
