local fs = require "nixio.fs"
local nixio = require "nixio"
local sys = require "luci.sys"
local uu = require "uuplugin.state"

local BIN_DIR = "/usr/lib/uu"
local ID_DIR = "/etc/uu/id"
local RUN_DIR = "/tmp/uu"
local CLOUD_PORT = 16000
local API_PORT = 16363

local function trim(value)
	return (value or ""):match("^%s*(.-)%s*$")
end

local function readfile(path)
	return trim(fs.readfile(path, 4096) or "")
end

-- App re-binding can change the live identity before the next backup or stop.
local function read_pair(name)
	local live = readfile(RUN_DIR .. "/" .. name)
	local saved = readfile(ID_DIR .. "/" .. name)
	return live, saved
end

-- 本地 API 是 App 在局域网里认设备的那一面：连得上就说明进程在服务，返回的 sn
-- 还能用来核对运行实例与页面显示的是不是同一个身份。
local function api_probe()
	local sock = nixio.socket("inet", "stream")
	if not sock then return nil end
	if not sock:setopt("socket", "sndtimeo", 1)
		or not sock:setopt("socket", "rcvtimeo", 1)
		or not sock:connect("127.0.0.1", API_PORT) then
		sock:close()
		return nil
	end
	if not sock:sendall("GET /router HTTP/1.0\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n") then
		sock:close()
		return nil
	end

	local parts, total = {}, 0
	while total < 8192 do
		local chunk = sock:recv(math.min(2048, 8192 - total))
		if not chunk or chunk == "" then break end
		parts[#parts + 1] = chunk
		total = total + #chunk
	end
	sock:close()

	local response = table.concat(parts)
	local header = response:find("\r\n\r\n", 1, true)
	local status = tonumber(response:match("^HTTP/%d+%.%d+ (%d%d%d)%s"))
	if not header or not status or status < 200 or status >= 300 then
		return nil
	end
	local body = trim(response:sub(header + 4))
	return body ~= "" and body or nil
end

local pids, running = {}, false
for pid in (sys.exec("pidof uuplugin xuplugin-guardian 2>/dev/null") or ""):gmatch("%d+") do
	local exe = fs.readlink("/proc/" .. pid .. "/exe")
	if exe == BIN_DIR .. "/uuplugin" or exe == RUN_DIR .. "/uuplugin" then
		running = true
		pids[#pids + 1] = pid
	elseif exe == BIN_DIR .. "/xuplugin-guardian" or exe == RUN_DIR .. "/xuplugin-guardian" then
		pids[#pids + 1] = pid
	end
end

local sn_live, sn_saved = read_pair(".sn")
local sn = sn_live ~= "" and sn_live or sn_saved
local activated = readfile(RUN_DIR .. "/activate_status")
local version = readfile(BIN_DIR .. "/uu.conf"):match("version=([^\r\n%s]+)") or ""

-- 进程没起来时这两项必然是否定的，就别去连本地端口（connect 要等 1 秒超时）、
-- 也别去读两张 /proc/net/tcp*：页面打开的速度不该由「插件没开」决定。
local api_body = running and api_probe() or nil
local api_sn, api_model = uu.api_fields(api_body)
local cloud = running and uu.cloud_connected(pids, CLOUD_PORT, fs) or false

local dashboard = Template("uuplugin/dashboard")
dashboard.state = running and (cloud and "online" or "working") or "offline"
dashboard.process = running and translate("运行中") or translate("已停止")
dashboard.process_hint = running and ("pid " .. table.concat(pids, ", "))
	or translate("procd 未持有进程")
dashboard.cloud = cloud and translate("已连接") or translate("未连接")
dashboard.cloud_hint = ("云端 :%d"):format(CLOUD_PORT)
dashboard.api = api_body and translate("有响应") or translate("无响应")
dashboard.api_hint = "127.0.0.1:" .. API_PORT
if api_model and api_model ~= "" then
	dashboard.api_hint = dashboard.api_hint .. " · " .. api_model
end
dashboard.sn = sn ~= "" and sn or translate("未生成")
if sn_live ~= "" and sn_saved ~= "" and sn_live ~= sn_saved then
	dashboard.sn_hint = translate("序列号未同步")
end
if api_sn and api_sn ~= "" and sn ~= "" and api_sn ~= sn then
	dashboard.api_hint = translate("运行实例的 sn 与页面身份不同")
end
dashboard.activated = activated == "" and translate("未激活")
	or (sn ~= "" and activated == sn and translate("已记录") or activated:sub(1, 60):gsub("\n", " "))
dashboard.version = version ~= "" and version or translate("未知")

m = Map("uuplugin", translate("UU 加速器 / 远程开机"))
m:append(dashboard)

-- 按钮必须落在具名 section 里：SimpleSection 不记 section 名，CBI 解析它的子节点
-- 时 section 为 nil，整张表单会在提交时挂掉。
local function action_group(title)
	local section = m:section(NamedSection, "main", "main", translate(title))
	return section
end

local function action(section, name, title, command, style)
	-- 按钮自带标题，option 的标题留空，否则 CBI 会在上面再印一遍同样的字。
	local button = section:option(Button, name, "")
	button.inputtitle = translate(title)
	button.inputstyle = style or "apply"
	function button.write()
		local rc = sys.call(command)
		m.message = rc == 0 and translate("已执行，上方状态会随页面刷新更新。")
			or translate("命令返回 %d，请查看下方日志。"):format(rc)
	end
end

local service = action_group("服务控制")
action(service, "start", "启动", "/etc/init.d/uuplugin start")
action(service, "stop", "停止", "/etc/init.d/uuplugin stop", "reset")
action(service, "restart", "重启", "/etc/init.d/uuplugin restart")

local settings = action_group("服务设置")

local enabled = settings:option(Flag, "enabled", translate("启用插件"))
enabled.default = "1"
enabled.rmempty = false

local level = settings:option(ListValue, "log_level", translate("日志级别"))
level:value("info", "info")
level:value("debug", "debug")
level.default = "info"

-- procd reloads once on config.change, after "Save & Apply" has committed
-- both options. Plain Save must not restart the running process.
local logs = Template("uuplugin/logs")
logs.url = require("luci.dispatcher").build_url("admin", "services", "uuplugin", "logs")
m:append(logs)

return m
