// The encryption key lives only in memory. Only the active user's explicit offline copy is stored.
const user = () => JSON.parse(localStorage.getItem('user') || '{}').id
const slot = () => 'study-offline-v1-' + user()
const encode = bytes => btoa(Array.from(bytes, c => String.fromCharCode(c)).join(''))
const decode = text => Uint8Array.from(atob(text), c => c.charCodeAt(0))
async function derive(password,salt) {
  const root=await crypto.subtle.importKey('raw',new TextEncoder().encode(password),'PBKDF2',false,['deriveKey'])
  return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:220000,hash:'SHA-256'},root,{name:'AES-GCM',length:256},false,['encrypt','decrypt'])
}
export async function storeCopy(data,password) {
  if (data.owner !== user()) throw Error('登录账号已切换，请重新登录原账号')
  if (!user() || !crypto.subtle || password.length<8) throw Error('请在 HTTPS 或本机地址使用至少 8 位的离线口令')
  const salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12))
  const bytes=await crypto.subtle.encrypt({name:'AES-GCM',iv},await derive(password,salt),new TextEncoder().encode(JSON.stringify(data)))
  localStorage.setItem(slot(),JSON.stringify({salt:encode(salt),iv:encode(iv),bytes:encode(new Uint8Array(bytes))}))
}
export async function readCopy(password) {
  const entry=JSON.parse(localStorage.getItem(slot()) || 'null')
  if(!entry || !user()) throw Error('此账号在本机没有离线资料')
  try {const bytes=await crypto.subtle.decrypt({name:'AES-GCM',iv:decode(entry.iv)},await derive(password,decode(entry.salt)),decode(entry.bytes));return JSON.parse(new TextDecoder().decode(bytes))}
  catch {throw Error('无法解锁，请检查口令')}
}
export function hasCopy(){return Boolean(localStorage.getItem(slot()))}
export function clearCopy(){localStorage.removeItem(slot())}
