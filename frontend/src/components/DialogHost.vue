<script setup>
import { computed, shallowRef, watch } from 'vue'
import { Info } from '@lucide/vue'
import { useCampus } from '../campus'
import AccountPanel from './AccountPanel.vue'
import ItemPanel from './ItemPanel.vue'
import ClaimPanel from './ClaimPanel.vue'
import PublishPanel from './PublishPanel.vue'
import ModalEntrance from './ModalEntrance.vue'

const props = defineProps({ dialog: { type: Object, default: null } })
const { close } = useCampus()
const displayed = shallowRef(props.dialog)
watch(() => props.dialog, dialog => {
  if (dialog) displayed.value = dialog
})
const title = computed(() => ({
  auth: '登录或注册', profile: '个人资料', help: '使用帮助', item: '物品详情',
  publish: displayed.value?.item ? '编辑发布' : '发布信息', claim: '认领详情', apply: '提交认领申请',
}[displayed.value?.type] || ''))

function clearClosedDialog() {
  if (!props.dialog) displayed.value = null
}
</script>

<template>
  <ModalEntrance v-if="displayed" :key="displayed.type" :open="Boolean(dialog)" :title="title"
    :class="{ 'sheet-item': displayed.type === 'item', 'sheet-wide': ['publish', 'claim'].includes(displayed.type) }"
    @close="close" @closed="clearClosedDialog">
      <AccountPanel v-if="['auth', 'profile'].includes(displayed.type)" :profile="displayed.type === 'profile'" />
      <ItemPanel v-else-if="displayed.type === 'item'" :key="displayed.id" :id="displayed.id" />
      <PublishPanel v-else-if="displayed.type === 'publish'" :options="displayed" />
      <ClaimPanel v-else-if="['apply', 'claim'].includes(displayed.type)" :key="displayed.id" :options="displayed" />
      <div v-else class="help-panel">
        <div class="info-box"><Info :size="19" /><span>浏览公开物品无须登录。发布信息和提交认领需使用账号。</span></div>
        <ol>
          <li><strong>发布</strong><p>填写物品信息、发生地点和时间，可添加一张照片。</p></li>
          <li><strong>申请认领</strong><p>在拾获物品详情页提交申请，填写可供核对的特征或上传证明。</p></li>
          <li><strong>审核、交还与收回确认</strong><p>工作人员审核并登记现场交还。收到后，在「我的认领」选择「我已收到物品」完成结案。</p></li>
        </ol>
        <button type="button" class="button primary" @click="close">返回</button>
      </div>
  </ModalEntrance>
</template>
