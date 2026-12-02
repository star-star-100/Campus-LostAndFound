<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Info, X } from '@lucide/vue'
import { useCampus } from '../campus'
import AccountPanel from './AccountPanel.vue'
import ItemPanel from './ItemPanel.vue'
import ClaimPanel from './ClaimPanel.vue'
import PublishPanel from './PublishPanel.vue'

const props = defineProps({ dialog: { type: Object, required: true } })
const { close } = useCampus()
const shell = ref(null)
const title = computed(() => ({
  auth: '登录或注册', profile: '个人资料', help: '使用帮助', item: '物品详情',
  publish: props.dialog.item ? '编辑发布' : '发布信息', claim: '认领详情', apply: '提交认领申请',
}[props.dialog.type]))
onMounted(() => shell.value?.showModal())
onBeforeUnmount(() => shell.value?.close())
</script>

<template>
  <dialog ref="shell" class="sheet" :class="{ 'sheet-wide': ['item', 'publish', 'claim'].includes(dialog.type) }"
    aria-modal="true" aria-labelledby="sheet-title" @cancel.prevent="close">
    <header class="sheet-header"><h2 id="sheet-title">{{ title }}</h2>
      <button class="icon-button" type="button" aria-label="关闭弹窗" @click="close"><X :size="21" /></button>
    </header>
    <div class="sheet-body">
      <AccountPanel v-if="['auth', 'profile'].includes(dialog.type)" :profile="dialog.type === 'profile'" />
      <ItemPanel v-else-if="dialog.type === 'item'" :key="dialog.id" :id="dialog.id" />
      <PublishPanel v-else-if="dialog.type === 'publish'" :options="dialog" />
      <ClaimPanel v-else-if="['apply', 'claim'].includes(dialog.type)" :key="dialog.id" :options="dialog" />
      <div v-else class="help-panel">
        <div class="info-box"><Info :size="19" /><span>浏览公开物品无须登录。发布信息和提交认领需使用账号。</span></div>
        <ol>
          <li><strong>发布</strong><p>填写物品信息、发生地点和时间，可添加一张照片。</p></li>
          <li><strong>申请认领</strong><p>在拾获物品详情页提交申请，填写可供核对的特征或上传证明。</p></li>
          <li><strong>审核、交还与收回确认</strong><p>工作人员审核并登记现场交还。收到后，在「我的认领」选择「我已收到物品」完成结案。</p></li>
        </ol>
        <button type="button" class="button primary" @click="close">返回</button>
      </div>
    </div>
  </dialog>
</template>
