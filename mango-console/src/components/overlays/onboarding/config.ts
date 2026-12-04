import type { GuideConfigKey, GuidePage } from '@/api/user/config-types'
import type { GuideStep } from './types'

export function guideConfigKey(page: GuidePage = 'home'): GuideConfigKey {
  return `first_login_guide_${page}`
}
export function isGuideConfigKey(key: string): boolean {
  return ['home', 'ui_page', 'ui_elements', 'ui_steps', 'ui_case', 'ui_case_details', 'api_case', 'api_case_details', 'report', 'tasks']
    .some(page => key === `first_login_guide_${page}`)
}

export function guidePage(path: string): GuidePage | undefined {
  if (path === '/index/home') return 'home'
  if (path === '/report/index') return 'report'
  if (path === '/timing/tasks/index') return 'tasks'
  if (path.startsWith('/uitest/page/elements')) return 'ui_elements'
  if (path.startsWith('/uitest/page-steps/')) return 'ui_steps'
  if (path === '/uitest/page/index') return 'ui_page'
  if (path.startsWith('/uitest/case/details')) return 'ui_case_details'
  if (path === '/uitest/case/index') return 'ui_case'
  if (path.startsWith('/apitest/case/details')) return 'api_case_details'
  if (path === '/apitest/case/index') return 'api_case'
}

function mcpGuideSteps(): GuideStep[] {
  return [
    { title: '通过 MCP 让智能助手使用平台', description: 'MCP 智能接入可让支持 MCP 的智能助手查询平台资料、维护测试资产并分析执行结果。它不仅能查报告，也能协助组织自动化测试工作。', targets: ['mcp-workbench'] },
    { title: '连接你的智能助手', description: '复制当前平台的 MCP 地址，使用“查看配置”或“复制一键安装说明”完成客户端配置。连接时使用你自己的 APIKey，不要分享凭据。', targets: ['mcp-endpoint', 'mcp-actions'] },
    { title: '了解可用能力', description: '这里列出 API、UI、Pytest、数据工厂、测试报告、定时任务、监控等能力。悬停能力卡片可查看具体说明，助手可在你的权限范围内调用。', targets: ['mcp-capabilities'] },
    { title: '从一条明确指令开始', description: '例如：查询最近失败的测试报告并分析失败原因；查找指定模块的测试用例；为指定表创建数据工厂模板并预览。说明项目、环境和目标，能帮助助手准确定位。', targets: ['mcp-prompt'] },
    { title: '确认后再执行修改', description: '涉及创建或修改用例、配置任务、生成数据和执行测试时，先检查助手给出的范围、环境与参数，再按需要授权操作。引导不会替你连接或执行任何任务。', targets: ['mcp-workbench'] },
  ]
}

export function pageGuideSteps(page: GuidePage): GuideStep[] {
  const environment = { title: '确认项目与环境', description: '先在项目导航中选择项目、产品和模块，再确认顶部被测环境。引导只介绍界面，不会修改选择或执行用例。', targets: ['project-navigation', 'environment'] }
  if (page === 'home') return [
    { title: '认识首页工作台', description: '首页汇总自动化执行质量、风险待办和即将执行的任务。点击卡片中的直达入口，可查看对应业务详情。', targets: ['home-workbench'] },
    { title: '使用业务导航', description: '左侧菜单按 UI、API、报告和任务等业务组织。进入对应页面时，会自动介绍该页面的操作区域。', targets: ['navigation'] },
    { title: '选择被测环境', description: '顶部环境是后续执行时的默认环境，执行前请确认选择；头像菜单可打开个人信息和新手引导。', targets: ['environment'] },
    { title: '获取帮助与接入能力', description: '资源中心提供执行器下载和帮助文档；MCP 智能接入支持通过智能助手操作平台。', targets: ['home-resources'] },
    ...mcpGuideSteps(),
  ]
  if (page === 'ui_page') return [environment,
    { title: '维护页面对象', description: '在这里按业务页面组织页面对象。先搜索已有页面，再新增页面，避免重复维护。', targets: ['ui-page-list'] },
    { title: '维护页面元素', description: '从页面记录进入元素管理，配置定位方式与定位值；这些元素可被页面步骤复用。', targets: ['ui-page-list'] },
  ]
  if (page === 'ui_elements') return [
    { title: '配置元素定位', description: '为当前页面维护可复用的元素定位。使用清晰名称，并检查定位方式、定位值与实际页面是否一致。', targets: ['ui-element-list'] },
    { title: '检查元素可用性', description: '修改定位后，先在实际页面验证，再用于页面步骤和测试用例，减少重复定位配置。', targets: ['ui-element-list'] },
  ]
  if (page === 'ui_steps') return [environment,
    { title: '编排可复用页面步骤', description: '页面步骤将元素操作、输入和检查组合为可复用流程。先确认步骤顺序和参数，再在用例中引用。', targets: ['ui-step-list', 'case-details'] },
  ]
  if (page.endsWith('_details')) return [
    { title: '检查用例配置', description: page.startsWith('ui') ? '检查页面步骤、输入、断言和执行器。调试前请确认执行器在线及被测环境正确。' : '检查授权、输入、前置准备、执行编排与断言，确认使用正确的被测环境。', targets: ['case-details'] },
    { title: '主动执行并查看结果', description: '准备完成后，由你主动发起调试或执行；执行后查看步骤结果、失败原因与执行报告。引导不会触发执行或保存。', targets: ['case-details'] },
  ]
  if (page === 'report') return [
    { title: '筛选执行报告', description: '按项目、环境、执行结果与日期缩小范围，并从图表了解执行量和结果分布。', targets: ['report-results'] },
    { title: '定位失败步骤', description: '进入报告明细查看失败原因和步骤结果，再比较历史记录。待开始、进行中的报告会持续更新。', targets: ['report-results'] },
  ]
  if (page === 'tasks') return [
    { title: '配置定时任务与任务组', description: '选择用例、环境与触发规则，通过任务组组织连续执行。启用前请核对执行范围和通知配置。', targets: ['tasks'] },
    { title: '查看最近执行质量', description: '从任务记录查看触发状态和最近报告，再决定是否重试或调整配置。引导不会启用、触发或修改任务。', targets: ['tasks'] },
  ]
  return [environment,
    { title: '搜索并查看用例', description: '通过名称、ID 和多选条件查找用例。点击名称进入详情，先检查配置再执行。', targets: ['case-search', 'case-list'] },
    { title: '使用用例操作', description: page === 'ui_case' ? 'UI 用例组合页面步骤和断言。执行前确认被测环境及执行器在线，完成后查看执行报告。' : 'API 用例组织接口、输入、步骤与断言。执行前确认环境和授权，完成后查看执行报告。', targets: ['case-list'] },
  ]
}

export const guideKey = guideConfigKey()
