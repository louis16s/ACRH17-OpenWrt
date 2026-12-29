#!/bin/sh
# sysupgrade builds its archive before procd stops UU. Save new bindings
# before the keep.d scan, including the first backup after initial pairing.
uuplugin_save_before_backup() {
	[ "${CONF_BACKUP_LIST:-0}" = 0 ] || return 0
	[ -d /tmp/uu ] || return 0
	/etc/init.d/uuplugin save_id || {
		echo "Failed to save UU binding for backup" >&2
		exit 1
	}
}
sysupgrade_init_conffiles="uuplugin_save_before_backup $sysupgrade_init_conffiles"
