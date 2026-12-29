module("luci.controller.uuplugin", package.seeall)

function index()
	-- 页面就是这套配置的入口：/etc/config/uuplugin 不在，说明包没装或已被移除。
	if not require("nixio.fs").access("/etc/config/uuplugin") then
		return
	end
	entry({"admin", "services", "uuplugin"}, cbi("uuplugin"), _("UU 加速器 / 远程开机"), 62).dependent = false
	entry({"admin", "services", "uuplugin", "logs"}, call("action_logs")).leaf = true
end

function action_logs()
	local http = require "luci.http"
	http.header("Cache-Control", "no-store")
	http.prepare_content("text/plain")
	-- Only read the log when the user opens it. Limit both rows and bytes.
	local pipe = io.popen("logread -e uuplugin 2>/dev/null | tail -n 80 | tail -c 16384")
	if pipe then
		for line in pipe:lines() do http.write(line .. "\n") end
		pipe:close()
	end
end
