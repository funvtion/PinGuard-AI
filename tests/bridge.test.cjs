const fs = require('node:fs')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const test = require('node:test')
const script = fs.readFileSync('tools/export-active.js', 'utf8')
function run(file, saveFile) {
  return vm.runInNewContext(script, {eda:{
    sch_ManufactureData:{async getNetlistFile(name,type){
      assert.equal(name,'PinGuard')
      assert.equal(type,'Protel2')
      return file
    }},
    sys_FileSystem:{saveFile}
  }})
}
test('preserves the netlist returned by the host', async()=>{
  const file=new Blob([fs.readFileSync('examples/mixed.net')])
  let saved
  await run(file,(data,name)=>{saved={data,name}})
  assert.equal(saved.data,file)
  assert.equal(saved.name,'PinGuard.net')
})
test('does not export invalid results', async()=>{
  for(const value of [undefined,new Blob(),new Blob(['not a netlist'])]){
    await assert.rejects(run(value,()=>assert.fail('unexpected export')), /未返回|未找到/)
  }
})
