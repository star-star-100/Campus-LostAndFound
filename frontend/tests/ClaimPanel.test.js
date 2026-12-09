// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils'
import { ref } from 'vue'
import { expect, test, vi } from 'vitest'
import { api } from '../src/api'
import { useCampus } from '../src/campus'
import ClaimPanel from '../src/components/ClaimPanel.vue'

vi.mock('../src/api', () => ({ api: vi.fn(), withPhoto: vi.fn() }))
vi.mock('../src/campus', () => ({ useCampus: vi.fn() }))

test.each([
  ['pending', true, false, ['取消申请']],
  ['pending', false, true, ['驳回申请', '通过审核']],
  ['approved', false, true, ['登记已交还']],
  ['handed_over', false, true, []],
  ['handed_over', true, false, ['我已收到物品']],
  ['completed', true, false, []],
])('shows the allowed actions for %s (owner = %s, reviewer = %s)', async (status, owned, reviewer, buttons) => {
  useCampus.mockReturnValue({ canReview: ref(reviewer), handleError: vi.fn() })
  api.mockResolvedValue({
    id: 1, title: '无线耳机', applicant: '测试同学', description: '耳机盒背面有姓名标签',
    status, owned, created_at: '2026-01-01T08:00:00Z', history: [],
  })
  const view = mount(ClaimPanel, { props: { options: { type: 'claim', id: 1 } } })
  await flushPromises()
  expect(view.findAll('button').map(button => button.text())).toEqual(buttons)
  view.unmount()
})
