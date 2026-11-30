<template>
  <div class="mango-coverage-overview">
    <div
      class="mango-coverage-overview__scroll mango-native-scrollbar"
      role="region"
      aria-label="覆盖概览内容"
      tabindex="0"
    >
      <div class="mango-coverage-overview__layout">
        <div
          class="mango-workbench-scroll-x mango-coverage-overview__charts-scroll"
          role="region"
          aria-label="覆盖统计图表，可横向滚动"
          tabindex="0"
        >
          <div class="mango-coverage-overview__charts">
            <section class="mango-section-card mango-coverage-overview__panel">
              <header class="mango-section-title"
                ><div class="mango-section-title__main"
                  ><h2>① 模块接口扫描进度</h2><p>完整清单盘点；版本变化单列复核</p></div
                ></header
              >
              <MangoPanelSpin
                :loading="inventoryLoading"
                class="mango-coverage-overview__chart-spin"
              >
                <div ref="scanChart" class="mango-coverage-overview__chart"></div>
              </MangoPanelSpin>
            </section>
            <section class="mango-section-card mango-coverage-overview__panel">
              <header class="mango-section-title"
                ><div class="mango-section-title__main"
                  ><h2>② 接口分析进度</h2><p>业务全景图和场景分析</p></div
                ></header
              >
              <MangoPanelSpin :loading="loading" class="mango-coverage-overview__chart-spin">
                <div
                  v-if="loading || data?.summary.interface_count"
                  ref="entryChart"
                  class="mango-coverage-overview__chart"
                  role="img"
                  :aria-label="entryDescription"
                ></div>
                <div
                  v-if="!loading && !data?.summary.interface_count"
                  class="mango-empty-state mango-coverage-overview__chart-empty"
                  >暂无已发现接口</div
                >
              </MangoPanelSpin>
            </section>
            <section class="mango-section-card mango-coverage-overview__panel">
              <header class="mango-section-title"
                ><div class="mango-section-title__main"
                  ><h2>③ 用例自动化进度</h2><p>有效自动化场景完成情况</p></div
                ></header
              >
              <MangoPanelSpin :loading="loading" class="mango-coverage-overview__chart-spin">
                <div
                  v-if="loading || statusTotal"
                  ref="statusChart"
                  class="mango-coverage-overview__chart"
                  role="img"
                  :aria-label="statusDescription"
                ></div>
                <div v-else class="mango-empty-state mango-coverage-overview__chart-empty"
                  >暂无自动化场景</div
                >
              </MangoPanelSpin>
            </section>
            <section class="mango-section-card mango-coverage-overview__panel">
              <header class="mango-section-title"
                ><div class="mango-section-title__main"
                  ><h2>④ 接口覆盖率</h2><p>分析完成且全部目标场景有效完成才算覆盖</p
                  ><p v-if="data?.summary.excluded_interface_count"
                    >已排除 {{ data.summary.excluded_interface_count }} 个接口，不计入分母</p
                  ></div
                ></header
              >
              <MangoPanelSpin :loading="loading" class="mango-coverage-overview__chart-spin">
                <div
                  v-if="loading || data?.summary.interface_count"
                  ref="coverageChart"
                  class="mango-coverage-overview__chart"
                  role="img"
                  :aria-label="coverageDescription"
                ></div>
                <div v-else class="mango-empty-state mango-coverage-overview__chart-empty"
                  >暂无已发现接口</div
                >
              </MangoPanelSpin>
            </section>
          </div>
        </div>
        <section class="mango-section-card mango-coverage-overview__panel">
          <header class="mango-section-title mango-coverage-overview__toolbar">
            <div class="mango-section-title__main"
              ><h2>模块进度</h2
              ><p>{{
                modulesLoading
                  ? '正在加载模块进度…'
                  : `当前 ${pagination.pageCount} 个模块，点击分析或自动化进度查看明细`
              }}</p></div
            >
            <div class="mango-section-actions mango-coverage-overview__filters">
              <a-input
                v-model="keyword"
                class="mango-coverage-overview__search"
                placeholder="搜索模块路径"
                allow-clear
                size="small"
                @blur="scheduleSearch"
                @mouseleave="scheduleSearch"
                @clear="scheduleSearch"
                @press-enter="searchModules"
              />
              <label
                v-for="group in overviewFilterGroups"
                :key="group.key"
                class="mango-coverage-overview__filter-field"
              >
                <span>{{ group.label }}</span>
                <a-select
                  v-model="progressFilters[group.key]"
                  :options="group.options"
                  multiple
                  allow-clear
                  :max-tag-count="1"
                  placeholder="全部"
                  class="mango-coverage-overview__filter"
                  size="small"
                  :aria-label="group.label"
                />
              </label>
            </div>
          </header>
          <div
            ref="moduleTableRegion"
            class="mango-coverage-overview__table"
            @wheel="handleModuleTableWheel"
          >
            <StickyHorizontalTable :scroll-x="overviewModuleScrollX">
              <a-table
                class="mango-native-scroll-table"
                :data="modules"
                :columns="overviewModuleColumns"
                :loading="modulesLoading"
                :bordered="false"
                :pagination="false"
                :scroll="{ x: overviewModuleScrollX, y: overviewModuleScrollY }"
                row-key="id"
                size="small"
              >
                <template #scan="{ record }">
                  <a-tooltip :content="record.inventory_reason || scanLabel(record)">
                    <span>{{ scanLabel(record) }}</span>
                  </a-tooltip>
                </template>
                <template #entry="{ record }">
                  <button
                    class="mango-coverage-overview__progress"
                    :aria-label="`查看${record.name}的接口分析明细`"
                    @click="drill(record, 'interfaces')"
                  >
                    <span
                      ><b>{{ rate(record.analysis_rate) }}</b
                      ><small
                        >{{ record.analyzed_interface_count }} / {{ record.interface_count }}</small
                      ></span
                    >
                    <a-progress
                      :percent="(record.analysis_rate || 0) / 100"
                      color="var(--m-chart-1)"
                      :show-text="false"
                      size="small"
                    />
                  </button>
                </template>
                <template #automation="{ record }">
                  <button
                    class="mango-coverage-overview__progress"
                    :aria-label="`查看${record.name}的自动化场景明细`"
                    @click="drill(record, 'cases')"
                  >
                    <span
                      ><b>完成率 {{ rate(record.automation_rate) }}</b
                      ><small>{{ record.completed_count }} / {{ record.target_count }}</small></span
                    >
                    <a-progress
                      :percent="(record.automation_rate || 0) / 100"
                      color="var(--m-chart-2)"
                      :show-text="false"
                      size="small"
                    />
                  </button>
                </template>
                <template #project_product="{ record }"
                  >{{ record.project_name }} / {{ record.product_name }}</template
                >
                <template #actions="{ record }">
                  <MangoTableActions
                    :actions="[{ label: '扫描记录', onClick: () => drill(record, 'scans') }]"
                  />
                </template>
                <template #empty
                  ><div class="mango-empty-state">{{
                    modulesLoading ? '正在加载模块进度…' : '当前条件没有模块。'
                  }}</div></template
                >
              </a-table>
            </StickyHorizontalTable>
          </div>
          <TableFooter
            compact-pages
            v-if="pagination.pageCount"
            :pagination="pagination"
            :show-refresh="false"
          />
        </section>
        <section class="mango-section-card mango-coverage-overview__panel">
          <header class="mango-section-title"
            ><div class="mango-section-title__main"
              ><h2>待完成接口</h2
              ><p
                >共 {{ data?.interface_gap_count ?? '—' }} 个，展示前 20
                个；点击模块进度可查看全部明细</p
              ></div
            ></header
          >
          <MangoPanelSpin :loading="loading" class="mango-coverage-overview__gaps-spin">
            <div v-if="!data?.interface_gaps.length" class="mango-empty-state">{{
              loading
                ? '正在加载待完成接口…'
                : '已发现接口暂无录入或自动化缺口，未扫描模块仍需扫描确认。'
            }}</div>
            <div
              v-for="item in data?.interface_gaps || []"
              :key="item.id"
              class="mango-coverage-overview__gap"
            >
              <div
                ><strong>{{ item.name }}</strong
                ><small>{{ item.module_path }} · {{ item.method }} {{ item.url }}</small></div
              >
              <span>{{ !item.bound ? '接口尚未正确录入' : '接口已录入' }}</span>
              <span
                >{{
                  item.target_count
                    ? `自动化 ${item.completed_count}/${item.target_count}`
                    : item.deferred_count
                    ? `暂不处理 ${item.deferred_count} 个场景`
                    : '尚无自动化场景'
                }}{{
                  item.target_count && item.deferred_count
                    ? ` · 暂不处理 ${item.deferred_count}`
                    : ''
                }}</span
              >
              <a-link @click="emit('interface', item.id)">查看场景</a-link>
            </div>
          </MangoPanelSpin>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import {
    computed,
    nextTick,
    onActivated,
    onBeforeUnmount,
    onDeactivated,
    onMounted,
    ref,
    watch,
  } from 'vue'
  import { dispose, use } from 'echarts/core'
  import { TitleComponent } from 'echarts/components'
  import useEcharts from '@/hooks/chart/useEcharts'
  import { scaleDensityPixels } from '@/hooks/app/useDisplayDensity'
  import MangoPanelSpin from '@/components/feedback/MangoPanelSpin.vue'
  import TableFooter from '@/components/table/TableFooter.vue'
  import MangoTableActions from '@/components/table/MangoTableActions.vue'
  import StickyHorizontalTable from '@/components/table/StickyHorizontalTable.vue'
  import { useCoverageOverviewSections } from '../composables/useCoverageOverviewSections'
  import type {
    CoverageOverviewStatistics,
    CoverageModuleOverview,
  } from '@/api/apitest/module-coverage'
  import type { CoverageTab } from '../types'
  import {
    getAutomationStatusData,
    getInterfaceCoverageData,
    getInterfaceAnalysisData,
    overviewFilterGroups,
    overviewModuleColumns,
    overviewModuleScrollX,
    overviewModuleScrollY,
  } from '../config'

  use([TitleComponent])

  const props = defineProps<{
    data?: CoverageOverviewStatistics
    loading: boolean
    error: boolean
    scope: Record<string, unknown>
    refreshKey?: number
  }>()
  const emit = defineEmits<{
    (event: 'retry'): void
    (
      event: 'drill',
      row: CoverageModuleOverview,
      tab: CoverageTab,
      query?: Record<string, string[]>
    ): void
    (event: 'interface', id: number): void
  }>()
  const {
    inventory,
    inventoryLoading,
    modules,
    modulesLoading,
    pagination,
    keyword,
    progressFilters,
    scheduleSearch,
    searchModules,
  } = useCoverageOverviewSections(
    () => props.scope,
    () => props.refreshKey
  )
  const moduleTableRegion = ref<HTMLElement>()
  function handleModuleTableWheel(event: WheelEvent) {
    if (event.ctrlKey || !event.cancelable || Math.abs(event.deltaY) <= Math.abs(event.deltaX))
      return
    const body = moduleTableRegion.value?.querySelector<HTMLElement>('.arco-table-body')
    if (!body || body.scrollHeight <= body.clientHeight) return
    // 表头等区域不在表体滚动链中，纵向滚轮仍交给同一表体；表体内部保持原生滚动。
    if (event.target instanceof Node && body.contains(event.target)) return
    const unit =
      event.deltaMode === 2 ? body.clientHeight : event.deltaMode === 1 ? scaleDensityPixels(20) : 1
    event.preventDefault()
    body.scrollTop += event.deltaY * unit
  }
  const scanChart = ref<HTMLElement>()
  const entryChart = ref<HTMLElement>()
  const coverageChart = ref<HTMLElement>()
  const statusChart = ref<HTMLElement>()
  const coverageData = computed(() =>
    props.data ? getInterfaceCoverageData(props.data.summary) : []
  )
  const coverageDescription = computed(
    () =>
      `以纳入覆盖接口总数为分母，已排除接口不计入，暂不处理不算已覆盖。${coverageData.value
        .map((item) => `${item.name} ${item.value} 个接口`)
        .join('，')}`
  )
  const entryData = computed(() => (props.data ? getInterfaceAnalysisData(props.data.summary) : []))
  const entryDescription = computed(() =>
    entryData.value.map((item) => `${item.name} ${item.value} 个接口`).join('，')
  )
  const projectScanSummary = inventory
  const statusData = computed(() => (props.data ? getAutomationStatusData(props.data.summary) : []))
  const statusTotal = computed(() => statusData.value.reduce((sum, item) => sum + item.value, 0))
  const statusPercent = (value: number) =>
    statusTotal.value ? ((value * 100) / statusTotal.value).toFixed(2) : '0.00'
  const statusDescription = computed(() =>
    statusData.value.map((item) => `${item.name} ${item.value} 个场景`).join('，')
  )
  let disposed = false,
    suspended = false,
    updateRequest = 0
  let observer: ResizeObserver | undefined
  let chartElements: HTMLElement[] = []
  const rate = (value: number | null | undefined) => (value == null ? '—' : `${value.toFixed(2)}%`)
  function scanLabel(row: CoverageModuleOverview) {
    if (row.inventory_status === 'review') return `版本待复核 · 盘点基线 #${row.inventory_scan_ids.join('、#')}`
    if (row.inventory_completed) return `接口清单已生效 #${row.inventory_scan_ids.join('、#')}`
    return row.latest_scan_id ? `未盘点 · 尚无完整清单 · 最近 #${row.latest_scan_id}` : '未盘点'
  }
  function drill(row: CoverageModuleOverview, tab: CoverageTab) {
    const query: Record<string, string[]> = {}
    if (tab === 'interfaces') {
      const selected = entryData.value.filter((item) =>
        progressFilters.analysis_progress.includes(item.filter)
      )
      if (selected.length) query.analysis_statuses = selected.map((item) => item.status)
      if (progressFilters.coverage_progress.length)
        query.coverage_statuses = [...progressFilters.coverage_progress]
    }
    emit('drill', row, tab, query)
  }
  const token = (name: string) =>
    getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  function donutStyle(
    _element: HTMLElement,
    rows: Array<{ name: string; value: number }>,
    unit: string,
    centerText?: string
  ) {
    const total = rows.reduce((sum, item) => sum + item.value, 0)
    const text = token('--m-text-2')
    return {
      textStyle: {
        fontFamily: getComputedStyle(document.documentElement).fontFamily,
        color: text,
        fontSize: 12,
      },
      title: {
        text: centerText ?? total.toLocaleString('zh-CN'),
        subtext: unit,
        left: '50%',
        top: '32%',
        textAlign: 'center',
        itemGap: 4,
        textStyle: { color: token('--m-text'), fontSize: 24, fontWeight: 600 },
        subtextStyle: { color: token('--m-muted'), fontSize: 11 },
      },
      legend: {
        show: true,
        bottom: 0,
        left: 'center',
        itemWidth: 9,
        itemHeight: 7,
        textStyle: { color: text, fontSize: 11 },
        data: rows.map((item) => item.name),
        selectedMode: false,
      },
    }
  }
  function donutSeries(element: HTMLElement, rows: Array<{ name: string; value: number }>) {
    const compact = element.clientWidth < scaleDensityPixels(460)
    const total = rows.reduce((sum, item) => sum + item.value, 0)
    return {
      type: 'pie',
      radius: compact ? ['40%', '58%'] : ['50%', '68%'],
      center: ['50%', '45%'],
      avoidLabelOverlap: true,
      label: {
        show: true,
        position: 'outside',
        color: token('--m-text-2'),
        fontSize: 11,
        lineHeight: 17,
        alignTo: 'edge',
        edgeDistance: 8,
        formatter(item: { name: string; value: number }) {
          const percent = total ? ((item.value * 100) / total).toFixed(2) : '0.00'
          return `${item.name}\n${item.value.toLocaleString('zh-CN')} 个 · ${percent}%`
        },
      },
      labelLine: { show: true, length: 12, length2: 8, lineStyle: { color: token('--m-muted') } },
      labelLayout: { hideOverlap: true },
      itemStyle: { borderColor: token('--m-surface'), borderWidth: 4, borderRadius: 6 },
      emphasis: { scale: false },
    }
  }
  function render() {
    if (disposed || suspended) return
    if (![scanChart.value, entryChart.value, coverageChart.value, statusChart.value].some(Boolean))
      return
    if (scanChart.value && !inventory.value) useEcharts(scanChart.value).clear()
    const text = token('--m-text-2')
    const tooltip = {
      trigger: 'item',
      confine: true,
      renderMode: 'richText',
      backgroundColor: token('--m-surface'),
      borderColor: token('--m-border'),
      textStyle: { color: text, fontSize: 12 },
      padding: 10,
    }
    if (scanChart.value && inventory.value) {
      const chart = useEcharts(scanChart.value)
      const rows = [
        { name: '已盘点', value: projectScanSummary.value?.inventoried_count || 0 },
        { name: '版本待复核', value: projectScanSummary.value?.inventory_review_count || 0 },
        { name: '未盘点', value: projectScanSummary.value?.uninventoried_count || 0 },
      ]
      chart.setOption(
        {
          ...donutStyle(scanChart.value, rows, '模块总数'),
          animation: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
          animationDuration: 280,
          color: [token('--m-success'), token('--m-chart-1'), token('--m-chart-5')],
          tooltip,
          series: [
            {
              ...donutSeries(scanChart.value, rows),
              data: [
                ...rows.map((item) => ({
                  ...item,
                  label: { show: item.value > 0 },
                  labelLine: { show: item.value > 0 },
                })),
              ],
            },
          ],
        },
        true
      )
      chart.off('click')
      chart.on('click', (event: { dataIndex: number }) => {
        progressFilters.inventory_progress = [['inventoried', 'inventory_review', 'scan'][event.dataIndex]]
      })
    }
    if (entryChart.value && props.data && !props.error) {
      const chart = useEcharts(entryChart.value)
      chart.setOption(
        {
          ...donutStyle(
            entryChart.value,
            entryData.value,
            '分析完成率',
            rate(props.data.summary.analysis_rate)
          ),
          animation: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
          animationDuration: 280,
          color: [
            token('--m-success'),
            token('--m-warning'),
            token('--m-danger'),
            token('--m-primary'),
            token('--m-chart-3'),
            token('--m-muted'),
          ],
          tooltip: {
            ...tooltip,
            formatter: (item: { name: string; value: number }) =>
              `${item.name}：${item.value.toLocaleString(
                'zh-CN'
              )} 个接口\n分析完成率 = 已分析 / 未排除接口`,
          },
          series: [
            {
              ...donutSeries(entryChart.value, entryData.value),
              label: {
                ...donutSeries(entryChart.value, entryData.value).label,
                formatter: (item: { name: string; value: number }) =>
                  `${item.name}\n${item.value.toLocaleString('zh-CN')} 个`,
              },
              data: entryData.value.map((item) => ({
                ...item,
                label: { show: item.value > 0 },
                labelLine: { show: item.value > 0 },
              })),
            },
          ],
        },
        true
      )
      chart.off('click')
      chart.on('click', (event: { dataIndex: number }) => {
        const filter = entryData.value[event.dataIndex]?.filter
        progressFilters.analysis_progress = filter ? [filter] : []
      })
    }
    if (coverageChart.value && props.data && !props.error) {
      const chart = useEcharts(coverageChart.value)
      chart.setOption(
        {
          ...donutStyle(
            coverageChart.value,
            coverageData.value,
            '接口覆盖率',
            rate(props.data.summary.interface_coverage_rate)
          ),
          animation: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
          animationDuration: 280,
          color: [
            token('--m-success'),
            token('--m-chart-1'),
            token('--m-warning'),
            token('--m-chart-5'),
          ],
          tooltip,
          series: [
            { ...donutSeries(coverageChart.value, coverageData.value), data: coverageData.value },
          ],
        },
        true
      )
      chart.off('click')
      chart.on('click', (event: { dataIndex: number }) => {
        const filter = ['covered', 'partial', 'uncovered', 'deferred'][event.dataIndex]
        progressFilters.coverage_progress = filter ? [filter] : []
      })
    }
    if (statusChart.value && props.data && !props.error) {
      const chart = useEcharts(statusChart.value)
      chart.setOption(
        {
          ...donutStyle(statusChart.value, statusData.value, '场景总数'),
          animation: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
          animationDuration: 280,
          color: [token('--m-success'), token('--m-warning'), token('--m-chart-5')],
          tooltip: {
            ...tooltip,
            formatter: (item: { name: string; value: number }) =>
              `${item.name}：${item.value} 个场景（${statusPercent(item.value)}%）`,
          },
          series: [
            {
              ...donutSeries(statusChart.value, statusData.value),
              data: statusData.value.map((item) => ({
                ...item,
                label: { show: item.value > 0 },
                labelLine: { show: item.value > 0 },
              })),
            },
          ],
        },
        true
      )
      chart.off('click')
      chart.on('click', (event: { dataIndex: number }) => {
        const filter = ['automation_completed', 'case', 'automation_deferred'][event.dataIndex]
        progressFilters.automation_progress = filter ? [filter] : []
      })
    }
  }
  function resize() {
    if (disposed || suspended) return
    for (const element of [
      scanChart.value,
      entryChart.value,
      coverageChart.value,
      statusChart.value,
    ])
      if (element) useEcharts(element).resize()
    render()
  }
  async function update() {
    const request = ++updateRequest
    await nextTick()
    if (disposed || suspended || request !== updateRequest) return
    observer?.disconnect()
    const current = [
      scanChart.value,
      entryChart.value,
      coverageChart.value,
      statusChart.value,
    ].filter((element): element is HTMLElement => !!element)
    for (const element of chartElements) if (!current.includes(element)) dispose(element)
    chartElements = current
    for (const element of [
      scanChart.value,
      entryChart.value,
      coverageChart.value,
      statusChart.value,
    ])
      if (element) observer?.observe(element)
    render()
  }
  watch(
    () => [props.data, props.error, props.loading, inventory.value, inventoryLoading.value],
    update
  )
  function attach() {
    window.addEventListener('mango-theme-change', render)
    window.addEventListener('mango-density-change', resize)
  }
  function release() {
    ++updateRequest
    observer?.disconnect()
    window.removeEventListener('mango-theme-change', render)
    window.removeEventListener('mango-density-change', resize)
    for (const element of chartElements) dispose(element)
    chartElements = []
  }
  onMounted(() => {
    observer = new ResizeObserver(resize)
    attach()
    void update()
  })
  onDeactivated(() => {
    suspended = true
    release()
  })
  onActivated(() => {
    if (suspended) {
      suspended = false
      attach()
      void update()
    }
  })
  onBeforeUnmount(() => {
    disposed = true
    release()
  })
</script>

<style scoped lang="less">
  .mango-coverage-overview {
    width: 100%;
    height: 100%;
    min-height: 0;
    min-width: 0;
    flex: 1;
    overflow: hidden;
    container-type: inline-size;
    container-name: mango-coverage-overview;
  }
  .mango-coverage-overview__chart-spin,
  .mango-coverage-overview__gaps-spin {
    display: block;
    width: 100%;
  }
  .mango-coverage-overview__scroll {
    height: 100%;
    min-height: 0;
    overflow-y: scroll;
    overflow-x: hidden;
    scrollbar-gutter: stable;
    overscroll-behavior-y: contain;
    padding: var(--m-page-gap);
    box-sizing: border-box;
  }
  .mango-coverage-overview__layout {
    display: flex;
    flex-direction: column;
    gap: var(--m-page-gap);
    min-width: 0;
  }
  .mango-coverage-overview__charts-scroll {
    --mango-workbench-min-width: 1280px;
    height: auto;
    flex-shrink: 0;
  }
  .mango-coverage-overview__charts {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    min-width: var(--mango-workbench-min-width);
    gap: var(--m-page-gap);
  }
  .mango-coverage-overview__panel {
    min-width: 0;
  }
  .mango-section-card.mango-coverage-overview__panel {
    margin: 0;
  }
  .mango-coverage-overview__chart {
    height: 240px;
    width: 100%;
    min-width: 0;
  }
  .mango-coverage-overview__chart-empty {
    height: 240px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .mango-coverage-overview__toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--m-page-gap);
  }
  .mango-coverage-overview__filters {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    flex: 1 1 100%;
    min-width: 0;
    gap: var(--m-page-gap);
  }
  .mango-coverage-overview__search {
    width: 100%;
    min-width: 0;
  }
  .mango-coverage-overview__filter {
    width: 100%;
    min-width: 0;
  }
  .mango-coverage-overview__filter-field {
    display: grid;
    grid-template-columns: 70px minmax(0, 1fr);
    align-items: center;
    color: var(--m-text-2);
    font-size: 12px;
  }
  .mango-coverage-overview__table {
    display: flex;
    flex-direction: column;
    height: 440px;
    min-width: 0;
    min-height: 0;
  }
  .mango-coverage-overview__table :deep(.arco-table-body) {
    overscroll-behavior-x: contain;
    overscroll-behavior-y: contain;
  }
  .mango-coverage-overview__progress small,
  .mango-coverage-overview__gap small {
    color: var(--m-muted);
    font-size: var(--m-font-caption);
    line-height: var(--m-line-caption);
  }
  .mango-coverage-overview__progress {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    align-items: center;
    column-gap: var(--m-space-sm);
    width: 100%;
    border: 0;
    background: transparent;
    padding: var(--m-space-xs) 0;
    text-align: left;
    color: var(--m-text-2);
    cursor: pointer;
    min-width: 0;
  }
  .mango-coverage-overview__progress small {
    display: block;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .mango-coverage-overview__progress:hover {
    color: var(--m-primary);
  }
  .mango-coverage-overview__progress span {
    grid-column: 1 / -1;
    display: flex;
    justify-content: space-between;
    margin-bottom: var(--m-space-xs);
  }
  .mango-coverage-overview__progress:focus-visible {
    outline: 2px solid var(--m-chart-1);
  }
  .mango-coverage-overview__gap {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--m-page-gap);
    padding: var(--m-space-sm) 0;
    border-top: 1px solid var(--m-border);
    font-size: var(--m-font-caption);
    color: var(--m-text-2);
  }
  .mango-coverage-overview__gap > div {
    flex: 1 1 240px;
    min-width: 0;
  }
  .mango-coverage-overview__gap strong,
  .mango-coverage-overview__gap small {
    display: block;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  @container mango-coverage-overview (max-width: 760px) {
    .mango-coverage-overview__filters {
      flex: 1 1 100%;
      justify-content: flex-start;
    }
  }
</style>
