#!/system/bin/sh
cd /data/local/hassmic/panel45 || exit 1
umask 077
exec >boot.log 2>&1
cmdline=" $(cat /proc/cmdline) "
case "$cmdline" in
    *" lcm=1-st7701s_wsvga_dsi_vdo_checkers_st_kd_inx "*) mode=kd_inx; vendor=4 ;;
    *" lcm=1-st7701s_wsvga_dsi_vdo_checkers_st_inx "*) mode=inx; vendor=2 ;;
    *" lcm=1-st7701s_wsvga_dsi_vdo_checkers_st_protokd "*) mode=protokd; vendor=0 ;;
    *" lcm=1-st7701s_wsvga_dsi_vdo_checkers_st_kd_ctp "*) mode=kd_ctp; vendor=1 ;;
    *" lcm=1-st7701s_wsvga_dsi_vdo_checkers_st_truly "*) mode=truly; vendor=3 ;;
    *" lcm=1-st7701s_wsvga_dsi_vdo_checkers_st_kd_hsd "*) mode=kd_hsd; vendor=5 ;;
    *) exit 1 ;;
esac
case "$cmdline" in *" nt35521_id=$vendor "*) ;; *) exit 1 ;; esac
read -r profile hfp < profile.txt || exit 1
[ "$profile" = "$mode" ] || exit 1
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
    ./panel "$mode" "$hfp" || exit 1
done
