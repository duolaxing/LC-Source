'use strict'
const $ = q => document.querySelector(q)
let all = [], filter = '全部', timer, fallback=false
function notice(s) {
  clearTimeout(timer)
  $('#notice').textContent = s
  $('#notice').hidden = false
  timer = setTimeout(() => $('#notice').hidden = true, 2800)
}
$('#help').onclick = () => $('dialog').showModal()
$('#address').onclick = e => e.target.select()
$('#copy').onclick = async () => {
  try { await navigator.clipboard.writeText($('#address').value); notice('已复制，前往「源」粘贴即可') }
  catch { $('#address').focus(); $('#address').select(); notice('地址已选中，请手动复制') }
}
function el(tag, cls, value) {
  const n=document.createElement(tag)
  if(cls) n.className=cls
  if(value) n.textContent=value
  return n
}
function link(cls,label,href) {
  const n=el('a',cls,label)
  if (/^https?:\/\//.test(href)) n.href=href
  n.rel='noreferrer'
  return n
}
function card(a){
  const article=el('article'), top=el('div','top'), icon=el('div','ico',a.name.slice(0,2)), name=el('div')
  const v=a.versions[0]
  icon.style.backgroundColor=a.tintColor
  const img=el('img')
  img.alt=''
  img.referrerPolicy='no-referrer'
  img.loading='lazy'
  img.onerror=()=>img.remove()
  img.src=a.iconURL.replace('https://raw.githubusercontent.com/duolaxing/LC-Source/main/assets/','assets/')
  icon.append(img)
  name.append(el('b','name',a.name),el('div','meta','v'+v.version+'  ·  iOS '+v.minOSVersion+'+'))
  top.append(icon,name)
  const foot=el('div','foot')
  foot.append(link('', '发布页 ↗', a.website),el('small','',v.date.slice(0,10)),link('ipa','IPA ↓ '+(v.size/1e6).toFixed(1)+' MB',v.downloadURL))
  article.append(top,el('div','desc',a.localizedDescription),el('div','bid',a.bundleIdentifier),foot)
  return article
}
function render() {
  const q=$('input[type=search]').value.trim().toLowerCase()
  const list=all.filter(a=>(filter==='全部'||a.lcCategory===filter)&&[a.name,a.bundleIdentifier,a.developerName].join(' ').toLowerCase().includes(q))
  list.sort((a,b)=>$('select').selectedIndex?a.name.localeCompare(b.name,'zh-CN'):b.versionDate.localeCompare(a.versionDate))
  $('#grid').replaceChildren(...list.map(card))
  $('#count').textContent=list.length+' 款'
  $('#status').textContent=list.length?(fallback?'当前显示备用清单，最新版本请以订阅地址为准。':''):'没有找到匹配的应用。'
  $('#status').hidden=!$('#status').textContent
}
document.querySelectorAll('.choices button').forEach(b=>b.onclick=()=>{
  filter=b.textContent
  document.querySelectorAll('.choices button').forEach(t=>t.setAttribute('aria-pressed',String(t===b)))
  render()
})
$('select').onchange=render
$('input[type=search]').oninput=render
async function read(url) {
  const controller=new AbortController()
  const t=setTimeout(()=>controller.abort(),9000)
  try{
    const res=await fetch(url,{signal:controller.signal,cache:'no-cache'})
    if(!res.ok)throw Error('网络错误')
    const data=await res.json()
    if(!data.apps?.length)throw Error('清单为空')
    return data.apps
  } finally {clearTimeout(t)}
}
async function load(){
  const local=read('apps.json').catch(()=>null)
  const live=read($('#address').value).catch(()=>null)
  const cached=await local
  if(cached){all=cached;render()}
  const latest=await live
  if(latest) all=latest
  else fallback=true
  if(all.length) render()
  else {$('#status').hidden=false;$('#status').textContent='暂时无法加载清单，请稍后刷新。仍可复制上方订阅地址。'}
}
load()
