const labels = {open:'开放中',handover:'待交接',returned:'已归还',withdrawn:'已撤回',pending:'待审核',approved:'待交接',completed:'已归还',cancelled:'已撤回',rejected:'已驳回',closed:'已关闭'}
const categories = ['生活用品','钥匙证件','数码设备','箱包配饰','文具书籍','其他']
const blank = () => ({kind:'found',title:'',category:categories[0],place:'',detail:''})
export default {
  data() {
    return {labels,categories,token:sessionStorage.getItem('campus-session')||'',user:null,items:[],claims:[],demo:false,
      login:'',password:'',page:'board',query:'',kind:'all',state:'all',selected:null,proof:'',form:blank(),error:'',notice:'',busy:false,review:null,reason:'',pendingAction:null,
      accounts:[{id:'owner',name:'陈予',role:'失主',initial:'陈'},{id:'staff',name:'周老师',role:'管理人员',initial:'周'},{id:'finder',name:'林禾',role:'拾主',initial:'林'}]}
  },
  computed:{
    list(){const q=this.query.trim().toLowerCase();return this.items.filter(i=>(this.page!=='mine'||i.author===this.user.id)&&(this.kind==='all'||i.kind===this.kind)&&(this.state==='all'||i.status===this.state)&&[i.title,i.place,i.category,i.detail].some(x=>x.toLowerCase().includes(q)))},
    item(){return this.items.find(i=>i.id===this.selected)},
    pending(){return this.claims.filter(c=>c.status==='pending').length},
    title(){return {board:'失物大厅',publish:'发布信息',claims:this.user?.role==='staff'?'认领审核':'我的认领',mine:'我的发布'}[this.page]}
  },
  async mounted(){await this.run(async()=>{this.demo=(await this.req('/health')).demo;if(this.token) await this.refresh()})},
  methods:{
    async req(path,body){
      let res;try{res=await fetch('/api'+path,{method:body===undefined?'GET':'POST',headers:{Authorization:'Bearer '+this.token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)})}catch{throw Error('服务连接失败，请检查后端是否仍在运行。')}
      let result;try{result=await res.json()}catch{throw Error('服务返回了无效响应。')}
      if(!res.ok){if(res.status===401&&path!=='/login')this.clear();throw Error(result.detail||'操作失败')}
      return result
    },
    async run(fn){if(this.busy)return;this.busy=true;this.error='';this.notice='';try{await fn()}catch(e){this.error=e.message}finally{this.busy=false}},
    async refresh(){const data=await this.req('/dashboard');this.items=data.items;this.claims=data.claims;this.user=data.user},
    clear(){sessionStorage.removeItem('campus-session');this.token='';this.user=null;this.items=[];this.claims=[];this.selected=null;this.form=blank();this.password='';this.login='';this.review=null;this.pendingAction=null;this.proof='';this.reason='';this.go('board')},
    signin(id){this.run(async()=>{const d=await this.req('/login',{login:id||this.login,password:id?'CampusDemo1!':this.password});this.token=d.token;sessionStorage.setItem('campus-session',d.token);await this.refresh();this.password='';this.go('board')})},
    signout(){this.run(async()=>{await this.req('/logout',{});this.clear()})},
    go(page){this.page=page;this.selected=null;this.query='';this.kind='all';this.state='all';this.review=null;this.pendingAction=null;this.error='';this.notice=''},
    inspect(i){this.selected=i.id;this.proof='';this.error='';this.notice=''},
    publish(){this.run(async()=>{await this.req('/items',this.form);await this.refresh();this.form=blank();this.go('mine');this.notice='已发布，可在失物大厅查看。'})},
    action(item,op,data={}){this.run(async()=>{await this.req('/items/'+item+'/'+op,data);this.selected=null;this.review=null;this.pendingAction=null;await this.refresh();this.notice=({claim:'认领证明已提交，可在“我的认领”查看进度。',approve:'审核通过，等待失主领取。',confirm:'失主已确认收回物品。',reject:'已记录驳回原因。',withdraw:'发布已撤回。',cancel:'认领申请已撤回。'})[op]})},
    ask(item,op,id,text){this.pendingAction={item,op,id,text}},
    confirmAction(){const p=this.pendingAction;this.pendingAction=null;this.action(p.item,p.op,{claim_id:p.id})},
    when(date){return new Date(date).toLocaleDateString('zh-CN',{month:'short',day:'numeric'})},
    icon(cat){return ({'生活用品':'☂','钥匙证件':'⚿','数码设备':'♫','箱包配饰':'▱','文具书籍':'▤'})[cat]||'◇'}
  }
}
