import echarts from '@/utils/chart/echarts'
import { makeChartDensityAware } from '@/utils/chart/chart-density'

export default function useEcharts(dom: HTMLElement, theme?: string) {
  let instance = echarts.getInstanceByDom(dom)
  if (!instance) {
    instance = echarts.init(dom, theme, { renderer: 'svg' })
  }
  return makeChartDensityAware(instance)
}
