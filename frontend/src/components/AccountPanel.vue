<script setup>
import { computed, ref } from 'vue'
import { ArrowRight, FlaskConical, LogOut, ShieldCheck, UserRound } from '@lucide/vue'
import { api } from '../api'
import { useCampus } from '../campus'
import { roles } from '../ui'

const props = defineProps({ profile: Boolean })
const { user, demo, signedIn, signOut, handleError, tell, close } = useCampus()
const registration = ref(false)
const username = ref('')
const password = ref('')
const name = ref(props.profile ? user.value?.name || '' : '')
const busy = ref(false)
const error = ref('')
const profileRole = computed(() => roles[user.value?.role])
const examples = [
  { username: 'student', label: '普通用户', icon: UserRound },
  { username: 'staff', label: '工作人员', icon: ShieldCheck },
  { username: 'admin', label: '管理员', icon: ShieldCheck },
]

async function run(task) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await task()
  } catch (failure) {
    error.value = failure.message
    if (props.profile) handleError(failure)
  } finally {
    busy.value = false
  }
}

function authenticate(sample) {
  return run(async () => {
    const body = sample ? { username: sample, password: 'Campus123!' } : { username: username.value, password: password.value }
    const registering = registration.value && !sample
    if (registering) body.name = name.value
    signedIn(await api(registering ? '/auth/register' : '/auth/login', { method: 'POST', body }))
  })
}

function save() {
  return run(async () => {
    user.value = await api('/users/me', { method: 'PATCH', body: { name: name.value } })
    tell('个人资料已保存')
    close()
  })
}
</script>

<template>
  <form v-if="profile" class="form-stack" @submit.prevent="save">
    <div class="profile-summary"><span class="avatar">{{ user?.name.slice(0, 1) }}</span><div><strong>{{ user?.name }}</strong><p>@{{ user?.username }} · {{ profileRole }}</p></div></div>
    <label>显示名称<input v-model.trim="name" required minlength="2" maxlength="40" autocomplete="nickname"></label>
    <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    <div class="form-actions spread">
      <button class="button secondary" type="button" :disabled="busy" @click="run(signOut)"><LogOut :size="17" />退出登录</button>
      <button class="button primary" type="submit" :disabled="busy">保存资料</button>
    </div>
  </form>
  <div v-else>
    <div class="segmented auth-tabs">
      <button type="button" :class="{ active: !registration }" :aria-pressed="!registration" @click="registration = false; error = ''">登录</button>
      <button type="button" :class="{ active: registration }" :aria-pressed="registration" @click="registration = true; error = ''">注册</button>
    </div>
    <form class="form-stack" @submit.prevent="authenticate()">
      <label v-if="registration">显示名称<input v-model.trim="name" required minlength="2" maxlength="40" autocomplete="nickname"></label>
      <label>用户名<input v-model.trim="username" required minlength="3" maxlength="32" pattern="[a-zA-Z0-9_]{3,32}"
        title="使用 3–32 个字母、数字或下划线" autocomplete="username" placeholder="字母、数字或下划线"></label>
      <label>密码<input v-model="password" type="password" required minlength="8" maxlength="128"
        :autocomplete="registration ? 'new-password' : 'current-password'" placeholder="至少 8 个字符"></label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <button class="button primary full-button" type="submit" :disabled="busy">{{ busy ? '正在处理…' : registration ? '创建并登录' : '登录账号' }}<ArrowRight :size="17" /></button>
    </form>
    <div v-if="demo" class="demo-login">
      <h3><FlaskConical :size="17" />快捷演示账号</h3>
      <div><button v-for="account in examples" :key="account.username" class="button secondary" type="button" :disabled="busy" @click="authenticate(account.username)">
        <component :is="account.icon" :size="15" />{{ account.label }}
      </button></div>
    </div>
  </div>
</template>
