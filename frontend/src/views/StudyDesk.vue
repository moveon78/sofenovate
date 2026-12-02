<template>
  <main class="desk" :class="{ night }">
    <header class="top"><router-link to="/home">← 学习主页</router-link><button @click="night=!night">{{night?'浅色':'深色'}}</button></header>
    <div class="mast"><div><p class="kicker">学习空间</p><h1>课程手记</h1></div><span>{{ items.length }} 份资料</span></div>
    <p class="notice" role="status" v-if="message || busy">{{busy || message}}</p>
    <fieldset :disabled="Boolean(busy)">
      <div class="layout"><aside>
        <h2>采集资料</h2><label>课程名称<input v-model.trim="course" maxlength="80" placeholder="例如：数据结构"></label>
        <div class="buttons"><button class="accent" @click="photo.click()">拍摄笔记</button><button @click="files.click()">选择文件</button></div>
        <input ref="photo" type="file" accept="image/*" capture="environment" hidden @change="pick">
        <input ref="files" type="file" accept=".pdf,.txt,.md,.png,.jpg,.jpeg,.webp" hidden @change="pick">
        <details><summary>录制课堂音频</summary><VoiceNote @capture="upload"/></details>
        <details><summary>手写笔记</summary><InkPad @save="upload"/></details>
        <hr><h2>我的资料</h2>
        <button class="item" v-for="i in items" :key="i.id" @click="open(i.id)" :aria-current="i.id===doc?.id">
          <small>{{i.subject}} · {{i.page_count}} 页</small><strong>{{i.title}}</strong><small v-if="i.due">复习 {{date(i.due)}}</small>
        </button>
        <p v-if="!items.length">导入第一份课堂资料后，可以逐页校对。</p>
        <details v-if="items.some(i=>i.confirmed)"><summary>多份资料整理</summary>
          <label v-for="i in items.filter(i=>i.confirmed)" :key="i.id" class="check"><input type="checkbox" :value="i.id" v-model="selection">{{i.title}}</label>
          <label>本次学习目标<input v-model.trim="goal" maxlength="160" placeholder="比较栈与队列的应用"></label>
          <button :disabled="!selection.length || goal.length<2" @click="outline">生成可编辑提纲</button></details>
        <hr><form @submit.prevent="ask"><label>在课程中提问<input v-model.trim="query" minlength="2" maxlength="300" required></label><button>检索并提问</button></form>
        <div v-if="reply"><p>{{reply.answer}}</p><button v-if="reply.citation" @click="open(reply.citation.source,reply.citation.page-1)">{{reply.citation.title}} · 第 {{reply.citation.page}} 页</button><blockquote v-if="reply.citation">{{reply.citation.quote}}</blockquote></div>
      </aside><article v-if="doc">
        <p class="kicker">{{doc.subject}}</p><h2 class="title">{{doc.title}}</h2>
        <div class="tabs"><button v-for="t in tabs" :key="t" :aria-pressed="tab===t" @click="tab=t">{{t}}</button></div>
        <section v-if="tab==='原文'">
          <label>资料标题<input v-model="title" maxlength="150"></label>
          <div class="pages"><button :disabled="page===0" @click="move(-1)">上一页</button><span>{{page+1}} / {{draft.length}}</span><button :disabled="page+1>=draft.length" @click="move(1)">下一页</button></div>
          <a :href="base+'/file'" target="_blank" rel="noopener">查看原始文件 ↗</a>
          <audio v-if="doc.mime?.startsWith('audio/')" :src="base+'/file'" controls></audio>
          <label>第 {{page+1}} 页 · 校对文本<textarea rows="11" v-model="draft[page]" placeholder="未识别出正文，可对照原件补录。"></textarea></label>
          <div class="buttons"><button class="accent" @click="confirmText">确认并保存</button><button v-if="doc.confirmed && !dirty" @click="pack">整理并练习</button></div>
        </section>
        <section v-if="tab==='练习'">
          <p v-if="!doc.cards.length">确认原文后可将前 20 个非空页（每页最多 2000 字）交给 DeepSeek，生成摘要和带引文的练习。</p>
          <button v-if="!doc.cards.length" :disabled="!doc.confirmed || dirty" @click="pack">生成学习卡</button>
          <template v-else><h3>摘要</h3><p>{{doc.summary}}</p>
            <div v-for="(c,k) in doc.cards" :key="k" class="card">
              <small>{{c.topic}} · 第 {{c.page}} 页</small><h3>{{c.question}}</h3>
              <button class="choice" v-for="(o,j) in c.options" :key="j" @click="answer(k,j)">{{o}}</button>
              <details><summary>查看原文线索</summary><blockquote>{{c.quote}}</blockquote></details>
            </div></template>
        </section>
        <section v-if="tab==='复盘'"><h3>学习记录</h3>
          <p>{{doc.attempts.length}} 次作答，答对 {{doc.attempts.filter(a=>a.correct).length}} 次。按本资料的实际作答次数统计。</p>
          <div v-if="doc.attempts.length"><h3>知识点表现</h3><div v-for="row in topics" :key="row.topic"><span>{{row.topic}} · {{row.hits}} / {{row.count}}</span><progress :aria-label="row.topic+'答对比例'" :value="row.hits" :max="row.count"/></div>
          <small>按正确率从低到高排列，样本量随知识点显示。</small></div><p>下次复习：{{doc.due ? date(doc.due) : '尚未安排'}}</p><div class="buttons"><button @click="remind(1)">明天复习</button><button @click="remind(0)">跳过提醒</button></div>
          <div v-for="a in [...doc.attempts].reverse()" :key="a.id" class="card">
            <small>{{date(a.at)}} · {{a.topic}}</small><h3>{{a.correct?'答对了':'再试一次'}} · {{a.question}}</h3>
            <p>你的选择：{{a.chosen}}<br>参考答案：{{a.expected}}</p><p>{{a.explanation}}</p><blockquote>第 {{a.page}} 页 · {{a.quote}}</blockquote>
            <span v-if="a.rating">你的反馈：{{a.rating}}</span><div class="buttons" v-else><button @click="rate(a,true)">反馈合理</button><button @click="rate(a,false)">需要修正</button></div>
          </div><button @click="report=makeReport()">整理学习报告</button>
          <template v-if="report"><label>导出前可编辑<textarea v-model="report" rows="9"></textarea></label><div class="buttons"><button @click="download">下载 Markdown</button><button @click="printReport">打印 / PDF</button></div></template>
        </section>
        <details><summary>版本与离线阅读</summary><button @click="history">查看校对版本</button>
          <button v-for="e in editions" :key="e.revision" @click="showEdition(e.revision)">版本 {{e.revision}} · {{date(e.created)}}</button>
          <blockquote v-if="historical">{{historical}}</blockquote>
          <label>本机离线口令<input type="password" v-model="vaultPass" minlength="8" autocomplete="off" placeholder="至少 8 位"></label>
          <button @click="offline">保存加密离线副本</button> <a href="/offline.html">打开离线手记</a></details>
        <footer><button @click="refreshDoc">刷新资料</button><button @click="removeDoc">删除资料</button></footer>
      </article><article v-else class="blank"><h2>从一页课堂笔记开始</h2><p>拍下板书或导入 PDF，校对后即可生成有原文依据的练习。</p></article></div>
    </fieldset><pre class="print">{{report}}</pre>
  </main>
</template>
<script setup>
import {ref,computed,onMounted} from 'vue'
import VoiceNote from '../components/VoiceNote.vue'
import InkPad from '../components/InkPad.vue'
const items=ref([]),doc=ref(null),course=ref('数据结构'),title=ref(''),draft=ref([]),page=ref(0),tab=ref('原文')
const tabs=['原文','练习','复盘'],busy=ref(''),message=ref(''),photo=ref(null),files=ref(null),query=ref(''),reply=ref(null),report=ref('')
const night=ref(matchMedia('(prefers-color-scheme: dark)').matches)
const base=computed(()=>'/api/study/sources/'+doc.value?.id)
const dirty=computed(()=>doc.value && (doc.value.title!==title.value || JSON.stringify(draft.value)!==JSON.stringify(doc.value.pages)))
const editions=ref([]),historical=ref(''),vaultPass=ref('')
function history(){return run('读取版本…',async()=>{editions.value=await api(base.value+'/editions');if(!editions.value.length)message.value='确认原文后会保留校对版本。'})}
function showEdition(rev){return run('读取版本…',async()=>{const e=await api(base.value+'/editions/'+rev);historical.value=e.pages.map((p,i)=>'第 '+(i+1)+' 页 · '+p).join('\n')})}
function offline(){return run('加密资料…',async()=>{
  if (!window.isSecureContext || !('serviceWorker' in navigator))throw Error('离线阅读需要 HTTPS 或本机地址')
  const vaultModule='/notebook-vault.js'
  const reader=await import(/* @vite-ignore */ vaultModule)
  if(reader.hasCopy()&&!confirm('替换本账号在此设备的离线副本？未同步的修改会被替换。'))return
  await navigator.serviceWorker.register('/study-sw.js');await navigator.serviceWorker.ready
  await reader.storeCopy({id:doc.value.id,owner:JSON.parse(localStorage.getItem('user')).id,title:title.value,pages:[...draft.value],revision:doc.value.revision,pending:dirty.value},vaultPass.value)
  vaultPass.value='';message.value='已保存。离线时可用口令打开、校对并在联网后同步。'
})}
const selection=ref([]),goal=ref('')
function outline(){return run('整理学习提纲…',async()=>{if(selection.value.length>8)throw Error('每次最多选择 8 份资料')
  const r=await api('/api/study/outline','POST',{source_ids:selection.value,goal:goal.value});report.value=r.markdown;tab.value='复盘'})}
const topics=computed(()=>{const groups=new Map();for(const a of doc.value?.attempts||[]){const g=groups.get(a.topic)||{topic:a.topic,hits:0,count:0};g.count++;g.hits+=Number(a.correct);groups.set(a.topic,g)}return [...groups.values()].sort((a,b)=>a.hits/a.count-b.hits/b.count)})
const date=s=>new Date(s+'Z').toLocaleString()
async function api(url,method='GET',payload){
  const form=payload instanceof FormData
  const r=await fetch(url,{method,headers:payload&&!form?{'Content-Type':'application/json'}:{},body:payload?(form?payload:JSON.stringify(payload)):undefined,cache:'no-store'})
  if(r.status===401){localStorage.removeItem('user');location.assign('/login?redirect=/study');throw Error('请重新登录')}
  const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'请求失败，请检查输入')
  return data
}
async function run(label,fn){
  if(busy.value)return
  busy.value=label;message.value=''
  try{await fn()}catch(e){message.value=e.message}finally{busy.value=''}
}
async function list(){items.value=await api('/api/study/sources')}
function select(row){editions.value=[];historical.value='';vaultPass.value='';doc.value=row;title.value=row.title;course.value=row.subject;draft.value=[...row.pages];page.value=row.cursor;report.value=''}
function canLeave(){return !dirty.value || window.confirm('放弃尚未保存的校对？')}
async function open(id,at){if(!canLeave())return;await run('读取资料…',async()=>{select(await api('/api/study/sources/'+id));if(at!=null)page.value=at;tab.value='原文'})}
function refreshDoc(){return open(doc.value.id)}
async function upload(file,transcript=''){
  if(!file||!canLeave())return
  await run('正在提取原文…',async()=>{if(!course.value)throw Error('请填写课程名称');if(file.size>8*1024*1024)throw Error('文件超过 8 MiB')
    const form=new FormData();form.append('subject',course.value);form.append('file',file);if(transcript)form.append('transcript',transcript);select(await api('/api/study/sources','POST',form));tab.value='原文';await list();message.value='资料已保存，请对照原件校对。'})
}
function pick(e){const f=e.target.files[0];e.target.value='';return upload(f)}
function confirmText(){return run('保存校对…',async()=>{select(await api(base.value,'PUT',{revision:doc.value.revision,title:title.value,pages:draft.value}));await list();message.value='已确认，其他设备可继续学习。'})}
function move(delta){return run('保存阅读位置…',async()=>{const next=page.value+delta;const row=await api(base.value+'/position?page='+next+'&revision='+doc.value.revision,'PUT');doc.value=row;page.value=next})}
function pack(){return run('DeepSeek 正在整理原文…',async()=>{select(await api(base.value+'/pack?revision='+doc.value.revision,'POST'));tab.value='练习';await list()})}
function answer(card,choice){return run('记录作答…',async()=>{select(await api(base.value+'/answers','POST',{revision:doc.value.revision,card,choice}));tab.value='复盘';await list()})}
function remind(days){return run('更新复习计划…',async()=>{select(await api(base.value+'/remind?revision='+doc.value.revision+'&days='+days,'POST'));await list()})}
function rate(a,v){return run('保存反馈…',async()=>{Object.assign(a,await api('/api/study/attempts/'+a.id+'/rating?useful='+v,'POST'))})}
function ask(){return run('检索课程资料…',async()=>{reply.value=null;reply.value=await api('/api/study/ask','POST',{subject:course.value,query:query.value})})}
function removeDoc(){if(!window.confirm('删除这份资料、原件及其作答记录？'))return;return run('删除资料…',async()=>{await api(base.value+'?revision='+doc.value.revision,'DELETE');doc.value=null;reply.value=null;await list()})}
function makeReport(){const d=doc.value;return ['# '+d.title,d.subject,d.summary||'尚未生成摘要',...d.cards.map(c=>'## '+c.topic+'\n> 第 '+c.page+' 页：'+c.quote), '## 我的练习',...d.attempts.map(a=>a.topic+' · '+(a.correct?'正确':'需复习')+'\n'+a.explanation+'\n> 第 '+a.page+' 页：'+a.quote)].join('\n\n')}
function download(){const url=URL.createObjectURL(new Blob([report.value],{type:'text/markdown;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=title.value+'.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1500)}
function printReport(){window.print()}
onMounted(()=>run('读取资料库…',async()=>{await list();if(items.value.length)select(await api('/api/study/sources/'+items.value[0].id))}))
</script>
<style scoped>
.desk{--paper:#f6f5ef;--panel:#fffefa;--ink:#232d29;--muted:#56635b;--line:#cbd2c8;--accent:#175b45;min-height:100dvh;background:var(--paper);color:var(--ink);padding:20px max(5vw,16px) 60px;font:16px/1.65 system-ui,sans-serif}.desk.night{--paper:#18211e;--panel:#212d28;--ink:#f0f3ec;--muted:#bac9bf;--line:#40574a;--accent:#8bdcba}.desk *{box-sizing:border-box}.desk a{color:var(--accent)}.top,.mast,.pages,footer,.buttons,.tabs{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.top,.mast,.pages,footer{justify-content:space-between}.mast{border-bottom:2px solid var(--ink);margin:22px 0}.kicker,small,.mast span{color:var(--muted)}.kicker{margin:0;font-weight:650}.mast h1{font-family:serif;font-size:clamp(32px,6vw,60px);line-height:1.1;margin:0 0 18px}.layout{display:grid;grid-template-columns:minmax(210px,280px) minmax(0,1fr);gap:clamp(18px,4vw,60px);max-width:1200px;margin:auto}.desk fieldset{padding:0;margin:0;border:0;min-width:0}.desk h2,.desk h3{margin:8px 0}.desk p,.desk h2,.desk h3,.item{overflow-wrap:anywhere}.desk label{display:grid;gap:4px;margin:12px 0}.desk input:not([hidden]),.desk textarea{width:100%;background:var(--panel);color:var(--ink);font:inherit;border:1px solid var(--line);border-radius:7px;padding:9px}.desk button{font:inherit;line-height:1.4;min-height:44px;padding:8px 14px;background:var(--panel);border:1px solid var(--line);border-radius:8px;color:var(--ink);cursor:pointer}.desk button:disabled{opacity:.55}.desk .accent,.tabs [aria-pressed=true]{background:var(--accent);color:var(--paper)}.desk .item,.choice{display:block;text-align:left;width:100%;margin:7px 0}.item strong,.item small{display:block}.item[aria-current=true]{border-color:var(--accent)}.desk audio{max-width:100%}.desk article{background:var(--panel);padding:clamp(15px,3vw,34px);border:1px solid var(--line);border-radius:12px;align-self:start;min-width:0}.desk hr,footer{border:0;border-top:1px solid var(--line);margin:20px 0;padding-top:10px}.tabs{margin:18px 0}.notice,blockquote,.card{background:var(--paper);padding:12px;border-left:3px solid var(--accent);margin:12px 0;white-space:pre-wrap;overflow-wrap:anywhere}.print{display:none}.desk .check{display:flex;align-items:center;gap:8px}.desk .check input{width:auto}.desk progress{margin-left:12px;max-width:45%}.desk summary{cursor:pointer;padding:10px 0}.desk textarea{resize:vertical}.title{font:600 28px/1.35 serif}.blank{color:var(--muted)}
@media(max-width:710px){.layout{grid-template-columns:1fr}.desk{padding:12px 14px 38px}.desk aside{max-width:100%}.desk .item{padding:7px 10px}.mast{margin:14px 0}.desk article{scroll-margin-top:10px}}
@media print{.desk>*:not(.print){display:none}.desk .print{display:block;white-space:pre-wrap;overflow-wrap:anywhere;font:12pt/1.6 serif}.desk{padding:0;background:white;color:black}}
</style>
