// @vitest-environment jsdom
import { flushPromises, mount } from '@vue/test-utils'
import { ref } from 'vue'
import { beforeEach, expect, test, vi } from 'vitest'
import { api } from '../src/api'
import { useCampus } from '../src/campus'
import AccountPanel from '../src/components/AccountPanel.vue'

vi.mock('../src/api', () => ({ api: vi.fn() }))
vi.mock('../src/campus', () => ({ useCampus: vi.fn() }))

let signedIn

beforeEach(() => {
  vi.resetAllMocks()
  signedIn = vi.fn()
  useCampus.mockReturnValue({ user: ref(null), demo: ref(false), signedIn })
})

test('submits the form and passes the account to the app', async () => {
  const account = { id: 1, name: '测试同学' }
  api.mockResolvedValue(account)
  const view = mount(AccountPanel)
  await view.get('input[autocomplete="username"]').setValue('fixture')
  await view.get('input[type="password"]').setValue('example123')
  await view.get('form').trigger('submit')
  await flushPromises()
  expect(api).toHaveBeenCalledWith('/auth/login', {
    method: 'POST', body: { username: 'fixture', password: 'example123' },
  })
  expect(signedIn).toHaveBeenCalledWith(account)
  expect(view.find('.demo-login').exists()).toBe(false)
  view.unmount()
})

test('shows a login error and allows resubmission', async () => {
  api.mockRejectedValue(new Error('登录尝试过多，请稍后再试'))
  const view = mount(AccountPanel)
  await view.get('form').trigger('submit')
  await flushPromises()
  expect(view.get('[role="alert"]').text()).toContain('请稍后再试')
  expect(view.get('button[type="submit"]').element.disabled).toBe(false)
  expect(signedIn).not.toHaveBeenCalled()
  view.unmount()
})
