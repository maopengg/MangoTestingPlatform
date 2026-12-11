import type { GuideConfigKey, GuidePage } from '@/api/user/config-types'
import type { GuideStep } from './types'

const pagePaths: Record<GuidePage, string> = {
  home: '/index/home',
  product: '/config/product/index',
  test_object: '/config/test-object/index',
  api_coverage: '/apitest/module-coverage/index',
  api_service: '/apitest/info/details',
  api_case: '/apitest/case/index',
  api_case_details: '/apitest/case/details',
  ui_elements: '/uitest/page/elements',
  ui_steps: '/uitest/page/steps/details',
  ui_case_details: '/uitest/case/details',
  pytest_repository: '/pytest/repository/index',
  pytest_binding: '/pytest/product/index',
  pytest_case: '/pytest/case/index',
  report: '/report/system/details',
  tasks: '/timing/tasks/index',
  data_template: '/data-factory/template/preview',
  perf_scenario: '/perf/scenario/details',
  evaluation_case: '/evaluation/case/details',
}

export function guideConfigKey(page: GuidePage = 'home'): GuideConfigKey {
  return `first_login_guide_${page}`
}

export function isGuideConfigKey(key: string): key is GuideConfigKey {
  return Object.keys(pagePaths).some(page => key === `first_login_guide_${page}`)
}

export function guidePage(path: string): GuidePage | undefined {
  return (Object.keys(pagePaths) as GuidePage[]).find(page => pagePaths[page] === path)
}

const guides: Record<GuidePage, GuideStep[]> = {
  home: [
    { title: '切换被测环境', description: '将鼠标移到右上角的环境名称，选择本次要测的环境。开始执行前，确认顶部显示的是目标环境。', targets: ['environment'] },
    { title: '把 MCP 接入客户端', description: '点击「复制一键安装说明」，粘贴到 Codex 等支持 MCP 的客户端完成配置。手动安装时，点「查看配置」，使用当前账号的 APIKey。', targets: ['mcp-actions'] },
    { title: '通过 MCP 找到适合的 Skill', description: '连上后，让客户端读取 Skill 目录，再按任务读对应 Skill 的用法。也可以直接打开首页的「Skill 中心」浏览。', targets: ['home-skills'], prompt: '通过芒果测试平台 MCP 查看可用的 Skill。我想根据代码补齐 API 自动化覆盖，请找出适合的 Skill，读完后告诉我需要准备什么，以及第一步怎么做。' },
    { title: '联系作者或加入交流群', description: '打开「联系作者」，扫码添加作者微信，或查看交流群二维码和入群条件。', targets: ['home-contact'] },
    { title: '在个人中心管理设置', description: '将鼠标移到右上角头像，选择「个人中心」。可在「个人信息」改密码，在「通知订阅」调整消息接收，在「用户配置」查看偏好或清除对应引导记录。', targets: ['personal-center'] },
  ],
  product: [
    { title: '建立产品归属', description: '新增产品时先选择所属项目，填写产品名称，再选 UI 端和 API 端类型。接口、用例和测试对象都可以归到这个产品。', targets: ['product-create', 'product-config'] },
    { title: '设置负责人和模块', description: '配置产品负责人，供 API 用例预发布使用。再从产品行的「模块」建立业务层级，让接口和用例归到对应模块。', targets: ['product-config'] },
  ],
  test_object: [
    { title: '为环境配置测试对象', description: '新增测试对象时选择项目／产品、被测环境和自动化类型，再填写默认地址。运行测试时，产品和环境决定要使用哪条配置。', targets: ['test-object-create', 'test-object-config'] },
    { title: '按条件匹配地址', description: '同一环境有多个地址时，可按缓存键中的条件值配置映射。条件没有命中时会使用默认地址。', targets: ['test-object-config'] },
    { title: '检查网络地址能否访问', description: '保存后在操作列点「测试」，检查平台服务器能否解析域名、连接目标端口。实际业务响应和登录态需在对应测试里验证。', targets: ['test-object-config'] },
  ],
  api_coverage: [
    { title: '准备源码和 MCP', description: '先在首页安装并连接平台 MCP，再用 Codex 打开被测源码仓库。在本页选定要补覆盖的项目、产品和模块。', targets: ['project-navigation', 'api-coverage'] },
    { title: '用一句话列出覆盖缺口', description: '让助手先读取适用的 API 自动化 Skill，结合源码和已有接口、用例梳理缺口。把当前模块和目标环境告诉助手。', targets: ['api-coverage'], prompt: '使用芒果测试平台 MCP，找到并阅读适合根据代码创建 API 自动化用例的 Skill。结合当前仓库和平台已有用例，列出我指定模块的覆盖缺口和拟新增用例，等我确认范围后再补齐。' },
    { title: '验证补齐的用例', description: '确认范围后，让助手补齐用例并在目标环境验证。回到「接口覆盖」和「Case明细」核对结果，再提交验证通过的用例预发布。', targets: ['api-coverage'] },
  ],
  api_service: [
    { title: '组装一次请求', description: '在配置项中填写请求头、参数和请求体。地址由产品对应的测试对象和当前环境提供，接口配置中填写路径。', targets: ['api-service-config', 'api-service-actions'] },
    { title: '调试后固定配置版本', description: '执行一次调试查看响应，再配置字段提取和断言。确认请求和检查都符合预期后，再保存对应配置版本。', targets: ['api-service-actions'] },
  ],
  api_case: [
    { title: '确认即将执行的版本', description: '在列表上看清编辑态、预发布和已发布。列表执行会使用所在行对应的版本，执行后从「历史结果」回看。', targets: ['case-list'] },
    { title: '从编辑态走到发布', description: '调试通过后先「提交预发布」，验证预发布候选，再「通过发布」。候选仍需修改时可退回未发布。', targets: ['case-list'] },
  ],
  api_case_details: [
    { title: '把接口串成业务流程', description: '在执行编排中按业务顺序加接口。前一步提取的响应字段可作为后续步骤的参数，再用断言核对关键结果。', targets: ['case-details'] },
    { title: '用调试结果定位问题', description: '确认执行环境和授权后发起调试。打开失败步骤的请求、响应和断言结果，判断是参数、服务响应还是检查条件有问题。', targets: ['case-details'] },
  ],
  ui_elements: [
    { title: '定义可复用的元素定位', description: '为当前页面维护元素，选择定位方式并填写定位值。给元素起业务名称，方便多个页面步骤引用同一个定位。', targets: ['ui-element-list'] },
    { title: '在目标页面验证定位', description: '用目标环境打开页面，确认定位能找到预期元素。页面改版后，优先修正这里的定位，再回归引用它的流程。', targets: ['ui-element-list'] },
  ],
  ui_steps: [
    { title: '把页面操作编排成步骤', description: '引用已经配置的页面元素，把点击、输入、等待和检查按业务顺序编排。', targets: ['ui-step-workbench'] },
    { title: '用参数复用流程', description: '把会变化的输入做成参数，调试步骤顺序和检查结果，再到界面用例里引用这组步骤。', targets: ['ui-step-workbench'] },
  ],
  ui_case_details: [
    { title: '组装界面用例', description: '引用页面步骤，填入本次用例的参数和预期结果，把多个页面动作串成一条可重复执行的流程。', targets: ['case-details'] },
    { title: '调试并定位失败动作', description: '确认执行器在线和被测环境正确，再执行调试。失败时打开对应步骤，查看失败的操作、元素定位或检查结果。', targets: ['case-details'] },
  ],
  pytest_repository: [
    { title: '接入测试代码仓库', description: '点击「新增仓库」，填写仓库地址和访问配置，选择包含测试代码的默认分支。', targets: ['pytest-repository-create'] },
    { title: '把仓库交给项目使用', description: '保存仓库后，进入「项目绑定」导入具体测试项目。一个仓库里的不同目录可以对应各自的项目绑定。', targets: ['pytest-repository-create'] },
  ],
  pytest_binding: [
    { title: '从仓库导入项目', description: '点击「导入项目」，选择测试代码仓库、分支和项目目录，再指定它在平台上归属的项目／产品。', targets: ['pytest-binding-create'] },
    { title: '确认同步范围', description: '在绑定详情核对分支和目录链路，再去「Pytest用例」同步。目录选错时，同步拿到的用例范围也会不同。', targets: ['pytest-binding-config', 'pytest-binding-create'] },
  ],
  pytest_case: [
    { title: '同步仓库中的用例', description: '点击「更新目录」选择已绑定的项目，同步后在目录树和用例详情核对范围及代码来源。', targets: ['pytest-case-sync'] },
    { title: '执行用例并查看结果', description: '选中用例后确认目标环境和执行配置。执行完成后打开「执行结果」，查看失败用例及对应日志。', targets: ['pytest-case-result', 'pytest-case-sync'] },
  ],
  report: [
    { title: '从失败用例找到失败步骤', description: '在报告中打开失败用例，定位失败步骤。按报告类型查看请求、响应、断言、日志或截图。', targets: ['report-failures', 'report-detail'] },
    { title: '核对执行上下文', description: '记录用例、环境和版本，再与同一用例的历史执行对照，区分偶发失败和持续失败。', targets: ['report-detail'] },
  ],
  tasks: [
    { title: '把验证过的用例交给定时任务', description: '创建任务并加入已验证的用例，指定执行环境、触发规则和所需通知。有前后依赖时，先核对任务组的执行顺序。', targets: ['tasks'] },
    { title: '区分任务触发和用例结果', description: '在「触发记录」确认任务有没有按时启动，再到关联报告判断各条用例是否通过。', targets: ['tasks'] },
  ],
  data_template: [
    { title: '组织一组关联测试数据', description: '在模板中选择所需数据实体，配置字段生成规则和实体之间的依赖，让关联字段指向同一批生成的数据。', targets: ['data-template-config'] },
    { title: '预览、生成和清理', description: '先预览实际值和关联关系，确认目标环境后再生成。需要回收时，从对应执行记录核对清理范围，再清理本次数据。', targets: ['data-template-config'] },
  ],
  perf_scenario: [
    { title: '定义负载和性能目标', description: '为场景配置测试脚本、并发或负载阶段，以及响应时间和吞吐量等达标目标。', targets: ['perf-scenario-config'] },
    { title: '先验证配置，再执行目标负载', description: '先校验配置、预览 k6 脚本并小规模验证。正式执行后，结合响应时间、吞吐量和错误率判断是否达标。', targets: ['perf-scenario-config'] },
  ],
  evaluation_case: [
    { title: '固定数据版本和评分标准', description: '核对数据集版本、被评测目标和评分器，再配置质量门禁，保证不同执行结果可以按同一标准比较。', targets: ['evaluation-case-config'] },
    { title: '先抽样核对，再评测整批数据', description: '先检查少量样本的评分明细，确认输入和评分符合预期。整批执行后查看低分样本及未通过的门禁。', targets: ['evaluation-case-config'] },
  ],
}

export function pageGuideSteps(page: GuidePage): GuideStep[] {
  return guides[page]
}

export const guideKey = guideConfigKey()
