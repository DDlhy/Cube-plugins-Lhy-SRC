-- SPDX-License-Identifier: AGPL-3.0-only
-- Cube icon delivery. UI/file conventions adapted from Chaos b2dcd6b.
local lvgl = require("lvgl")
local PACK_NAME = "__PACK_NAME__"
local PACK_ID = "__PACK_ID__"
local ROOT = "/data/cube/system-icons/icon"
local FINAL = ROOT .. "/" .. PACK_NAME
local STAGE = ROOT .. "/.incoming-" .. PACK_ID
local BACKUP = ROOT .. "/.previous-" .. PACK_ID
local base = SCRIPT_PATH or ""
if base ~= "" and base:sub(-1) ~= "/" then base = base .. "/" end
local RESOURCE = base .. "pack.bin"
local CHUNK = 65536
local job = { stage = 0, records = {}, seen = {} }
local timer, status_label, progress_label, button_label

local function short(s, limit)
  local i, units = 1, 0
  while i <= #s do
    local b = s:byte(i)
    local n = b < 128 and 1 or (b < 224 and 2 or (b < 240 and 3 or 4))
    local w = b < 128 and 0.55 or 1
    if units + w > limit then return s:sub(1, i - 1) .. "…" end
    units, i = units + w, i + n
  end
  return s
end
local function set_status(text, color)
  if status_label then status_label:set { text = short(tostring(text), 14), text_color = color or 0xEDEFF4 } end
end
local function progress(text)
  if progress_label then progress_label:set { text = text } end
end
local function u32(s, at)
  local a,b,c,d = s:byte(at, at + 3)
  if not d then return nil end
  return a + b * 256 + c * 65536 + d * 16777216
end
local function read_exact(f, n)
  local parts, used = {}, 0
  while used < n do
    local data = f:read(n - used)
    if type(data) ~= "string" or #data == 0 or #data > n - used then return nil end
    parts[#parts + 1], used = data, used + #data
  end
  return table.concat(parts)
end
local function quote(s) return "'" .. s:gsub("'", "'\\''") .. "'" end
local function exists(path)
  local ok, result = pcall(os.rename, path, path)
  return ok and not not result
end
local function rename(a, b)
  local ok, result = pcall(os.rename, a, b)
  return ok and not not result
end
local function clean(path)
  pcall(os.execute, "rm -rf " .. quote(path))
  return not exists(path)
end
local function close_files()
  for _, key in ipairs { "src", "dst", "verify" } do
    if job[key] then pcall(function() job[key]:close() end) job[key] = nil end
  end
end
local function finish(ok, text)
  close_files()
  job.stage = 0
  if timer then timer:pause() end
  set_status(text, ok and 0x8DE6BC or 0xFFA2B6)
  progress(ok and "进入 Cube 选择图标包" or "旧图标包不会被直接清空")
  if button_label then button_label:set { text = ok and "重新投递" or "重试投递" } end
end
local function valid_name()
  return #PACK_NAME > 0 and #PACK_NAME <= 63 and PACK_NAME:sub(1,1) ~= "."
    and not PACK_NAME:find("[/\\:]") and not PACK_NAME:find("[%z\1-\31\127]")
    and #PACK_ID == 12 and PACK_ID:match("^%d+$")
end
local function step()
  if job.stage == 1 then
    if not valid_name() then finish(false, "图标包名称无效") return end
    local f = io.open(RESOURCE, "rb")
    if not f then finish(false, "缺少图标数据") return end
    job.src = f
    local length = f:seek("end")
    if not length or length < 8 or length > 16777215 or f:seek("set", 0) ~= 0 then
      finish(false, "图标数据长度无效") return
    end
    local head = read_exact(f, 8)
    if not head or head:sub(1,4) ~= "CIPK" then finish(false, "图标数据格式错误") return end
    local count = u32(head, 5)
    if count < 1 or count > 256 then finish(false, "图标文件数量无效") return end
    job.count, job.total, job.cursor, job.index = count, length, 8, 1
    job.records, job.seen = {}, {}
    job.stage = 2
    set_status("检查图标数据")
    return
  end
  if job.stage == 2 then
    if job.index > job.count then
      if job.cursor ~= job.total then finish(false, "图标数据存在多余内容") return end
      job.stage = 3
      return
    end
    local f = job.src
    if f:seek("set", job.cursor) ~= job.cursor then finish(false, "图标数据定位失败") return end
    local head = read_exact(f, 5)
    if not head then finish(false, "图标记录不完整") return end
    local size, n = u32(head, 1), head:byte(5)
    if n < 1 or n > 64 then finish(false, "图标文件名无效") return end
    local name = read_exact(f, n)
    if not name or not name:match("^[A-Za-z0-9_]+%.bin$") or job.seen[name] then
      finish(false, "图标文件名重复或无效") return
    end
    local limit = name:match("_anim%.bin$") and 1048576 or 524288
    local offset = job.cursor + 5 + n
    if size < 1 or size > limit or offset + size > job.total
      or (name == "animations.bin" and size ~= 20) then
      finish(false, "图标文件长度无效") return
    end
    job.records[job.index] = { name = name, size = size, offset = offset }
    job.seen[name], job.cursor, job.index = true, offset + size, job.index + 1
    progress("检查 " .. (job.index - 1) .. " / " .. job.count)
    return
  end
  if job.stage == 3 then
    pcall(os.execute, "mkdir -p " .. quote(ROOT))
    -- Recover an interrupted directory swap before starting another delivery.
    if exists(BACKUP) then
      if not exists(FINAL) then
        if not rename(BACKUP, FINAL) then finish(false, "恢复旧图标包失败") return end
      elseif not clean(BACKUP) then finish(false, "清理旧备份失败") return end
    end
    if not clean(STAGE) then finish(false, "清理临时目录失败") return end
    pcall(os.execute, "mkdir -p " .. quote(STAGE))
    if not exists(STAGE) then finish(false, "无法创建图标目录") return end
    job.index, job.stage = 1, 4
    set_status("开始投递")
    return
  end
  if job.stage == 4 then
    if job.index > job.count then job.stage = 5 return end
    local item = job.records[job.index]
    if job.verify then
      local n = math.min(CHUNK, item.size - job.done)
      local expected, actual = read_exact(job.src, n), read_exact(job.verify, n)
      if not expected or not actual or expected ~= actual then finish(false, "文件回读校验失败") return end
      job.done = job.done + n
      if job.done == item.size then
        if job.verify:read(1) then finish(false, "文件回读长度错误") return end
        local ok, result = pcall(function() return job.verify:close() end)
        job.verify = nil
        if not ok or not result then finish(false, "文件关闭失败") return end
        progress("已校验 " .. job.index .. " / " .. job.count)
        job.index = job.index + 1
      end
      return
    end
    if not job.dst then
      if job.src:seek("set", item.offset) ~= item.offset then finish(false, "图标数据定位失败") return end
      job.dst = io.open(STAGE .. "/" .. item.name, "wb")
      if not job.dst then finish(false, "无法写入图标文件") return end
      job.done = 0
    end
    local n = math.min(CHUNK, item.size - job.done)
    local data = read_exact(job.src, n)
    if not data then finish(false, "图标数据读取失败") return end
    local ok, result = pcall(function() return job.dst:write(data) end)
    if not ok or not result then finish(false, "写入失败，检查剩余空间") return end
    job.done = job.done + n
    set_status("投递 " .. job.index .. " / " .. job.count)
    if job.done == item.size then
      local closed, result = pcall(function() return job.dst:close() end)
      job.dst = nil
      if not closed or not result then finish(false, "文件写入未完成") return end
      job.verify = io.open(STAGE .. "/" .. item.name, "rb")
      if not job.verify or job.src:seek("set", item.offset) ~= item.offset then
        finish(false, "无法回读图标文件") return
      end
      job.done = 0
    end
    return
  end
  if job.stage == 5 then
    local moved = false
    if exists(FINAL) then
      if not rename(FINAL, BACKUP) then finish(false, "无法替换同名图标包") return end
      moved = true
    end
    if not rename(STAGE, FINAL) then
      if moved then rename(BACKUP, FINAL) end
      finish(false, "提交失败，请再次投递恢复") return
    end
    if moved then clean(BACKUP) end
    finish(true, "已投递 " .. job.count .. " 个文件")
  end
end
local function start()
  if job.stage ~= 0 then return end
  if not timer then
    timer = lvgl.Timer {
      period = 200, repeat_count = -1, paused = true,
      cb = function(t)
        local ok, message = pcall(step)
        if not ok then finish(false, "投递中断，请重试") return end
        if job.stage ~= 0 then t:ready() end
      end,
    }
    if not timer then set_status("无法启动投递", 0xFFA2B6) return end
  end
  close_files()
  job.stage, job.records, job.seen = 1, {}, {}
  button_label:set { text = "正在投递" }
  set_status("准备投递")
  progress("请等待文件写入与校验")
  timer:resume()
end

local W, H = lvgl.HOR_RES(), lvgl.VER_RES()
local root = lvgl.Object(nil, {w=W,h=H,bg_color=0x000000,bg_opa=lvgl.OPA(100),border_width=0,outline_width=0,pad_all=0})
root:clear_flag(lvgl.FLAG.SCROLLABLE)
root:add_flag(lvgl.FLAG.CLICKABLE)
root:add_flag(lvgl.FLAG.EVENT_BUBBLE)
local function label(parent,text,size,color,y)
  return lvgl.Label(parent,{text=text,text_color=color,text_font=lvgl.Font("MiSans-Regular",size),align={type=lvgl.ALIGN.CENTER,x_ofs=0,y_ofs=y}})
end
label(root,"图标投递",34,0xFFFFFF,-175)
label(root,short(PACK_NAME,10),26,0xC7B4F4,-130)
local card = lvgl.Object(root,{w=W-32,h=130,bg_color=0x17191E,bg_opa=lvgl.OPA(100),border_width=1,border_color=0x292C34,radius=24,pad_all=0,align={type=lvgl.ALIGN.CENTER,x_ofs=0,y_ofs=-20}})
card:clear_flag(lvgl.FLAG.SCROLLABLE)
card:add_flag(lvgl.FLAG.EVENT_BUBBLE)
status_label = label(card,"准备就绪",22,0xFFFFFF,-15)
progress_label = label(card,"等待开始投递",18,0xA4A9B5,22)
local button = lvgl.Object(root,{w=W-32,h=64,bg_color=0xA9EBCD,bg_opa=lvgl.OPA(100),border_width=0,radius=24,pad_all=0,align={type=lvgl.ALIGN.CENTER,x_ofs=0,y_ofs=110}})
button:clear_flag(lvgl.FLAG.SCROLLABLE)
button:add_flag(lvgl.FLAG.CLICKABLE)
button:add_flag(lvgl.FLAG.EVENT_BUBBLE)
button_label = label(button,"投递图标",24,0x183C30,0)
button:onClicked(function() local ok = pcall(start) if not ok then finish(false,"无法启动投递") end end)
label(root,"投递后进入 Cube 选择图标包",18,0xADB2BD,165)
label(root,"覆盖同名包前先恢复系统图标",17,0x777E8D,193)
