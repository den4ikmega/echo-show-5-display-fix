#!/system/bin/sh
cd /data/local/hassmic/panel45 || exit 1
umask 077
exec >boot.log 2>&1
grep -q 'lcm=1-st7701s_wsvga_dsi_vdo_checkers_st_kd_inx ' /proc/cmdline || exit 1
i=0
until [ "$(getprop sys.boot_completed)" = 1 ]; do
    [ "$i" -lt 120 ] || exit 1
    sleep 2
    i=$((i+1))
done
sleep 5
for delay in 0 10 20; do
    sleep "$delay"
    [ ! -e disabled ] || exit 0
    cat /proc/uptime
    ./panel boot || exit 1
done
