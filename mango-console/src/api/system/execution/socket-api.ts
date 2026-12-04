import { get, post, put } from '@/api/http'
import type {
  ActuatorConfigRequest, ActuatorConfigResult, ActuatorConfigUpdate, ActuatorConnectionRecord,
  ActuatorRecord, ActuatorRuntimeChange, CurrentActuatorStatus,
} from './actuator-types'

interface ActuatorListQuery { page?: number; pageSize?: number }

export function getSystemSocketAllUserSum() {
  return get<{ sum: number }>({
    url: '/system/socket/all/user/sum',
    data: () => {
      return {}
    },
  })
}

export function getSystemSocketUserList(data: ActuatorListQuery) {
  return get<ActuatorRecord[]>({
    url: '/system/socket/user/list',
    data: () => {
      return data
    },
  })
}

export function getSystemSocketCurrentActuatorStatus() {
  return get<CurrentActuatorStatus>({
    url: '/system/socket/current/actuator/status',
    data: () => {
      return {}
    },
  })
}

export function getSystemSocketAllUserList(data: ActuatorListQuery) {
  return get<ActuatorConnectionRecord[]>({
    url: '/system/socket/all/user/list',
    data: () => {
      return data
    },
  })
}

export function getSystemSocketPutOpenStatus(username: string, status: 0 | 1 | boolean) {
  return put<ActuatorRuntimeChange & { is_open: boolean }>({
    url: '/system/socket/put/user/open/status',
    data: () => {
      return {
        username: username,
        status: status,
      }
    },
  })
}

export function getSystemSocketPutDebug(username: string, status: 0 | 1 | boolean) {
  return put<ActuatorRuntimeChange & { debug: boolean }>({
    url: '/system/socket/put/user/debug',
    data: () => {
      return {
        username: username,
        status: status,
      }
    },
  })
}

export function postSystemSocketActuatorConfigRequest(username: string) {
  return post<ActuatorConfigRequest>({
    url: '/system/socket/actuator/config/request',
    data: () => ({ username }),
  })
}

export function getSystemSocketActuatorConfigResult(requestId: string) {
  return get<ActuatorConfigResult>({
    url: '/system/socket/actuator/config/result',
    data: () => ({ request_id: requestId }),
  })
}

export function putSystemSocketActuatorConfig(username: string, config: ActuatorConfigUpdate) {
  return put<ActuatorConfigRequest>({
    url: '/system/socket/actuator/config',
    data: () => ({ username, config }),
  })
}

export function getSystemSocketActuatorConfigSaveResult(requestId: string) {
  return get<ActuatorConfigResult>({
    url: '/system/socket/actuator/config/save-result',
    data: () => ({ request_id: requestId }),
  })
}

export function getSystemSocketNewBrowser(id: number | null, is_recording: 0 | 1) {
  return get<null>({
    url: '/system/socket/new/browser',
    data: () => {
      return {
        id: id,
        is_recording: is_recording,
      }
    },
  })
}
