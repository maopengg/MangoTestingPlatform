<template>
  <div class="chart-item-container">
    <mango-panel-spin :loading="loading" class="mango-chart-spin">
      <div class="mango-chart-content">
        <div class="mango-trend-toolbar">
          <slot name="title" />
          <a-radio-group v-model="weeks" class="mango-trend-period" type="button" size="small" aria-label="趋势时间范围">
            <a-radio :value="4">近 4 周</a-radio>
            <a-radio :value="12">近 12 周</a-radio>
          </a-radio-group>
        </div>
        <div class="mango-trend-summary" aria-label="已完成自动化执行量">
          <div class="mango-trend-summary__item is-api">
            <span class="mango-trend-summary__dot"></span>
            <span class="mango-trend-summary__label">{{ apiLabel }}</span>
            <strong>{{ formatNumber(summary.api) }}</strong>
            <small>次</small>
          </div>
          <div class="mango-trend-summary__item is-ui">
            <span class="mango-trend-summary__dot"></span>
            <span class="mango-trend-summary__label">UI 用例</span>
            <strong>{{ formatNumber(summary.ui) }}</strong>
            <small>次</small>
          </div>
          <div class="mango-trend-summary__item is-pytest">
            <span class="mango-trend-summary__dot"></span>
            <span class="mango-trend-summary__label">Pytest 用例</span>
            <strong>{{ formatNumber(summary.pytest) }}</strong>
            <small>次</small>
          </div>
        </div>
        
        <div ref="fullYearSalesChart" class="chart-item"></div>
      </div>
    </mango-panel-spin>
  </div>
</template>
<script lang="ts">
  import useEcharts from '@/hooks/chart/useEcharts'
  import { computed, defineComponent, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
  import { dispose } from 'echarts/core'
  import { useHomeSnapshot } from '../../composables/use-home-snapshot'
  import { emptyExecutionTrend, readExecutionTrend } from '../../records'
  import { scaleDensityPixels } from '@/hooks/app/useDisplayDensity'
  import { getSystemCaseResultWeekSum } from '@/api/system'
  import type { HomeTrendWeeks } from '@/api/system/home-types'

  export default defineComponent({
    name: 'FullYearSalesChart',
    setup() {
      const fullYearSalesChart = ref<HTMLDivElement | null>(null)
      const weeks = ref<HomeTrendWeeks>(4)
      let resizeObserver: ResizeObserver | null = null
      let resizeFrame = 0
      let visibleLabelSignature = ''
      const token = (name: string) =>
        getComputedStyle(document.documentElement).getPropertyValue(name).trim()
      let drawGeneration = 0
      const { snapshot: data, loading, loadFailed, reload: caseResultWeekSum, isAvailable } = useHomeSnapshot({
        read: () => getSystemCaseResultWeekSum(weeks.value), parse: readExecutionTrend, empty: emptyExecutionTrend,
        onInvalidate: clearChart,
      })
      const summary = computed(() => ({
        api: data.value.api_count.reduce((sum, value) => sum + value, 0),
        ui: data.value.ui_count.reduce((sum, value) => sum + value, 0),
        pytest: data.value.pytest_count.reduce((sum, value) => sum + value, 0),
      }))
      const apiLabel = computed(() => data.value.api_label)
      watch(weeks, () => {
        data.value = emptyExecutionTrend()
        void caseResultWeekSum()
      }, { flush: 'sync' })

      function clearChart() {
        drawGeneration++
        if (resizeFrame) window.cancelAnimationFrame(resizeFrame)
        resizeFrame = 0
        visibleLabelSignature = ''
        if (fullYearSalesChart.value) dispose(fullYearSalesChart.value)
      }

      function formatNumber(value: number) {
        return Number(value || 0).toLocaleString('zh-CN')
      }

      function getVisibleLabelIndexes() {
        const labels = Array.isArray(data.value.labels)
          ? data.value.labels.map((item: string) => String(item))
          : []
        if (!labels.length) return new Set<number>()

        const chartWidth = fullYearSalesChart.value?.clientWidth || 0
        const canvas = document.createElement('canvas')
        const context = canvas.getContext('2d')
        if (context) context.font = `${scaleDensityPixels(12)}px system-ui`
        const widestLabel = Math.max(
          ...labels.map((label: string) => context?.measureText(label).width || label.length * scaleDensityPixels(7)),
          scaleDensityPixels(weeks.value === 4 ? 30 : 72)
        )
        const availableWidth = Math.max(0, chartWidth - scaleDensityPixels(48))
        const visibleCount = Math.max(
          2,
          Math.min(labels.length, Math.floor(availableWidth / (widestLabel + scaleDensityPixels(18))))
        )

        if (visibleCount >= labels.length) {
          return new Set(labels.map((_: string, index: number) => index))
        }

        const indexes = new Set<number>()
        for (let index = 0; index < visibleCount; index += 1) {
          indexes.add(Math.round((index * (labels.length - 1)) / (visibleCount - 1)))
        }
        return indexes
      }

      function responsiveAxisLabelInterval() {
        const visibleIndexes = getVisibleLabelIndexes()
        visibleLabelSignature = [...visibleIndexes].join(',')
        return (index: number) => visibleIndexes.has(index)
      }

      function updateResponsiveAxisLabels() {
        if (!isAvailable() || !fullYearSalesChart.value) return
        const visibleIndexes = getVisibleLabelIndexes()
        const signature = [...visibleIndexes].join(',')
        if (signature === visibleLabelSignature) return
        visibleLabelSignature = signature
        useEcharts(fullYearSalesChart.value).setOption({
          xAxis: {
            axisLabel: {
              interval: (index: number) => visibleIndexes.has(index),
            },
          },
        })
      }

      const init = () => {
        if (!isAvailable()) return
        const generation = ++drawGeneration
        const option = {
          color: [token('--m-chart-1'), token('--m-chart-2'), token('--m-chart-3'), token('--m-chart-5')],
          grid: { top: 36, left: 10, right: 21, bottom: 7, containLabel: true },
          tooltip: {
            trigger: 'axis',
            renderMode: 'richText',
            confine: true,
            backgroundColor: token('--m-surface'),
            borderColor: token('--m-border'),
            textStyle: { color: token('--m-text'), fontSize: 13 },
            formatter(params: Array<{ axisValueLabel?: string; seriesName?: string; value?: number | string | null }>) {
              if (!params.length) return ''
              return [
                params[0].axisValueLabel,
                ...params.map(({ seriesName, value }) => {
                  const formatted = seriesName === '通过率'
                    ? value == null || value === '-' ? '—' : `${value}%`
                    : `${formatNumber(Number(value || 0))} 次`
                  return `${seriesName}：${formatted}`
                }),
              ].join('\n')
            },
          },
          xAxis: {
            type: 'category',
            data: data.value.labels,
            axisLine: { lineStyle: { color: token('--m-border-strong') } },
            axisTick: { show: false },
            axisLabel: {
              color: token('--m-muted'),
              fontSize: 12,
              interval: responsiveAxisLabelInterval(),
              hideOverlap: true,
            },
          },
          yAxis: [
            {
              type: 'value',
              name: '完成执行量（次）',
              min: 0,
              minInterval: 1,
              nameTextStyle: { color: token('--m-text-2'), align: 'left' },
              axisLabel: { color: token('--m-muted') },
              splitLine: { lineStyle: { color: token('--m-border'), type: 'dashed' } },
            },
            {
              type: 'value',
              name: '通过率（%）',
              min: 0,
              max: 100,
              interval: 25,
              nameTextStyle: { color: token('--m-text-2'), align: 'right' },
              axisLabel: { color: token('--m-muted'), formatter: '{value}%' },
              splitLine: { show: false },
            },
          ],
          series: [
            { type: 'bar', name: apiLabel.value, yAxisIndex: 0, stack: 'completed', data: data.value.api_count, barMaxWidth: 40 },
            { type: 'bar', name: 'UI 用例', yAxisIndex: 0, stack: 'completed', data: data.value.ui_count, barMaxWidth: 40 },
            { type: 'bar', name: 'Pytest 用例', yAxisIndex: 0, stack: 'completed', data: data.value.pytest_count, barMaxWidth: 40 },
            {
              type: 'line',
              name: '通过率',
              yAxisIndex: 1,
              data: data.value.pass_rate,
              connectNulls: false,
              symbol: 'circle',
              symbolSize: 6,
              lineStyle: { width: 2, type: 'dashed' },
            },
          ],
        }
        nextTick(() => {
          if (isAvailable() && generation === drawGeneration && fullYearSalesChart.value) {
            useEcharts(fullYearSalesChart.value as HTMLDivElement).setOption(option)
            updateChart()
          }
        })
      }
      const updateChart = () => {
        if (!isAvailable() || !fullYearSalesChart.value) {
          return
        }
        if (resizeFrame) {
          window.cancelAnimationFrame(resizeFrame)
        }
        const generation = drawGeneration
        resizeFrame = window.requestAnimationFrame(() => {
          if (isAvailable() && generation === drawGeneration && fullYearSalesChart.value) {
            useEcharts(fullYearSalesChart.value as HTMLDivElement).resize()
            updateResponsiveAxisLabels()
          }
          resizeFrame = 0
        })
      }
      function stopChart() {
        window.removeEventListener('mango-theme-change', init)
        window.removeEventListener('mango-density-change', updateChart)
        window.removeEventListener('resize', updateChart)
        resizeObserver?.disconnect()
        resizeObserver = null
        clearChart()
      }
      function startChart() {
        stopChart()
        if (!isAvailable()) return
        window.addEventListener('mango-theme-change', init)
        window.addEventListener('mango-density-change', updateChart)
        window.addEventListener('resize', updateChart)
        if (fullYearSalesChart.value && typeof ResizeObserver !== 'undefined') {
          resizeObserver = new ResizeObserver(updateChart)
          resizeObserver.observe(fullYearSalesChart.value)
        }
        init()
      }
      watch(data, init, { flush: 'post' })
      onMounted(startChart)
      onActivated(startChart)
      onDeactivated(stopChart)
      onBeforeUnmount(stopChart)
      return {
        loading,
        loadFailed,
        caseResultWeekSum,
        fullYearSalesChart,
        summary,
        apiLabel,
        weeks,
        formatNumber,
        updateChart,
      }
    },
  })
</script>

<style lang="less" scoped>
  .chart-item-container {
    height: 100%;
    min-height: 0;
    width: 100%;
  }

  .mango-chart-spin,
  :deep(.mango-chart-spin > .mango-panel-spin__content) {
    display: flex;
    height: 100%;
    min-height: 0;
    flex-direction: column;
    width: 100%;
  }

  .mango-chart-content {
    display: flex;
    height: 100%;
    min-height: 0;
    flex-direction: column;
    width: 100%;
  }

  .mango-trend-summary {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    padding: 6px 8px 2px;
  }

  .mango-trend-toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    padding-right: 8px;
  }

  .mango-trend-period {
    margin-left: auto;
  }

  .mango-trend-summary__item {
    display: flex;
    min-width: 0;
    height: 40px;
    align-items: center;
    gap: 7px;
    padding: 0 12px;
    border: 1px solid var(--m-border);
    border-radius: 5px;
    background: var(--m-surface-soft);

    strong {
      margin-left: auto;
      color: var(--m-text);
      font-size: 18px;
      font-variant-numeric: tabular-nums;
      line-height: 22px;
    }

    small {
      color: var(--m-muted);
      font-size: 12px;
    }

    &.is-api .mango-trend-summary__dot {
      background: var(--m-chart-1);
    }

    &.is-ui .mango-trend-summary__dot {
      background: var(--m-chart-2);
    }

    &.is-pytest .mango-trend-summary__dot {
      background: var(--m-chart-3);
    }
  }

  .mango-trend-summary__dot {
    width: 8px;
    height: 8px;
    flex: 0 0 8px;
    border-radius: 50%;
  }

  .mango-trend-summary__label {
    overflow: hidden;
    color: var(--m-text-2);
    font-size: 13px;
    line-height: 16px;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .chart-item {
    flex: 1;
    min-height: 0;
    width: 100%;
    min-width: 0;
  }
</style>
