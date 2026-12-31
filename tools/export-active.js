// Run in a JLCEDA Pro schematic extension context after the canvas settles.
(async function exportActiveSchematic() {
  const file = await eda.sch_ManufactureData.getNetlistFile('PinGuard', 'Protel2')
  if (!file || !file.size) throw new Error('画布未返回有效网表，请检查当前原理图')
  const text = await file.text()
  if (!/^\s*\(\s*$/m.test(text)) throw new Error('未找到 Protel2 网络分组，已取消导出')
  await eda.sys_FileSystem.saveFile(file, 'PinGuard.net')
  return {bytes: file.size, format: 'Protel2'}
})()

