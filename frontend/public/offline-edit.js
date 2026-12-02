import {readCopy,storeCopy,clearCopy} from './notebook-vault.js'
const el=id=>document.getElementById(id)
let doc,secret,working=false
const tell=s=>{el('notice').textContent=s}
el('unlock').onclick=async()=>{
  try {secret=el('password').value;doc=await readCopy(secret);el('password').value='';el('title').textContent=doc.title
    el('page').replaceChildren(...doc.pages.map((_,i)=>new Option(String(i+1),String(i))))
    el('note').value=doc.pages[0];el('editor').hidden=false;tell(doc.pending?'有待同步的校对':'已解锁本机副本')
  }catch(e){tell(e.message)}
}
el('page').onchange=()=>{el('note').value=doc.pages[Number(el('page').value)]}
el('note').oninput=()=>{doc.pages[Number(el('page').value)]=el('note').value;doc.pending=true;tell('有尚未保存的校对')}
el('save').onclick=async()=>{try{await storeCopy(doc,secret);tell('已加密保存在本机')}catch(e){tell(e.message)}}
async function sync(){
  if(!doc?.pending || working)return
  working=true;el('note').disabled=true
  try {
    await storeCopy(doc,secret)
    const r=await fetch('/api/study/sources/'+doc.id+'?user_id='+encodeURIComponent(doc.owner),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:doc.title,revision:doc.revision,pages:doc.pages})})
    if(r.status===409)throw Error('其他设备已修改此资料。离线稿已保留，请复制所需段落，回到在线资料核对。')
    if(!r.ok)throw Error(r.status===401?'请先在线登录原账号，再同步':'同步失败，离线稿已保留')
    doc.revision=(await r.json()).revision;doc.pending=false;await storeCopy(doc,secret);tell('已同步到账号')
  }catch(e){tell(e.message)}finally{working=false;el('note').disabled=false}
}
el('sync').onclick=sync;window.addEventListener('online',sync)
el('erase').onclick=()=>{if(confirm('移除这台设备上的离线副本和未同步修改？')){clearCopy();location.reload()}}
