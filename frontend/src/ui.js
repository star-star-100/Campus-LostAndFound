export const kindLabel = { lost: '寻物启事', found: '捡到物品' }
export const itemStatus = { open: '进行中', handover: '待交接', returned: '已归还', withdrawn: '已撤回' }
export const claimStatus = {
  pending: '待审核', approved: '待交接', handed_over: '待确认收回',
  completed: '已完成', rejected: '已驳回', cancelled: '已取消',
}
export const roles = { member: '校园用户', staff: '工作人员', admin: '管理员' }
export const identities = { student: '学生', teacher: '教师' }
const reviewLabels = { pending: '待发布审核', rejected: '发布未通过' }
const dispositionLabels = { pending_disposal: '待处置', archived: '已归档', disposed: '已处置', donated: '已捐赠' }

export function itemLabel(item) {
  if (item.status === 'withdrawn') return itemStatus.withdrawn
  return dispositionLabels[item.disposition] || reviewLabels[item.review_state] || itemStatus[item.status]
}
const shortDate = new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric' })
export const fullDate = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })
const dateOnly = new Intl.DateTimeFormat('zh-CN', { timeZone: 'UTC', dateStyle: 'long' })
const shortDateOnly = new Intl.DateTimeFormat('zh-CN', { timeZone: 'UTC', month: 'long', day: 'numeric' })

export function formatOccurrence(item, compact = false) {
  if (item.occurred_date) {
    return (compact ? shortDateOnly : dateOnly).format(new Date(item.occurred_date))
  }
  return (compact ? shortDate : fullDate).format(new Date(item.occurred_at))
}

export function localInputDate(date) {
  const value = new Date(date)
  value.setMinutes(value.getMinutes() - value.getTimezoneOffset())
  return value.toISOString().slice(0, 16)
}

export function localDateBoundary(day) {
  const offset = -new Date(`${day}T00:00:00`).getTimezoneOffset()
  const hour = String(Math.floor(Math.abs(offset) / 60)).padStart(2, '0')
  const minute = String(Math.abs(offset) % 60).padStart(2, '0')
  return `${day}T00:00:00${offset >= 0 ? '+' : '-'}${hour}:${minute}`
}
