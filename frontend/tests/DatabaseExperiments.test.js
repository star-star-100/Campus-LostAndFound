// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils'
import { expect, test, vi } from 'vitest'
import { api } from '../src/api'
import DatabaseExperiments from '../src/components/DatabaseExperiments.vue'

vi.mock('../src/api', () => ({ api: vi.fn() }))
vi.mock('../src/campus', () => ({ useCampus: () => ({ handleError: vi.fn() }) }))

test('runs the selected experiment and renders the returned row', async () => {
  api.mockResolvedValue({
    engine: 'sqlite',
    tables: [{ title: '匹配结果', columns: ['匹配分数'], rows: [[100]] }],
  })
  const page = mount(DatabaseExperiments)
  expect(api).not.toHaveBeenCalled()
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(api).toHaveBeenCalledWith('/admin/db/experiments/match', {
    method: 'POST', body: { same_category: true }, signal: expect.any(AbortSignal),
  })
  expect(page.get('tbody td').text()).toBe('100')
  await page.findAll('button').find(button => button.text() === '招领改为随身物品').trigger('click')
  expect(page.find('tbody').exists()).toBe(false)
  await page.get('form').trigger('submit')
  expect(api).toHaveBeenLastCalledWith('/admin/db/experiments/match', {
    method: 'POST', body: { same_category: false }, signal: expect.any(AbortSignal),
  })
  page.unmount()
})
