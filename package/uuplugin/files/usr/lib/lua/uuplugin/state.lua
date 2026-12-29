-- Check the remote port, ESTABLISHED state and ownership. Keep only the
-- plugin's socket inodes in memory, never the full system-wide TCP tables.
local M = {}

local function socket_inodes(pids, fs)
	local sockets = {}
	for _, pid in ipairs(pids) do
		local path = "/proc/" .. pid .. "/fd/"
		local entries = fs.dir(path)
		if entries then
			for fd in entries do
				local target = fs.readlink(path .. fd)
				local inode = target and target:match("^socket:%[(%d+)%]$")
				if inode and inode ~= "0" then sockets[inode] = true end
			end
		end
	end
	return sockets
end

function M.cloud_connected(pids, port, fs, open)
	local sockets = socket_inodes(pids, fs)
	if not next(sockets) then return false end

	local want = string.format("%04X", port)
	for _, path in ipairs({"/proc/net/tcp", "/proc/net/tcp6"}) do
		local file = (open or io.open)(path, "r")
		if file then
			for line in file:lines() do
				local remote, offset = line:match("^%s*%d+:%s+%S+%s+%x+:(%x+)%s+01%s+()")
				if remote and remote:upper() == want then
					local inode = line:match("^%S+%s+%S+%s+%S+%s+%S+%s+%S+%s+(%d+)", offset)
					if sockets[inode] then
						file:close()
						return true
					end
				end
			end
			file:close()
		end
	end
	return false
end

-- The bundled client returns CRLF-separated key:value records from /router.
-- Other releases may send JSON. Only display the two fields used by LuCI.
function M.api_fields(body)
	if not body then return nil end
	local function field(name)
		return body:match('"' .. name .. '"%s*:%s*"([^"]*)"')
			or ("\n" .. body):match("\n" .. name .. ":[ \t]*([^\r\n]+)")
	end
	return field("sn"), field("model")
end

return M
