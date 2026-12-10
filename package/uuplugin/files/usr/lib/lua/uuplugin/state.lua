-- /proc/net/tcp 的解析，用来回答一个具体问题：插件的云端控制通道是不是真的
-- 建起来了。
--
-- 这里只做纯计算。文件读取和 readlink 由调用方传进来，所以 tests/test_uuplugin.py
-- 能用固定样本喂它，而不是只能在路由器上验证。页面之所以值得单独算这一项：
-- 进程活着不等于通道在，「已连接」写错方向比不写更糟，而 ESTABLISHED 只说明
-- 某条连接存在，必须再确认这条 socket 的 inode 属于插件的 fd，才能说是它连的。
--
-- /proc/net/tcp 的一行（表头之后）是：
--   sl local_address rem_address st tx:rx tr:tm->when retrnsmt uid timeout inode
-- 其中 local/rem 形如 0100007F:3E80（小端十六进制地址 + 四位十六进制端口），
-- st 为 01 表示 ESTABLISHED。

local M = {}

local function tokens(line)
	local out = {}
	for token in line:gmatch("%S+") do out[#out + 1] = token end
	return out
end

-- 把 text 里所有 "远端端口为 port 且已建立" 的 socket inode 收进 into。
-- 传 into 就能把 tcp 与 tcp6 两张表并进同一个集合。
function M.established_inodes(text, port, into)
	into = into or {}
	local want = string.format("%04X", port)

	for line in (text or ""):gmatch("[^\n]+") do
		local field = tokens(line)
		-- 表头的第一列是 "sl"，不是序号；用它把表头挡掉。
		if field[1] and field[1]:match("^%d+:$") and field[4] == "01" then
			local remote = field[3] and field[3]:match("(%x+)$")
			if remote and remote:upper() == want and field[10] then
				into[field[10]] = true
			end
		end
	end

	return into
end

-- 任意一个 pid 拥有指向 port 的 ESTABLISHED 连接。
function M.cloud_connected(pids, tables, port, readlink)
	local inodes = {}
	for _, text in ipairs(tables or {}) do
		M.established_inodes(text, port, inodes)
	end
	if not next(inodes) then return false end

	for _, pid in ipairs(pids or {}) do
		local path = "/proc/" .. pid .. "/fd/"
		for fd = 0, 255 do
			local target = readlink(path .. fd)
			local inode = target and target:match("^socket:%[(%d+)%]$")
			if inode and inodes[inode] then return true end
		end
	end
	return false
end

return M
