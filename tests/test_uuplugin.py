"""UU 插件的三块可离线验证的部分：包接线、启动脚本的状态迁移、通道判据。

真机上的东西（云端 :16000 通道、nft 下发、App 绑定）不在这里，但凡是能在本机
证伪的都钉住：镜像里的文件是不是真装着、身份在 tmpfs 与 overlay 之间怎么搬、
某条 socket 到底算不算插件自己的。
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / 'package/uuplugin'
INIT = PKG / 'files/etc/init.d/uuplugin'
STATE = PKG / 'files/usr/lib/lua/uuplugin/state.lua'
MAKEFILE = PKG / 'Makefile'


class PackageWiringTests(unittest.TestCase):
    def test_every_packaged_file_is_installed(self):
        # 写了文件却忘了在 install 里装，是这里最容易犯的错，而它只在镜像里
        # 才暴露：页面上少一个文件就是 500。
        makefile = MAKEFILE.read_text()
        for path in sorted((PKG / 'files').rglob('*')):
            if path.is_dir():
                continue
            with self.subTest(file=str(path.relative_to(PKG))):
                self.assertIn('./files/' + path.relative_to(PKG / 'files').as_posix(),
                              makefile)

    def test_the_download_is_pinned_by_version_and_hash(self):
        makefile = MAKEFILE.read_text()
        self.assertIn('PKG_SOURCE:=uuplugin-$(PKG_VERSION).tar.gz', makefile)
        self.assertIn('PKG_SOURCE_URL_FILE:=uu.tar.gz', makefile)
        self.assertIn('PKG_SOURCE_URL:=https://uurouter.gdl.netease.com/uuplugin/openwrt-arm/v$(PKG_VERSION)',
                      makefile)
        # 24.10 的 download.mk 只把 PKG_HASH 接到 check_download_integrity 上，
        # PKG_MD5SUM 已经降级为一条警告。
        self.assertRegex(makefile, r'\nPKG_HASH:=[0-9a-f]{64}\n')
        self.assertNotRegex(makefile, r'(?m)^PKG_MD5SUM')
        # 二进制只有 arm 版本，包本身必须自我限定，别等交叉编译跑完才失败。
        self.assertIn('DEPENDS:=@arm', makefile)

    def test_prepare_copies_the_package_into_the_build_tree(self):
        self.assertIn('cp -R "$PROJECT/package/uuplugin" package/',
                      (ROOT / 'scripts/prepare.sh').read_text())

    def test_config_selects_the_package(self):
        self.assertIn('CONFIG_PACKAGE_uuplugin=y',
                      (ROOT / 'configs/acrh17.config').read_text())

    def test_identity_survives_sysupgrade(self):
        # /etc 不在默认 keep.d 清单里，这条规则缺了就是每次升级都要重绑。
        listed = {line.strip() for line in
                  (PKG / 'files/lib/upgrade/keep.d/uuplugin').read_text().splitlines()
                  if line.strip() and not line.startswith('#')}
        self.assertIn('/etc/uu', listed)


class InitScriptTests(unittest.TestCase):
    """真跑启动脚本里的状态迁移，路径重定向到沙箱。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.bin = self.dir / 'usr/lib/uu'
        self.run_dir = self.dir / 'tmp/uu'
        self.id_dir = self.dir / 'etc/uu/id'
        self.bin.mkdir(parents=True)
        for name in ('uuplugin', 'xuplugin-guardian', 'xtables-nft-multi'):
            (self.bin / name).write_text('binary\n')
            (self.bin / name).chmod(0o755)
        (self.bin / 'uu.conf').write_text('log_level=info\nversion=v14.14.4\n')

        self.script = self.dir / 'uuplugin.init'
        self.script.write_text(
            INIT.read_text()
            .replace('/usr/lib/uu', str(self.bin))
            .replace('/tmp/uu', str(self.run_dir))
            .replace('/etc/uu/id', str(self.id_dir)))

    def shell(self, body, **env):
        prelude = '''extra_command() { :; }
. "%s"
uci() {
	case "$*" in
	*log_level*) echo "${LOG_LEVEL:-info}" ;;
	*enabled*) echo "${ENABLED:-1}" ;;
	esac
}
logger() { case "$*" in *missing*) echo "LOG $*" >&2 ;; esac; }
kill() { echo "signal $*"; }
pidof() { return 1; }
nft() { :; }
sleep() { :; }
procd_open_instance() { echo "OPEN"; }
procd_set_param() { echo "PARAM $*"; }
procd_close_instance() { echo "CLOSE"; }
''' % self.script
        return subprocess.run(['sh', '-c', prelude + body], text=True,
                              capture_output=True, timeout=30,
                              env=dict(os.environ, **env))

    def prepare(self, **env):
        return self.shell('\nprepare\necho "rc=$?"\n', **env)

    def test_prepare_links_the_binaries_into_tmp(self):
        result = self.prepare()
        self.assertIn('rc=0', result.stdout, result.stderr)
        for name in ('uuplugin', 'xuplugin-guardian', 'xtables-nft-multi'):
            staged = self.run_dir / name
            self.assertTrue(staged.is_symlink(), name)
            self.assertEqual(staged.resolve(), (self.bin / name).resolve())
            self.assertTrue(staged.is_file(), name)
            self.assertTrue(os.access(staged, os.X_OK), name)
        self.assertFalse((self.run_dir / 'uu.conf').is_symlink())
        self.assertTrue((self.run_dir / 'uu.conf').is_file())
        self.assertEqual(self.run_dir.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.id_dir.stat().st_mode & 0o777, 0o700)

    def test_prepare_backfills_a_saved_identity(self):
        # tmpfs 清空后不接受回填，插件就会重新生成身份，云端把它当新设备。
        self.id_dir.mkdir(parents=True)
        (self.id_dir / '.sn').write_text('AA:BB:CC:DD:EE:FF.uuid\n')
        (self.id_dir / '.uuplugin_uuid').write_text('uuid-1234\n')
        self.assertIn('rc=0', self.prepare().stdout)
        self.assertEqual((self.run_dir / '.sn').read_text(), 'AA:BB:CC:DD:EE:FF.uuid\n')
        self.assertEqual((self.run_dir / '.uuplugin_uuid').read_text(), 'uuid-1234\n')
        self.assertEqual((self.run_dir / '.sn').stat().st_mode & 0o777, 0o600)

    def test_prepare_fails_loudly_when_a_binary_is_missing(self):
        (self.bin / 'xuplugin-guardian').unlink()
        result = self.prepare()
        self.assertIn('rc=1', result.stdout)
        self.assertIn('missing', result.stderr)

    def test_log_level_comes_from_uci_and_the_version_line_survives(self):
        self.assertIn('rc=0', self.prepare(LOG_LEVEL='debug').stdout)
        conf = (self.run_dir / 'uu.conf').read_text().splitlines()
        self.assertIn('log_level=debug', conf)
        self.assertIn('version=v14.14.4', conf)

    def test_an_unknown_log_level_leaves_the_copy_alone(self):
        # 闭源程序读的是这张表里的值；写进去一个它不认识的字符串，换来的
        # 只是没人解释得清的行为。
        self.assertIn('rc=0', self.prepare(LOG_LEVEL='verbose').stdout)
        self.assertIn('log_level=info',
                      (self.run_dir / 'uu.conf').read_text().splitlines())

    def test_save_id_writes_the_live_identity_back(self):
        self.run_dir.mkdir(parents=True)
        (self.run_dir / '.sn').write_text('NEW-SN\n')
        (self.run_dir / 'activate_status').write_text('1\n')
        self.shell('\nsave_id\necho "rc=$?"\n')
        self.assertEqual((self.id_dir / '.sn').read_text(), 'NEW-SN\n')
        self.assertEqual((self.id_dir / 'activate_status').read_text(), '1\n')
        self.assertEqual((self.id_dir / '.sn').stat().st_mode & 0o777, 0o600)

    def test_stop_saves_the_identity_before_shutdown(self):
        self.run_dir.mkdir(parents=True)
        (self.run_dir / '.sn').write_text('REBOUND-SN\n')
        (self.run_dir / 'activate_status').write_text('1\n')
        for name in ('uuplugin', 'xuplugin-guardian', 'xtables-nft-multi'):
            (self.run_dir / name).write_text('binary\n')
        self.shell('\nservice_stopped\n')
        self.assertEqual((self.id_dir / '.sn').read_text(), 'REBOUND-SN\n')
        # Only remove temporary state after the binding has been saved.
        self.assertFalse(self.run_dir.exists())

    def test_failed_identity_save_keeps_both_copies_for_retry(self):
        self.run_dir.mkdir(parents=True)
        self.id_dir.mkdir(parents=True)
        (self.run_dir / '.sn').write_text('NEW-SN\n')
        (self.id_dir / '.sn').write_text('OLD-SN\n')

        result = self.shell('\nmv() { return 1; }\nservice_stopped\n')
        self.assertEqual(result.returncode, 1)
        self.assertEqual((self.id_dir / '.sn').read_text(), 'OLD-SN\n')
        self.assertEqual(list(self.id_dir.iterdir()), [self.id_dir / '.sn'])
        self.assertIn('rc=0', self.prepare().stdout)
        self.assertEqual((self.run_dir / '.sn').read_text(), 'NEW-SN\n')

        self.assertEqual(self.shell('\nservice_stopped\n').returncode, 0)
        self.assertEqual((self.id_dir / '.sn').read_text(), 'NEW-SN\n')
        self.assertFalse(self.run_dir.exists())

    def test_unchanged_identity_does_not_get_rewritten(self):
        self.assertIn('rc=0', self.prepare().stdout)
        for folder in (self.run_dir, self.id_dir):
            (folder / '.sn').write_text('same\n')
        self.assertEqual(self.shell('mktemp() { return 1; }\nsave_id').returncode, 0)

    def test_backup_hook_runs_before_the_file_list_and_skips_list_only(self):
        self.run_dir.mkdir(parents=True)
        (self.run_dir / '.sn').write_text('REBOUND-SN\n')
        hook = (PKG / 'files/lib/upgrade/uuplugin.sh').read_text()
        hook = hook.replace('/tmp/uu', str(self.run_dir)).replace('/etc/init.d/uuplugin save_id', 'save_id')
        script = ('sysupgrade_init_conffiles=build_list\n' + hook +
                  '\necho "$sysupgrade_init_conffiles"\nuuplugin_save_before_backup\n')
        result = self.shell(script, CONF_BACKUP_LIST='1')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.id_dir.exists())
        result = self.shell(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('uuplugin_save_before_backup build_list', result.stdout)
        self.assertEqual((self.id_dir / '.sn').read_text(), 'REBOUND-SN\n')
        (self.run_dir / '.sn').write_text('next\n')
        result = self.shell('mktemp() { return 1; }\n' + script)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.id_dir / '.sn').read_text(), 'REBOUND-SN\n')

    def test_prepare_is_repeatable_and_requires_the_configuration(self):
        self.assertIn('rc=0', self.prepare().stdout)
        self.assertIn('rc=0', self.prepare().stdout)
        (self.bin / 'uu.conf').unlink()
        self.assertIn('rc=1', self.prepare().stdout)
        self.assertIn('version=v14.14.4', (self.run_dir / 'uu.conf').read_text())

    def test_stop_only_signals_verified_guardians_and_skips_the_init_shell(self):
        result = self.shell("""
pidof() {
    case "$1" in
        uuplugin) echo 42 ;;
        xuplugin-guardian) echo '43 44 45' ;;
    esac
}
readlink() {
    case "$1" in
        /proc/42/exe) echo /bin/busybox ;;
        /proc/43/exe) echo "$BIN_DIR/xuplugin-guardian" ;;
        /proc/44/exe) echo /unrelated/xuplugin-guardian ;;
        /proc/45/exe) return 1 ;;
    esac
}
service_stopped
""")
        self.assertEqual(result.returncode, 1)  # stubborn process is still present
        self.assertEqual(result.stdout.splitlines(), ['signal -TERM 43', 'signal -KILL 43'])

    def test_reload_is_registered_even_when_the_plugin_is_disabled(self):
        result = self.shell("""
procd_add_reload_trigger() { echo "track $*"; }
start_service
service_triggers
""", ENABLED='0')
        self.assertEqual(result.stdout.strip(), 'track uuplugin')

    def test_start_honours_the_enabled_flag(self):
        result = self.shell('\nstart_service\n', ENABLED='0')
        self.assertNotIn('OPEN', result.stdout)
        self.assertEqual(result.returncode, 0)

    def test_start_runs_the_binary_from_the_writable_directory(self):
        # 插件以 cwd 定位 uu.conf 和身份文件，并且会 fork 同目录的守护进程；
        # cwd 不对，它读到的就是另一份东西。
        result = self.shell('\nstart_service\n', ENABLED='1')
        self.assertIn('OPEN', result.stdout)
        command = [line for line in result.stdout.splitlines() if line.startswith('PARAM command')]
        self.assertTrue(command, result.stdout)
        self.assertIn('ulimit -HS -s 8192', command[0])
        self.assertIn('cd %s' % self.run_dir, command[0])
        self.assertIn('exec ./uuplugin ./uu.conf', command[0])


class CloudChannelTests(unittest.TestCase):
    """/proc/net/tcp 的解析用 lua 直接跑 state.lua，不经过路由器。"""

    TCP = """  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode
   0: 0100007F:1F90 00000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 11111 1 0 0 10 0
   1: 0100007F:9F63 0A00020F:3E80 01 00000000:00000000 00:00000000 00000000     0        0 22222 1 0 0 20 4
   2: 0100007F:9F64 0A00020F:3E80 06 00000000:00000000 00:00000000 00000000     0        0 33333 1 0 0 20 4
   3: 0100007F:9F65 0A00020F:0050 01 00000000:00000000 00:00000000 00000000     0        0 44444 1 0 0 20 4
"""
    TCP6 = """  sl  local_address                         remote_address                        st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode
   0: 00000000000000000000000000000000:0000 00000000000000000000000000000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 66666 1 0 0 10 0
   1: 00000000000000000000000001000000:1F90 0000000000000000FFFF00000A00020F:3e80 01 00000000:00000000 00:00000000 00000000     0        0 55555 1 0 0 20 4
"""

    def setUp(self):
        self.lua = shutil.which('lua5.1') or shutil.which('lua')
        if not self.lua:
            self.skipTest('no lua interpreter to exercise state.lua')

    def run_lua(self, body):
        # 路径直接放进双引号里：json.dumps 会写成 \u8... 转义，lua 不认。
        source = 'local state = dofile("%s")\n' % STATE.as_posix() + body
        result = subprocess.run([self.lua, '-'], input=source, text=True,
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        return dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)

    def sample(self, inode, tcp=TCP, tcp6=TCP6, port=16000):
        return self.run_lua(r"""
local data = { ["/proc/net/tcp"] = [==[%s]==], ["/proc/net/tcp6"] = [==[%s]==] }
local fs = {}
function fs.dir(path)
    if path == "/proc/900/fd/" then return ("0 4 513 600"):gmatch("%%d+") end
end
function fs.readlink(path)
    if path == "/proc/900/fd/513" then return "socket:[%s]" end
    if path == "/proc/900/fd/4" then return "pipe:[1]" end
end
local opened, closed, rows = 0, 0, 0
local function readproc(path)
    opened = opened + 1
    if data[path] == "missing" then return nil end
    local iter = data[path]:gmatch("[^\n]+")
    return {
        lines = function()
            return function()
                local row = iter()
                if row then rows = rows + 1 end
                return row
            end
        end,
        close = function() closed = closed + 1 end,
    }
end
print("connected=" .. tostring(state.cloud_connected({"902", "900"}, %d, fs, readproc)))
print("opened=" .. opened)
print("closed=" .. closed)
print("rows=" .. rows)
""" % (tcp, tcp6, inode, port))

    def test_only_established_owned_remote_sockets_count(self):
        for inode in ('11111', '33333', '44444', '66666', '77777'):
            with self.subTest(inode=inode):
                out = self.sample(inode)
                self.assertEqual(out['connected'], 'false')
                self.assertEqual(out['closed'], '2')
        self.assertEqual(self.sample('44444', port=80)['connected'], 'true')
        self.assertEqual(self.sample('44444', port=0x9F65)['connected'], 'false')

    def test_stream_stops_and_closes_at_the_first_match(self):
        self.assertEqual(self.sample('22222'), dict(connected='true', opened='1', closed='1', rows='3'))
        self.assertEqual(self.sample('55555', tcp='missing'), dict(
            connected='true', opened='2', closed='1', rows='3'))

    def test_unavailable_proc_tables_and_vanished_fds(self):
        self.assertEqual(self.sample('0')['opened'], '0')
        self.assertEqual(self.sample('22222', 'missing', 'missing')['connected'], 'false')
        self.assertEqual(self.sample('22222', '0: a b:3E80 01 truncated', '')['connected'], 'false')

    def test_router_api_handles_bundled_and_json_responses(self):
        out = self.run_lua(r"""
local sn, model = state.api_fields("type:openwrt\r\nsn:aa:bb.uuid\r\nmodel:OpenWrt\r\n")
print("sn=" .. sn)
print("model=" .. model)
sn, model = state.api_fields('{"sn": "abcd", "model":"test"}')
print("json=" .. sn .. "-" .. model)
assert(state.api_fields(nil) == nil)
assert(state.api_fields("bad_sn:123") == nil)
""")
        self.assertEqual(out, dict(sn='aa:bb.uuid', model='OpenWrt', json='abcd-test'))


class PageWiringTests(unittest.TestCase):
    """模板与 CBI 模型之间的字段约定，静态核对。

    LuCI 在模板里读一个模型没赋值的 self.X 只会得到 nil，页面照样 200——少一个
    Template 目标文件却是运行时 500。这两类错都能在这里挡住，不用等路由器。
    """

    def setUp(self):
        self.model = (PKG / 'files/usr/lib/lua/luci/model/cbi/uuplugin.lua').read_text()

    def test_templates_only_read_fields_the_model_sets(self):
        for name, node in (('dashboard', 'dashboard'), ('logs', 'logs')):
            template = (PKG / 'files/usr/lib/lua/luci/view/uuplugin' / (name + '.htm')).read_text()
            read = set(re.findall(r'self\.([A-Za-z_]\w*)', template))
            written = set(re.findall(r'%s\.([A-Za-z_]\w*)\s*=' % node, self.model))
            with self.subTest(template=name):
                self.assertTrue(read, 'no self.* fields found in the template')
                self.assertEqual(read - written, set())

    def test_every_template_target_exists(self):
        for target in re.findall(r'Template\("([^"]+)"\)', self.model):
            with self.subTest(view=target):
                self.assertTrue(
                    (PKG / 'files/usr/lib/lua/luci/view' / (target + '.htm')).is_file())

    def test_the_menu_entry_points_at_this_model(self):
        controller = (PKG / 'files/usr/lib/lua/luci/controller/uuplugin.lua').read_text()
        for model in re.findall(r'cbi\("([^"]+)"\)', controller):
            with self.subTest(model=model):
                self.assertTrue(
                    (PKG / 'files/usr/lib/lua/luci/model/cbi' / (model + '.lua')).is_file())
        self.assertIn('"/etc/config/uuplugin"', controller)

    def test_logs_are_loaded_only_when_requested(self):
        self.assertNotIn('logread', self.model)
        template = (PKG / 'files/usr/lib/lua/luci/view/uuplugin/logs.htm').read_text()
        controller = (PKG / 'files/usr/lib/lua/luci/controller/uuplugin.lua').read_text()
        self.assertIn("addEventListener('toggle'", template)
        self.assertIn('textContent', template)
        self.assertNotIn('innerHTML', template)
        self.assertIn('call("action_logs")', controller)
        self.assertIn('tail -c 16384', controller)

    def test_remote_wake_guide_is_distinct_from_plugin_health(self):
        template = (PKG / 'files/usr/lib/lua/luci/view/uuplugin/dashboard.htm').read_text()
        self.assertIn('id="uu-wol-title"', template)
        self.assertIn('https://uuyc163.net/features/wol/index.html', template)
        self.assertIn('https://uuyc163.net/help/guidelines/index.html', template)
        self.assertNotIn('<p>', template)
        self.assertNotIn('这里显示', self.model)
        self.assertNotIn('.description =', self.model)


class PackageRecipeTests(unittest.TestCase):
    """把 Makefile 里的配方本身跑一遍。

    make 对这些配方做的事只有变量展开，然后交给 sh，所以这里用同样方式执行：
    这样可以证明镜像里的布局与权限，而不用等一次完整构建。归档用合成包代替，
    形状与官方包一致——四个文件、没有 pkg-version/ 这一层容器目录。
    """

    FILES = ('uuplugin', 'xuplugin-guardian', 'xtables-nft-multi', 'uu.conf')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.dl = self.dir / 'dl'
        self.build = self.dir / 'build/uuplugin-14.14.4'
        self.root = self.dir / 'root'
        self.dl.mkdir(parents=True)
        # 故意不建 $(PKG_BUILD_DIR)：覆盖 Build/Prepare 之后没有别人建它，
        # 配方里少了 mkdir -p 就该在这里失败，而不是等到真构建才暴露。

        source = self.dir / 'src'
        source.mkdir()
        for name in self.FILES:
            (source / name).write_text('payload\n')
        archive = self.dl / 'uuplugin-14.14.4.tar.gz'
        with tarfile.open(archive, 'w:gz') as tar:
            for name in self.FILES:
                tar.add(source / name, arcname=name)

    def recipe(self, name):
        text = MAKEFILE.read_text().split('define %s\n' % name, 1)[1].split('\nendef', 1)[0]
        lines = [line[1:] if line.startswith('\t') else line for line in text.splitlines()]
        # make 吃掉行首的 @（不回显），sh 不认识它。
        lines = [line[1:] if line.startswith('@') else line for line in lines]
        for line in lines:
            for key, value in {
                '$(TAR)': 'tar',
                '$(DL_DIR)': str(self.dl),
                '$(PKG_SOURCE)': 'uuplugin-14.14.4.tar.gz',
                '$(PKG_BUILD_DIR)': str(self.build),
                # rules.mk 的原值：INSTALL_CONF 是 0600，不是 0644。
                '$(INSTALL_DIR)': 'install -d -m0755',
                '$(INSTALL_BIN)': 'install -m0755',
                '$(INSTALL_DATA)': 'install -m0644',
                '$(INSTALL_CONF)': 'install -m0600',
                '$(1)': str(self.root),
            }.items():
                line = line.replace(key, value)
            line = line.replace('$$', '$')
            # OpenWrt 对配方展开两次：define 里的 $$ 第一次变成 $，写进 recipe
            # 时再展开一次，`$f` 就成了空的 make 变量。曾因此让构建在
            # `[ -f $(PKG_BUILD_DIR)/ ]` 上恒假、每个包都报缺文件。所以配方里
            # 不留任何 $——需要的东西全部交给 make 展开，shell 只负责执行。
            self.assertNotIn('$', line, '配方在第二次展开后残留 $：%s' % line)
            yield line

    def run_recipe(self, name):
        result = subprocess.run(['sh', '-e', '-'], input='\n'.join(self.recipe(name)),
                                text=True, capture_output=True, cwd=PKG, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_prepare_unpacks_into_the_build_directory(self):
        # 默认解包会往 $(PKG_BUILD_DIR)/.. 展开，那会把四个文件撒到 build_dir 里。
        self.run_recipe('Build/Prepare')
        self.assertEqual(sorted(p.name for p in self.build.iterdir()), sorted(self.FILES))

    def test_prepare_rejects_an_archive_without_all_four_files(self):
        # 归档形状变了就该在解包这一步停下，而不是装出一个缺二进制的包。
        with tarfile.open(self.dl / 'uuplugin-14.14.4.tar.gz', 'w:gz') as tar:
            tar.add(self.dir / 'src/uuplugin', arcname='uuplugin')
        with self.assertRaises(AssertionError):
            self.run_recipe('Build/Prepare')

    def test_install_produces_exactly_the_expected_tree(self):
        self.run_recipe('Build/Prepare')
        self.run_recipe('Package/uuplugin/install')

        installed = {p.relative_to(self.root).as_posix()
                     for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(installed, {
            'usr/lib/uu/uuplugin',
            'usr/lib/uu/xuplugin-guardian',
            'usr/lib/uu/xtables-nft-multi',
            'usr/lib/uu/uu.conf',
            'etc/init.d/uuplugin',
            'etc/config/uuplugin',
            'lib/upgrade/keep.d/uuplugin',
            'lib/upgrade/uuplugin.sh',
            'usr/lib/lua/uuplugin/state.lua',
            'usr/lib/lua/luci/controller/uuplugin.lua',
            'usr/lib/lua/luci/model/cbi/uuplugin.lua',
            'usr/lib/lua/luci/view/uuplugin/dashboard.htm',
            'usr/lib/lua/luci/view/uuplugin/logs.htm',
            'www/luci-static/resources/uuplugin/dashboard.css',
        })
        for path in ('usr/lib/uu/uuplugin', 'etc/init.d/uuplugin'):
            self.assertTrue(os.access(self.root / path, os.X_OK), path)
        self.assertFalse(os.access(self.root / 'usr/lib/uu/uu.conf', os.X_OK))
        # 配置走 INSTALL_CONF（0600），二进制 0755，页面的 lua/css 是只读数据。
        self.assertEqual((self.root / 'etc/config/uuplugin').stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.root / 'usr/lib/uu/uu.conf').stat().st_mode & 0o777, 0o644)
        self.assertEqual((self.root / 'usr/lib/lua/uuplugin/state.lua').stat().st_mode & 0o777,
                         0o644)


if __name__ == '__main__':
    unittest.main()
