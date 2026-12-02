export const kindLabel = { lost: '寻物启事', found: '捡到物品' }
export const itemStatus = { open: '进行中', handover: '待交接', returned: '已归还', withdrawn: '已撤回' }
export const claimStatus = {
  pending: '待审核', approved: '待交接', handed_over: '待确认收回',
  completed: '已完成', rejected: '已驳回', cancelled: '已取消',
}
export const roles = { member: '校园用户', staff: '工作人员', admin: '管理员' }
export const shortDate = new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric' })
export const fullDate = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })

export function localInputDate(date) {
  const value = new Date(date)
  value.setMinutes(value.getMinutes() - value.getTimezoneOffset())
  return value.toISOString().slice(0, 16)
}
