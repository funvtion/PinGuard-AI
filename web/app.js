const $=q=>document.querySelector(q)
const esc=x=>String(x??'—').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';')
const token=location.hash.slice(1)
let state,net,working=false,addRail=null
const statusLine=s=>$('#status').textContent=s
async function api(op,params={}){
  const r=await fetch('/api',{method:'POST',headers:{'X-PinGuard':token,'Content-Type':'application/json'},
    body:JSON.stringify({op,net,version:state?.version,...params})})
  const result=await r.json()
  if(!r.ok)throw Error(result.error||'请从启动程序重新打开工作台')
  return result
}
async function busy(fn){
  if(working)return
  working=true
  document.querySelectorAll('button,select,input,textarea').forEach(e=>e.disabled=true)
  try{await fn()}catch(e){statusLine('操作未完成 · '+e.message)}
  finally{
    working=false
    document.querySelectorAll('button,select,input,textarea').forEach(e=>e.disabled=false)
    $('#export').disabled=!state

  }
}
function message(who,txt,user=false){
  let el=document.createElement('div')
  el.className='msg'+(user?' user':'')
  el.innerHTML='<small>'+esc(who)+'</small>'+esc(txt)
  $('#messages').append(el)
  $('#messages').scrollTop=$('#messages').scrollHeight
}
function badge(count){return count?'<span class="badge risk">'+count+' 项提示</span>':'<span class="badge">工况内通过</span>'}
function nav(){
  if(!state)return
  const r=state.report
  $('#stats').innerHTML='<b>'+r.reviewed+'</b> / '+r.total_networks+' 个网络'
  $('nav').replaceChildren()
  let filter=$('#search').value.toLowerCase()
  for(const [name,row] of Object.entries(r.results)){
    if(![name,...row.pins].join(' ').toLowerCase().includes(filter))continue
    let btn=document.createElement('button')
    btn.className=net===name?'selected':''
    btn.innerHTML=esc(name)+' <span class="badge '+(row.findings.length?'risk':'')+'">'+(row.findings.length||'✓')+'</span>'
    btn.onclick=()=>{if(!working){net=name;draw()}}
    $('nav').append(btn)
  }
}
function circuit(row,title){
  if(!row.pulls.length&&row.findings.some(f=>f.code==='NO_PULL'))return '<figure><figcaption>'+esc(title)+' · 开漏网络</figcaption><div class="missing">'+row.pins.map(esc).join(' — ')+'<br>缺少上拉电阻</div></figure>'
  if(row.pulls.length!==1)return ''
  let p=row.pulls[0], ends=row.pins.filter(x=>!x.startsWith(p.ref+'.'))
  if(ends.length!==2)return ''
  return '<figure><figcaption>'+esc(title)+' · 局部连接示意</figcaption><svg viewBox="0 0 440 176" role="img" aria-label="上拉连接">'+
   '<g fill="none" stroke="#007c70" stroke-width="2.5"><path d="M202 32h36m-18 0v14l-7 5 14 9-14 9 14 9-14 9 7 5v37M107 129h226"/><circle cx="220" cy="129" r="4" fill="#007c70"/>'+
   '<rect x="9" y="108" width="98" height="42" rx="7" fill="white"/><rect x="333" y="108" width="98" height="42" rx="7" fill="white"/></g>'+
   '<g fill="#143249" font-family="Consolas,monospace" font-size="16" text-anchor="middle">'+
   '<text x="220" y="22">'+esc(p.rail)+'</text><text x="247" y="75" text-anchor="start">'+esc(p.ref)+' · '+esc(row.findings.some(f=>f.code==='VALUE')?p.value:p.ohm+' Ω')+'</text>'+
   '<text x="58" y="134">'+esc(ends[0])+'</text><text x="382" y="134">'+esc(ends[1])+'</text><text x="220" y="156">'+esc(net)+'</text></g></svg></figure>'
}
function metric(label,v){return '<div><small>'+esc(label)+'</small><b>'+esc(v)+'</b></div>'}
function draw(){
  nav()
  let r=state.report,row=r.results[net], old=state.fixed?.results[net],m=row.margins[0]
  let html='<div class="row"><h2>'+esc(net)+'</h2>'+badge(row.findings.length)+'</div><div class="muted">'+row.pins.map(esc).join('　·　')+'</div>'
  const delta=r.comparison
  if(delta){
    const items=(side)=>delta[side].map(d=>'<p>'+esc(d.net)+' · '+d.count+' 个端点<br><small>'+d.sample.map(esc).join('　')+'</small></p>').join('')
    html+='<details><summary>全板对比 · 完全一致 '+delta.exact+' · 仅名称不同 '+delta.renamed+' · 待核实 '+delta.schematic_only.length+' / '+delta.pcb_only.length+'</summary><small>按完整端点集合匹配，以下各列最多展示每组前六个端点。差异需结合实际装配核对。</small><div class="compare"><div><b>原理图</b>'+items('schematic_only')+'</div><div><b>PCB</b>'+items('pcb_only')+'</div></div></details>'
  }
  if(state.live){
    html+='<div id="targets"></div><div id="preview"></div>'
  }
  if(old)html+='<div class="compare">'+circuit(old,'修改前')+circuit(row,'副本读回')+'</div>'
  else html+=circuit(row,'当前工程')
  let metrics=''
  if(old)metrics+=metric('修改前',old.rise_ns==null?'缺少上拉':old.rise_ns+' ns')
  if(row.rise_ns!=null)metrics+=metric(old?'修改后':'上升时间',row.rise_ns+' ns')+metric('时间上限',row.limit+' ns')
  if(m&&!old)metrics+=metric('高电平裕量',m.nmh==null?'—':m.nmh+' V')+metric('低电平裕量',m.nml+' V')
  if(metrics)html+='<div class="metrics">'+metrics+'</div>'
  if(row.margins.length>1)html+='<small>上方为第一对端点</small>'+row.margins.map(pair=>'<p>'+esc(pair.driver)+' → '+esc(pair.receiver)+'　'+esc(pair.nmh)+' / '+esc(pair.nml)+' V</p>').join('')
  for(const f of row.findings)html+='<div class="finding"><b>'+esc(f.code)+'</b>'+esc(f.evidence)+'<small>'+esc(f.action)+'</small></div>'
  let trials=state.plans?.[net]?.trials
  if(trials?.length&&!old){
    html+='<h3>上拉试算 · 仅在内存中比较</h3>'
    for(let [index,t] of trials.entries()){
      let summary=t.accepted?t.ohm+' Ω · '+t.verified.rise_ns+' ns':t.reasons.map(i=>esc(i.evidence)).join('<br>')
      html+='<div class="trial"><span class="badge '+(t.accepted?'':'risk')+'">'+esc(t.rail)+' · '+esc(t.volts)+' V</span><div><b>'+(t.accepted?'候选方案':'排除')+'</b><br>'+summary+(state.can_add&&t.accepted&&row.findings.length===1&&row.findings[0].code==='NO_PULL'?'<br><button data-add="'+index+'">在网表副本添加上拉</button>':'')+'</div></div>'
    }
  }
  if(row.range_ohm)html+='<p>可用上拉范围　'+row.range_ohm.map(esc).join(' – ')+' Ω</p>'
  let parts=Object.entries(r.parts).filter(([ref])=>row.pins.some(x=>x.startsWith(ref+'.')))
  if(parts.length)html+='<details '+(row.pulls.length&&row.pins.length>2&&!row.candidate&&!old?'open':'')+'><summary>原理图器件与阻值</summary>'+parts.map(([ref,values])=>'<p>'+esc(ref)+'　'+esc(values[0].device)+'　'+esc(values[0].value)+(values[0].inherited?' · 库继承':'')+'</p>').join('')+'</details>'
  if(row.references)for(let [pin,ref] of Object.entries(row.references))html+='<footer>'+esc(pin)+' · '+esc(ref)+'</footer>'
  if(!state.live&&!state.fixed&&row.unprofiled?.length){
    html+='<section class="sheet"><h3>从 PDF 补充输入引脚</h3><small>仅在本机解析。请核对器件型号、封装、输入方向和供电范围。</small>'+
      '<div class="fields"><select id="pin" aria-label="缺少资料的引脚">'+row.unprofiled.map(p=>'<option>'+esc(p)+'</option>').join('')+'</select>'+
      '<label>供电 V <input type="number" id="vcc" min="0.01" step="0.01" value="3.3"></label></div>'+
      '<div class="fields"><input id="pdf" aria-label="手册路径" placeholder="本机数据手册路径"><button id="browsePDF">选择 PDF</button></div>'+
      '<button id="extract">提取参数</button><div id="evidence"></div></section>'
  }
  if(old)html+='<footer>'+esc(state.warning)+'<br>副本目录　'+esc(state.path)+'</footer>'
  if(row.candidate&&!state.fixed)html+='<button id="apply" class="primary">创建修复副本 · '+esc(row.candidate.ohm)+' Ω</button>'
  $('#content').innerHTML=html
  if(state.live){
    const refs=new Set(row.pins.map(pin=>pin.slice(0,pin.lastIndexOf('.'))))
    for(let ref of refs){
      const button=document.createElement('button')
      button.textContent='定位 '+ref
      button.onclick=()=>busy(async()=>{
        $('#preview').replaceChildren()
        statusLine('正在定位 '+ref+'…')
        let result=await api('locate',{ref})
        if(result.image){
          const img=new Image()
          img.src='data:'+result.image.mime+';base64,'+result.image.base64
          img.alt='编辑器画布 · '+ref
          $('#preview').append(img)
        }
        statusLine('已选中 '+result.ref+' · '+result.page)
      })
      $('#targets').append(button)
    }
  }
  if($('#extract'))bindSheet()
  document.querySelectorAll('[data-add]').forEach(button=>button.onclick=()=>{
    let t=trials[Number(button.dataset.add)]
    addRail=t.rail
    $('#summary').textContent=net+' → '+t.ohm+' Ω → '+t.rail+' ('+t.volts+' V)'
    $('#warning').textContent='创建独立网表和档案草案。未指定封装和料号，不改原理图与 PCB。'
    $('dialog').showModal()
  })
  if($('#apply'))$('#apply').onclick=()=>{
    addRail=null
    $('#warning').textContent='仅写原理图副本 Value。实际料号、BOM 与 PCB 仍需人工同步。'
    $('#summary').textContent=net+' · '+row.candidate.pin+'　'+row.pulls[0].ohm+' Ω → '+row.candidate.ohm+' Ω'
    $('dialog').showModal()
  }
}
function bindSheet(){
  const discard=()=>$('#evidence').replaceChildren()
  for(let id of ['#pdf','#pin','#vcc'])$(id).oninput=discard
  $('#browsePDF').onclick=()=>busy(async()=>{
    const r=await api('browse',{field:'datasheet'})
    if(r.path){discard();$('#pdf').value=r.path}
  })
  $('#extract').onclick=()=>busy(async()=>{
    discard()
    const pin=$('#pin').value
    statusLine('正在本机解析 PDF…')
    const r=await api('datasheet',{pin,file:$('#pdf').value,vcc:Number($('#vcc').value)})
    const labels={vih:'高门限',vil:'低门限',operating_max:'工作上限',abs:'绝对最大值',load:'输入电流幅值'}
    let html='<p><b>'+esc(r.file)+'</b> · '+esc(r.supply)+' V</p>'
    for(let [key,list] of Object.entries(r.evidence)){
      const value=r.values[key]
      html+='<div class="datum"><b>'+labels[key]+'</b><span>'+(value==null?'待核对':value+(key==='load'?' mA':' V'))+'</span><small>'+
        list.map(item=>'第 '+item.page+' 页 · '+esc(item.line)).join('<br>')+'</small></div>'
    }
    if(r.unresolved.length)html+='<p>候选缺失或冲突，不能自动补齐。请人工核对原始表格。</p>'
    else html+='<label><input type="checkbox" id="verified"> 已核对 '+esc(pin)+' 为该型号输入端，页码、工况和数值适用</label><button class="primary" id="adopt">另存档案并复查</button>'
    $('#evidence').innerHTML=html
    statusLine('候选参数尚未写入 · 请核对手册原文')
    if($('#adopt'))$('#adopt').onclick=async()=>{
      if(!$('#verified').checked)return statusLine('请先核对输入引脚、工况和参数')
      let saved
      await busy(async()=>{saved=await api('confirm_sheet',{pin,confirm:true})})
      if(!saved)return
      $('#case').value='custom'
      $('#case').onchange()
      $('#source').value=saved.source
      $('#profile').value=saved.path
      await scan()
      if(state)statusLine('已复查新档案 · 原始文件未改动 · '+saved.path)
    }
  })
}
function clear(){
  state=null;net=null
  for(const id of ['#content','#stats','nav','#messages'])$(id).replaceChildren()
  $('#search').value=$('#ask').value=''
  $('#cloud').checked=false
  $('#cloudbox').hidden=true
  $('#mode').textContent='本机运行'
  $('#export').disabled=true
}
function scan(){return busy(async()=>{
  clear()
  statusLine('正在读取工程与档案…')
  state=await api('scan',{case:$('#case').value,session:$('#windows').value,compare:$('#compare').value,source:$('#source').value,profile:$('#profile').value})
  net=Object.keys(state.report.results)[0]
  $('#cloudbox').hidden=!state.model
  statusLine(state.source+(state.live?'　/　已从画布读取 · ':'　/　已从磁盘读取 · ')+Object.values(state.report.results).reduce((n,x)=>n+x.findings.length,0)+' 条提示')
  message('本地规则','可以指定网络，例如“检查 UART”或“比较 IRQ 上拉方案”。修改工程需要单独确认。')
  draw()
})}
function discover(){return busy(async()=>{
  clear()
  $('#windows').replaceChildren()
  statusLine('查询嘉立创 EDA 会话中…')
  const {windows}=await api('sessions')
  for(const w of windows)$('#windows').add(new Option((w.hidden?'后台 · ':'')+w.title+' · '+String(w.id).slice(0,6),w.id))
  statusLine(windows.length?'选择窗口及 JSON 档案后点击重新检查':'未找到窗口，请在专业版中打开原理图后刷新')
})}
$('#discover').onclick=discover
$('#windows').onchange=clear
$('#compare').oninput=clear
$('#pickBoard').onclick=()=>busy(async()=>{
  const r=await api('browse',{field:'source'})
  if(r.path){clear();$('#compare').value=r.path}
})
$('#case').onchange=()=>{
  clear()
  const live=$('#case').value==='live'
  $('#live').hidden=!live
  for(const q of ['#source','#pickSource','#watchBox'])$(q).hidden=live
  $('#watch').checked=false
  $('#custom').hidden=!live&&$('#case').value!=='custom'
  if(live)return discover()
  if($('#custom').hidden)scan()
  else statusLine('选择已保存的工程和参数档案后点击检查。')
}
$('#scan').onclick=scan
$('#search').oninput=nav
for(const field of ['source','profile']){
  $('#'+field).oninput=clear
  $('#pick'+field[0].toUpperCase()+field.slice(1)).onclick=()=>busy(async()=>{
    const result=await api('browse',{field})
    if(result.path){clear();$('#'+field).value=result.path}
  })
}
$('#cancel').onclick=()=>$('dialog').close()
$('#confirm').onclick=()=>busy(async()=>{
  $('dialog').close()
  statusLine('正在创建副本并重新读取…')
  let r=await api(addRail===null?'apply':'add_pull',{confirm:true,rail:addRail})
  state.version=r.version;state.plans=null;state.fixed=state.report;state.report=r.after;state.path=r.path;state.warning=r.warning
  draw()
  statusLine('已完成副本复验 · 原始工程未改动 · 重新检查可返回原工程')
  message('副本读回',net+' 已复验。'+r.warning)
})
$('#export').onclick=()=>busy(async()=>{
  let r=await api('export'),a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([r.html],{type:'text/html'}));a.download='PinGuard.html';a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
})
$('#cloud').onchange=()=>$('#mode').textContent=$('#cloud').checked?state.model:'本机运行'
function ask(q){return busy(async()=>{
  if(!state)throw Error('请先检查工程')
  const cloud=$('#cloud').checked
  message('你',q,true)
  $('#ask').value=''
  if(cloud)message('模型请求','已发送所选网络证据，等待回答…')
  let r
  try{r=await api('ask',{question:q,cloud})}catch(e){
    message('请求失败',e.message+'。未自动重试。')
    throw e
  }
  net=r.net;state.plans??=Object.create(null);state.plans[net]=r.plan;draw()
  message((cloud?state.model:'本地规则')+' · '+net,r.reply)
})}
$('form').onsubmit=e=>{e.preventDefault();ask($('#ask').value)}
$('#ask').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('form').requestSubmit()}}
document.querySelectorAll('#chips button').forEach(b=>b.onclick=()=>ask(b.textContent))
scan()


setInterval(async()=>{
  if(working||!state||state.fixed||!$('#watch').checked||$('#custom').hidden||$('dialog').open||$('#ask').value||$('#pdf')?.value)return
  const version=state.version
  try{
    const result=await api('changed')
    if(result.changed&&version===state?.version&&!working&&!$('dialog').open)await scan()
  }catch(e){
    if(version===state?.version){$('#watch').checked=false;statusLine('已停止监看 · '+e.message)}
  }
},3000)
