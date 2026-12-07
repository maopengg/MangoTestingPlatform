import { Message } from '@arco-design/web-vue'
import { ref } from 'vue'

function parseJson(value: unknown) {
  if (typeof value !== 'string') return value
  const text = value.trim()
  if (!text || (!text.startsWith('{') && !text.startsWith('['))) return value
  try {
    return JSON.parse(text)
  } catch {
    return value
  }
}

function entries(value: unknown): Array<[string, unknown]> {
  const parsed = parseJson(value)
  if (!parsed) return []
  if (!Array.isArray(parsed)) return typeof parsed === 'object' ? Object.entries(parsed) : []
  return parsed
    .map((item) => {
      if (Array.isArray(item)) return [item[0], item[1]] as [string, unknown]
      if (!item || typeof item !== 'object') return null
      const key = item.key ?? item.name
      return key ? ([key, item.value ?? item.val] as [string, unknown]) : null
    })
    .filter(Boolean) as Array<[string, unknown]>
}

function quote(value: unknown) {
  return `'${String(value ?? '').replace(/'/g, `'\\''`)}'`
}

interface ScenarioCurlItem {
  requireRecordedMethod?: boolean
  result_data?: {
    request?: Record<string, unknown>
    response?: Record<string, unknown>
  }
  method?: string
  url?: string
  headers?: unknown
}

function getRequestData(item: ScenarioCurlItem) {
  const result = item?.result_data || {}
  const request = result.request || {}
  const response = result.response || {}
  return {
    request,
    response,
    params: response.request_params ?? request.params,
    body: response.request_body ?? request.request_body ?? request.data ?? request.json,
    files: response.request_file ?? request.request_files ?? request.file,
  }
}

function buildCurl(item: ScenarioCurlItem) {
  const { request, response, params, body, files } = getRequestData(item)
  if (item.requireRecordedMethod && !request.method && !response.request_method && !item.method) {
    throw new Error('该历史结果未记录请求方法，无法准确生成 cURL，请重新执行接口后复制')
  }
  const method = String(
    request.method || response.request_method || item?.method || 'GET'
  ).toUpperCase()
  const rawUrl = request.url || response.url || response.request_url || item?.url
  if (!rawUrl) throw new Error('暂无实际请求 URL，请先执行该场景后再复制 cURL')
  const query = entries(params)
    .filter(([, value]) => value !== undefined && value !== null && value !== '')
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`)
    .join('&')
  const url = query && !String(rawUrl).includes('?') ? `${rawUrl}?${query}` : String(rawUrl)
  const headers = entries(response.request_headers ?? request.headers ?? item?.headers).filter(
    ([key, value]) =>
      key && String(key).trim().toLowerCase() !== 'accept-encoding' &&
      value !== undefined && value !== null && value !== ''
  )
  const parts = [`curl --location --compressed --request ${quote(method)} ${quote(url)}`]
  headers.forEach(([key, value]) => parts.push(`  --header ${quote(`${key}: ${value}`)}`))
  const fileEntries = entries(files)
  const multipart =
    fileEntries.length > 0 ||
    headers.some(
      ([key, value]) =>
        String(key).toLowerCase() === 'content-type' &&
        String(value).toLowerCase().includes('multipart/form-data')
    )
  if (multipart) {
    fileEntries.forEach(([key, value]) => parts.push(`  --form ${quote(`${key}=@${value}`)}`))
    entries(body).forEach(([key, value]) => parts.push(`  --form ${quote(`${key}=${value}`)}`))
  } else if (body !== undefined && body !== null && body !== '') {
    const parsedBody = parseJson(body)
    parts.push(
      `  --data-raw ${quote(
        typeof parsedBody === 'string' ? parsedBody : JSON.stringify(parsedBody)
      )}`
    )
  }
  return parts.join(' \\\n')
}

async function copyText(text: string) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text)
    return
  }
  const textarea = document.createElement('textarea')
  textarea.value = text
  textarea.setAttribute('readonly', 'readonly')
  textarea.style.position = 'fixed'
  textarea.style.left = '-9999px'
  document.body.appendChild(textarea)
  textarea.select()
  const copied = document.execCommand('copy')
  document.body.removeChild(textarea)
  if (!copied) throw new Error('copy failed')
}

export function useScenarioCurl() {
  const copying = ref(false)
  async function copyScenarioCurl(item: ScenarioCurlItem) {
    if (copying.value) return
    copying.value = true
    try {
      await copyText(buildCurl(item))
      Message.success('复制 cURL 成功')
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : ''
      Message.error(message || '复制 cURL 失败')
    } finally {
      copying.value = false
    }
  }
  return { copying, copyScenarioCurl }
}
