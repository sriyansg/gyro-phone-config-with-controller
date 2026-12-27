-- Adapted from AC Modders Team's Controller Tweaks, MIT (see LICENSE).
local settings={higherPrecision=false}
local car = ac.getCar(0) or error()
local ignoreChangesUntil = 0
local onConfigChange

---@class MappedConfig
---@field filename string
---@field ini ac.INIConfig
---@field data table
---@field original table
---@field map table
local MappedConfig = class('MappedConfig', function(filename, map)
  local ini = ac.INIConfig.load(filename)
  local data = ini:mapConfig(map)
  local key = 'app.ApexSteering:'..filename
  -- local original = stringify.tryParse(ac.load(key))
  local original = nil -- TODO: REMOVE THIS LINE
  if not original then
    ac.store(key, stringify(data))
    original = stringify.parse(stringify(data))
  end
  return {filename = filename, ini = ini, map = map, data = data, original = original}
end, class.NoInitialize)

function MappedConfig:reload()
  self.ini = ac.INIConfig.load(self.filename) or self.ini
  self.data = self.ini:mapConfig(self.map)
end

---@param section string
---@param key string
---@param value number|boolean
---@param triggerControlReload boolean?
function MappedConfig:set(section, key, value, triggerControlReload, hexFormat)
  if not self.data[section] then self.data[section] = {} end
  if type(value) == 'number' and not (value > -1e9 and value < 1e9) then error('Sanity check failed: '..tostring(value)) end
  if self.data[section][key] == value then return end
  self.data[section][key] = value
  setTimeout(function ()
    ac.log('Saving updated value: '..tostring(value))
    if onConfigChange then onConfigChange() end
    self.ini:setAndSave(section, key, hexFormat and string.format('0x%x', self.data[section][key]) or self.data[section][key])
    if triggerControlReload ~= false then
      setTimeout(function ()
        ac.log('Reloading control settings now')
        ac.reloadControlSettings()
      end, 0.02, 'reload')
    end
    ignoreChangesUntil = ui.time() + 4
  end, 0.02, section..key)
end

-- Actual configs:

local cfgControls = MappedConfig(ac.getFolder(ac.FolderID.Cfg)..'/controls.ini', {
  HEADER = { INPUT_METHOD = ac.INIConfig.OptionalString },
  STEER={LOCK=900,SCALE=1,STEER_GAMMA=1,STEER_FILTER=0,SPEED_SENSITIVITY=0},
  __EXTRA_CM={AUTO_ADJUST_SCALE=false}
})
local function slider(cfg, section, key, from, to, mult, format, tooltip, preprocess)
  if not cfg.data[section] then error('No such section: '..section, 2) end
  if not cfg.data[section][key] then error('No such key: '..key, 2) end
  if settings.higherPrecision then format = format:gsub('%.0f%%', '%.1f%%') end
  local curValue, moved = ui.slider('##'..section..key, mult < 0 and -mult / cfg.data[section][key] or cfg.data[section][key] * mult, from, to, format)
  if tooltip and (ui.itemHovered() or ui.itemActive()) then
    (type(tooltip) == 'function' and ui.tooltip or ui.setTooltip)(tooltip)
  end
  if preprocess then
    curValue = preprocess(curValue)
  end
  ui.sameLine(0, 4)
  local changed = math.abs(cfg.original[section][key] - (mult < 0 and -mult / curValue or curValue / mult)) > 0.0001
  if ui.button('##r'..section..key, vec2(20, 20), changed and ui.ButtonFlags.None or ui.ButtonFlags.Disabled) then
    moved = true
    curValue = mult < 0 and -mult / cfg.original[section][key] or cfg.original[section][key] * mult
  end
  ui.addIcon(ui.Icons.Restart, 10, 0.5, nil, 0)
  if ui.itemHovered() then
    local v = string.format(format:match('%%.+'), mult < 0 and -mult / cfg.original[section][key] or cfg.original[section][key] * mult)
    ui.setTooltip(string.format(changed and 'Click to restore original value: %s' or 'Original value: %s', v))
  end
  if not moved then return end
  curValue=math.max(from,math.min(to,curValue))
  local rounded = settings.higherPrecision and math.floor(curValue * 10) / 10 or math.floor(curValue)
  cfg:set(section, key, mult < 0 and -mult / curValue or rounded / mult, true)
end

---@param cfg MappedConfig
---@param section string
---@param key string
---@param label string
---@param tooltip string?
local function checkbox(cfg, section, key, label, tooltip)
  if cfg.data[section] == nil then error('No such section: '..section, 2) end
  if cfg.data[section][key] == nil then error('No such key: '..key, 2) end
  local curValue = cfg.data[section][key]
  if ui.checkbox(label, curValue) then curValue = not curValue end
  if tooltip and ui.itemHovered() then
    (type(tooltip) == 'function' and ui.tooltip or ui.setTooltip)(tooltip)
  end
  ui.sameLine(0, 0)
  ui.offsetCursorX(ui.availableSpaceX() - 20)
  local changed = cfg.original[section][key] ~= curValue
  if ui.button('##r'..section..key, vec2(20, 20), changed and ui.ButtonFlags.None or ui.ButtonFlags.Disabled) then
    curValue = cfg.original[section][key]
  end
  ui.addIcon(ui.Icons.Restart, 10, 0.5, nil, 0)
  if ui.itemHovered() then
    ui.setTooltip(string.format(changed and 'Click to restore original value: %s' or 'Original value: %s', cfg.original[section][key] and 'yes' or 'no'))
  end
  cfg:set(section, key, curValue, true)
end
local cfg=cfgControls
local status='Adjust a slider to save and reload controls.'
onConfigChange=function() status='Saved. Control reload requested.' end
local function scale(n)
  cfg:set('STEER','SCALE',n)
end
local function carLock()
  local ok,v=pcall(function() return ac.INIConfig.carData(0,'car.ini'):get('CONTROLS','STEER_LOCK',0) end)
  return ok and v>0 and v*2 or 0
end
local lock=carLock()
local manual=math.abs(cfg.data.STEER.SCALE)
function script.windowMain(dt)
  if cfg.data.HEADER.INPUT_METHOD~='WHEEL' then
    ui.textWrapped('Select wheel controls in Content Manager first.')
    return
  end
  local s=cfg.data.STEER
  local sign=s.SCALE<0 and -1 or 1
  ui.header('Steering')
  ui.pushItemWidth(ui.availableSpaceX()-28)
  local oldAuto=cfg.data.__EXTRA_CM.AUTO_ADJUST_SCALE
  local oldDegrees=s.LOCK
  local pct=math.abs(s.SCALE)*100
  local n,moved=ui.slider('##scale',pct,10,500,'Scale: %.1f%%')
  if moved then
    manual=math.max(.1,math.min(5,math.floor(n*10+.5)/1000))
    cfg:set('__EXTRA_CM','AUTO_ADJUST_SCALE',false)
    scale(sign*manual)
  end
  ui.sameLine(0,4)
  if ui.button('R##scale',vec2(20,20)) then
    manual=math.abs(cfg.original.STEER.SCALE)
    cfg:set('__EXTRA_CM','AUTO_ADJUST_SCALE',false)
    scale(sign*manual)
  end
  for _,step in ipairs({-1,1}) do
    if ui.button(step<0 and '-1%' or '+1%') then
      manual=math.max(.1,math.min(5,math.abs(s.SCALE)+step*.01))
      cfg:set('__EXTRA_CM','AUTO_ADJUST_SCALE',false)
      scale(sign*manual)
    end
    ui.sameLine()
  end
  if ui.checkbox('Invert',sign<0) then sign=-sign scale(-s.SCALE) end
  slider(cfg,'STEER','LOCK',40,2160,1,'Degrees: %.0f')
  if ui.button('Match Apex (106 degrees)') then cfg:set('STEER','LOCK',106) end
  checkbox(cfg,'__EXTRA_CM','AUTO_ADJUST_SCALE','Auto-adjust scale to car lock')
  local auto=cfg.data.__EXTRA_CM.AUTO_ADJUST_SCALE
  if auto and lock>0 and (not oldAuto or oldDegrees~=s.LOCK) then
    scale(sign*math.min(1,s.LOCK/lock))
  elseif oldAuto and not auto then scale(sign*manual) end
  if auto and lock==0 then ui.textWrapped('Car lock unavailable. CM will apply auto scale on launch.') end
  slider(cfg,'STEER','STEER_GAMMA',20,500,100,'Gamma: %.0f%%')
  slider(cfg,'STEER','STEER_FILTER',0,100,100,'Filter: %.0f%%')
  slider(cfgControls, 'STEER', 'SPEED_SENSITIVITY', 0, 100, 100, 'Speed sensitivity: %.0f%%', 'Reduces sensitivity when car accelerates')
  ui.popItemWidth()
  ui.text(string.format('In-game wheel: %+.1f deg',car.steer))
  if ui.button('Restore opening values') then
    for k,v in pairs(cfg.original.STEER) do cfg:set('STEER',k,v) end
    cfg:set('__EXTRA_CM','AUTO_ADJUST_SCALE',cfg.original.__EXTRA_CM.AUTO_ADJUST_SCALE)
    manual=math.abs(cfg.original.STEER.SCALE)
  end
  ui.sameLine()
  if ui.button('Reload') then cfg:reload() ac.reloadControlSettings() end
  ui.textWrapped(status)
end
